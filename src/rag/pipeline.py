import os
from pathlib import Path
import chromadb
import numpy as np
from dotenv import load_dotenv
from google import genai
from google.genai import types
from pypdf import PdfReader

from src.rag.llm import generate

load_dotenv()

EMBED_MODEL = "gemini-embedding-001"
COLLECTION_NAME = "documents"


class RAGPipeline:
    def __init__(self, persist_dir: str = "chroma_db", collection_name: str = COLLECTION_NAME):
        api_key = os.environ.get("GEMINI_API_KEY")
        if not api_key:
            raise ValueError("GEMINI_API_KEY is missing from environment variables.")

        self.client = genai.Client(api_key=api_key)
        self.chroma_client = chromadb.PersistentClient(path=persist_dir)
        self.collection = self.chroma_client.get_or_create_collection(name=collection_name)

    def _embed_texts(self, texts: list[str], task_type: str) -> list[list[float]]:
        response = self.client.models.embed_content(
            model=EMBED_MODEL,
            contents=texts,
            config=types.EmbedContentConfig(task_type=task_type),
        )
        if not response.embeddings:
            raise ValueError("Embedding API returned no embeddings.")
        embeddings = []
        for item in response.embeddings:
            if item.values is None:
                raise ValueError("Embedding API returned an embedding with no values.")
            embeddings.append(item.values)
        return embeddings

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

    def ingest_directory(self, data_dir: str = "data") -> int:
        data_path = Path(data_dir)
        documents, metadatas, ids = [], [], []

        for file_path in sorted(data_path.iterdir()):
            if file_path.suffix.lower() == ".pdf":
                reader = PdfReader(str(file_path))
                for page_idx, page in enumerate(reader.pages, start=1):
                    page_text = page.extract_text() or ""
                    for chunk_idx, chunk in enumerate(self._chunk_text(page_text)):
                        documents.append(chunk)
                        metadatas.append({"filename": file_path.name, "page": page_idx})
                        ids.append(f"{file_path.name}_p{page_idx}_c{chunk_idx}")
            elif file_path.suffix.lower() in {".txt", ".md"}:
                text = file_path.read_text(encoding="utf-8")
                for chunk_idx, chunk in enumerate(self._chunk_text(text)):
                    documents.append(chunk)
                    metadatas.append({"filename": file_path.name, "page": 1})
                    ids.append(f"{file_path.name}_p1_c{chunk_idx}")

        if not documents:
            return 0

        embeddings = self._embed_texts(documents, task_type="RETRIEVAL_DOCUMENT")
        self.collection.upsert(
            ids=ids,
            documents=documents,
            embeddings=np.asarray(embeddings, dtype=np.float32),
            metadatas=metadatas,
        )
        return len(documents)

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

        response = generate(
            self.client,
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction=system_instruction,
                temperature=0.0,
            ),
        )

        answer = (response.text or "").strip()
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