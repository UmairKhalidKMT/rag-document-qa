import os
from pathlib import Path
from typing import Any, cast

import chromadb
from chromadb.utils.embedding_functions import DefaultEmbeddingFunction
from dotenv import load_dotenv
from google import genai
from google.genai import types
from pypdf import PdfReader

from src.rag.llm import cached_generate
import logging



load_dotenv()

logging.getLogger("pypdf").setLevel(logging.ERROR)

GEN_MODEL = os.environ.get("GEN_MODEL", "gemini-3.8-flash")
PERSIST_DIR = os.environ.get("CHROMA_PERSIST_DIR", "chroma_db")
COLLECTION_NAME = os.environ.get("CHROMA_COLLECTION_NAME", "documents_minilm")
DISTANCE_THRESHOLD = float(os.environ.get("DISTANCE_THRESHOLD", "0.52"))
CHUNK_SIZE = int(os.environ.get("CHUNK_SIZE", "500"))
CHUNK_OVERLAP = int(os.environ.get("CHUNK_OVERLAP", "100"))


class RAGPipeline:
    def __init__(
        self,
        persist_dir: str = PERSIST_DIR,
        collection_name: str = COLLECTION_NAME,
        chunk_size: int = CHUNK_SIZE,
        overlap: int = CHUNK_OVERLAP,
    ):
        self.chunk_size = chunk_size
        self.overlap = overlap
        api_key = os.environ.get("GEMINI_API_KEY")
        if not api_key:
            raise ValueError("GEMINI_API_KEY is missing from environment variables.")

        self.client = genai.Client(api_key=api_key)
        self.chroma_client = chromadb.PersistentClient(path=persist_dir)
        self.collection = self.chroma_client.get_or_create_collection(
            name=collection_name,
            embedding_function=cast(Any, DefaultEmbeddingFunction()),
            metadata={"hnsw:space": "cosine"},
        )

    @staticmethod
    def _chunk_text(text: str, chunk_size: int = 500, overlap: int = 100) -> list[str]:
        cleaned = " ".join(text.split())
        if not cleaned:
            return []
        chunks = []
        start = 0
        while start < len(cleaned):
            end = start + chunk_size
            chunks.append(cleaned[start:end])
            start += chunk_size - overlap
        return chunks

    def ingest_file(self, file_path: Path) -> int:
        documents, metadatas, ids = [], [], []
        suffix = file_path.suffix.lower()

        if suffix == ".pdf":
            reader = PdfReader(str(file_path))
            for page_idx, page in enumerate(reader.pages, start=1):
                page_text = page.extract_text() or ""
                for chunk_idx, chunk in enumerate(self._chunk_text(page_text, self.chunk_size, self.overlap)):
                    documents.append(chunk)
                    metadatas.append({"filename": file_path.name, "page": page_idx})
                    ids.append(f"{file_path.name}_p{page_idx}_c{chunk_idx}")
        elif suffix in {".txt", ".md"}:
            text = file_path.read_text(encoding="utf-8")
            for chunk_idx, chunk in enumerate(self._chunk_text(text, self.chunk_size, self.overlap)):
                documents.append(chunk)
                metadatas.append({"filename": file_path.name, "page": 1})
                ids.append(f"{file_path.name}_p1_c{chunk_idx}")
        else:
            raise ValueError(f"Unsupported file type: {suffix}")

        if not documents:
            raise ValueError("No extractable text found in PDF (it may be a scanned image without OCR).")

        done = set(self.collection.get(ids=ids)["ids"])
        todo = [i for i, id_ in enumerate(ids) if id_ not in done]
        for s in range(0, len(todo), 100):
            idx = todo[s : s + 100]
            self.collection.upsert(
                ids=[ids[i] for i in idx],
                documents=[documents[i] for i in idx],
                metadatas=[metadatas[i] for i in idx],
            )
            print(f"{file_path.name}: {s + len(idx)}/{len(todo)}")
        return len(todo)

    def ingest_directory(self, data_dir: str = "data") -> int:
        data_path = Path(data_dir)
        if not data_path.exists():
            return 0
        total_chunks = 0
        for file_path in sorted(data_path.iterdir()):
            if file_path.is_file() and file_path.suffix.lower() in {".pdf", ".txt", ".md"}:
                total_chunks += self.ingest_file(file_path)
        return total_chunks
    
    def has_document(self, filename: str) -> bool:
        found = self.collection.get(where={"filename": filename}, limit=1)
        return bool(found["ids"])

    def list_documents(self) -> list[dict]:
        data = self.collection.get(include=["metadatas"])
        docs: dict[str, dict] = {}
        for meta in data["metadatas"] or []:
            name = str(meta.get("filename", "unknown"))
            entry = docs.setdefault(name, {"filename": name, "chunks": 0, "pages": set()})
            entry["chunks"] += 1
            entry["pages"].add(meta.get("page", 1))
        return [
            {"filename": d["filename"], "chunks": d["chunks"], "indexed_pages": len(d["pages"])}
            for d in sorted(docs.values(), key=lambda d: d["filename"])
        ]

    def retrieve(self, query: str, top_k: int = 3, filename: str | None = None) -> list[dict]:
        query_args: dict[str, Any] = {
            "query_texts": [query],
            "n_results": top_k,
            "include": ["documents", "metadatas", "distances"],
        }
        if filename:
            query_args["where"] = {"filename": filename}
        results = self.collection.query(**query_args)

        docs = results["documents"][0] if results["documents"] else []
        metas = results["metadatas"][0] if results["metadatas"] else []
        dists = results["distances"][0] if results["distances"] else []

        return [
            {
                "text": doc,
                "filename": meta.get("filename", "unknown"),
                "page": meta.get("page", 1),
                "distance": round(float(dist), 4),
            }
            for doc, meta, dist in zip(docs, metas, dists)
        ]

    def generate_answer(self, query: str, retrieved_chunks: list[dict]) -> dict:
        if not retrieved_chunks:
            return {"answer": "I don't know.", "sources": []}

        best_distance = retrieved_chunks[0].get("distance")
        if best_distance is None or best_distance > DISTANCE_THRESHOLD:
            return {"answer": "I don't know.", "sources": []}

        context_blocks = [
            f"[Source {i}: {c['filename']}, page {c['page']}]\n{c['text']}"
            for i, c in enumerate(retrieved_chunks, start=1)
        ]
        context_text = "\n\n".join(context_blocks)

        system_instruction = (
            "You are a strict document QA assistant. Answer ONLY using the provided context. "
            "Never use outside knowledge, assumptions, or guesses. If the context does not "
            'explicitly contain the answer, respond with exactly: "I don\'t know."'
        )
        prompt = f"Context:\n{context_text}\n\nQuestion: {query}\nAnswer:"

        response = cached_generate(
            self.client,
            prompt=prompt,
            config=cast(Any, {
                "system_instruction": system_instruction,
                "temperature": 0.0,
            }),
        )

        answer = response.strip()
        if not answer or answer.lower().startswith("i don't know"):
            return {"answer": "I don't know.", "sources": []}

        seen = set()
        sources = []
        for chunk in retrieved_chunks:
            key = (chunk["filename"], chunk["page"])
            if key not in seen:
                seen.add(key)
                sources.append({"filename": chunk["filename"], "page": chunk["page"]})

        return {"answer": answer, "sources": sources}

    def ask(self, query: str, top_k: int = 3, filename: str | None = None) -> dict:
        chunks = self.retrieve(query=query, top_k=top_k, filename=filename)
        return self.generate_answer(query=query, retrieved_chunks=chunks)