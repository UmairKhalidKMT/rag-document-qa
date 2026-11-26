import os
import time
from pathlib import Path
from typing import Any, cast

import chromadb
from dotenv import load_dotenv
from google import genai
from google.genai import errors, types
from pypdf import PdfReader

from src.rag.llm import cached_generate

load_dotenv()

EMBED_MODEL = os.environ.get("EMBED_MODEL", "gemini-embedding-001")
GEN_MODEL = os.environ.get("GEN_MODEL", "gemini-3.8-flash")
PERSIST_DIR = os.environ.get("CHROMA_PERSIST_DIR", "chroma_db")
COLLECTION_NAME = os.environ.get("CHROMA_COLLECTION_NAME", "documents")
DISTANCE_THRESHOLD = float(os.environ.get("DISTANCE_THRESHOLD", "0.85"))
EMBED_BATCH_SIZE = int(os.environ.get("EMBED_BATCH_SIZE", "50"))
EMBED_TOKENS_PER_MIN = int(os.environ.get("EMBED_TOKENS_PER_MIN", "25000"))


class RAGPipeline:
    def __init__(
        self,
        persist_dir: str = PERSIST_DIR,
        collection_name: str = COLLECTION_NAME,
    ):
        api_key = os.environ.get("GEMINI_API_KEY")
        if not api_key:
            raise ValueError("GEMINI_API_KEY is missing from environment variables.")

        self.client = genai.Client(api_key=api_key)
        self.chroma_client = chromadb.PersistentClient(path=persist_dir)
        self.collection = self.chroma_client.get_or_create_collection(name=collection_name)

    def _embed_texts(
        self,
        texts: list[str],
        task_type: str,
        batch_size: int = EMBED_BATCH_SIZE,
    ) -> list[list[float]]:
        if not texts:
            return []

        all_embeddings: list[list[float]] = []
        for start in range(0, len(texts), batch_size):
            batch = texts[start : start + batch_size]
            response = self.client.models.embed_content(
                model=EMBED_MODEL,
                contents=batch,
                config=types.EmbedContentConfig(task_type=task_type),
            )
            if not response.embeddings:
                raise ValueError("Embedding API returned no embeddings.")
            for item in response.embeddings:
                if item.values is None:
                    raise ValueError("Embedding API returned an embedding with no values.")
                all_embeddings.append(item.values)

        return all_embeddings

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

    def ingest_file(
        self,
        file_path: Path,
        batch_size: int = EMBED_BATCH_SIZE,
        tokens_per_min: int = EMBED_TOKENS_PER_MIN,
    ) -> int:
        documents, metadatas, ids = [], [], []
        suffix = file_path.suffix.lower()

        if suffix == ".pdf":
            reader = PdfReader(str(file_path))
            for page_idx, page in enumerate(reader.pages, start=1):
                page_text = page.extract_text() or ""
                for chunk_idx, chunk in enumerate(self._chunk_text(page_text)):
                    documents.append(chunk)
                    metadatas.append({"filename": file_path.name, "page": page_idx})
                    ids.append(f"{file_path.name}_p{page_idx}_c{chunk_idx}")
        elif suffix in {".txt", ".md"}:
            text = file_path.read_text(encoding="utf-8")
            for chunk_idx, chunk in enumerate(self._chunk_text(text)):
                documents.append(chunk)
                metadatas.append({"filename": file_path.name, "page": 1})
                ids.append(f"{file_path.name}_p1_c{chunk_idx}")
        else:
            raise ValueError(f"Unsupported file type: {suffix}")

        if not documents:
            return 0

        done = set(self.collection.get(ids=ids)["ids"])
        todo = [i for i, id_ in enumerate(ids) if id_ not in done]

        for s in range(0, len(todo), batch_size):
            idx = todo[s : s + batch_size]
            batch = [documents[i] for i in idx]
            for attempt in range(10):
                try:
                    emb = self._embed_texts(batch, task_type="RETRIEVAL_DOCUMENT", batch_size=batch_size)
                    break
                except errors.ClientError as e:
                    if e.code != 429:
                        raise
                    time.sleep(45)
            else:
                raise RuntimeError("Embedding quota exhausted. Rerun later; progress is saved.")

            self.collection.upsert(
                ids=[ids[i] for i in idx],
                documents=batch,
                embeddings=cast(Any, emb),
                metadatas=[metadatas[i] for i in idx],
            )
            print(f"{file_path.name}: {s + len(idx)}/{len(todo)}")
            time.sleep(sum(len(t) for t in batch) / 4 / (tokens_per_min / 60))

        return len(documents)

    def ingest_directory(self, data_dir: str = "data") -> int:
        data_path = Path(data_dir)
        if not data_path.exists():
            return 0
        total_chunks = 0
        for file_path in sorted(data_path.iterdir()):
            if file_path.is_file() and file_path.suffix.lower() in {".pdf", ".txt", ".md"}:
                total_chunks += self.ingest_file(file_path)
        return total_chunks

    def retrieve(self, query: str, top_k: int = 3) -> list[dict]:
        query_embedding = self._embed_texts([query], task_type="RETRIEVAL_QUERY")[0]
        results = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=top_k,
            include=["documents", "metadatas", "distances"],
        )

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
            config=types.GenerateContentConfig(
                system_instruction=system_instruction,
                temperature=0.0,
            ),
            model=GEN_MODEL,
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

    def ask(self, query: str, top_k: int = 3) -> dict:
        chunks = self.retrieve(query=query, top_k=top_k)
        return self.generate_answer(query=query, retrieved_chunks=chunks)