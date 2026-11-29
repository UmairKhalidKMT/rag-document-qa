import pytest
from fastapi.testclient import TestClient

from src.api import main
from src.rag.pipeline import RAGPipeline


class FakeCollection:
    def __init__(self):
        self.last_query = None

    def count(self):
        return 5

    def query(self, **kwargs):
        self.last_query = kwargs
        return {
            "documents": [["some text"]],
            "metadatas": [[{"filename": "a.pdf", "page": 2}]],
            "distances": [[0.2]],
        }


def make_pipeline() -> RAGPipeline:
    rag = object.__new__(RAGPipeline)  # skip __init__ so no API key or model is needed
    rag.collection = FakeCollection()  # type: ignore[assignment]
    return rag


# Pipeline level


def test_retrieve_passes_filename_filter_to_chroma():
    rag = make_pipeline()
    rag.retrieve("q", top_k=3, filename="a.pdf")
    assert getattr(rag.collection, "last_query")["where"] == {"filename": "a.pdf"}


def test_retrieve_without_filename_sends_no_filter():
    rag = make_pipeline()
    rag.retrieve("q", top_k=3)
    assert "where" not in getattr(rag.collection, "last_query")


def test_list_documents_counts_chunks_and_pages():
    rag = make_pipeline()
    setattr(rag.collection, "get", lambda **_: {
        "metadatas": [
            {"filename": "b.pdf", "page": 1},
            {"filename": "a.pdf", "page": 1},
            {"filename": "a.pdf", "page": 1},
            {"filename": "a.pdf", "page": 2},
        ]
    })
    assert rag.list_documents() == [
        {"filename": "a.pdf", "chunks": 3, "indexed_pages": 2},
        {"filename": "b.pdf", "chunks": 1, "indexed_pages": 1},
    ]


# API level


class FakeRag:
    def __init__(self):
        self.collection = FakeCollection()
        self.retrieve_filenames = []
        self.answer = "The answer."

    def has_document(self, filename):
        return filename == "a.pdf"

    def retrieve(self, query, top_k=3, filename=None):
        del query, top_k
        self.retrieve_filenames.append(filename)
        return [{"text": "some text", "filename": "a.pdf", "page": 2, "distance": 0.2}]

    def generate_answer(self, query, retrieved_chunks):
        del query, retrieved_chunks
        sources = [] if self.answer == "I don't know." else [{"filename": "a.pdf", "page": 2}]
        return {"answer": self.answer, "sources": sources}

    def list_documents(self):
        return [{"filename": "a.pdf", "chunks": 5, "indexed_pages": 2}]


@pytest.fixture
def fake_rag(monkeypatch):
    fake = FakeRag()
    monkeypatch.setattr(main, "get_pipeline", lambda: fake)
    return fake


def test_query_scoped_to_one_document(fake_rag):
    client = TestClient(main.app)
    response = client.post("/query", json={"question": "How often?", "filename": "a.pdf"})
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert fake_rag.retrieve_filenames == ["a.pdf"]


def test_query_without_filename_searches_everything(fake_rag):
    client = TestClient(main.app)
    response = client.post("/query", json={"question": "How often?"})
    assert response.status_code == 200
    assert fake_rag.retrieve_filenames == [None]


def test_query_unknown_document_returns_404(fake_rag):
    client = TestClient(main.app)
    response = client.post("/query", json={"question": "q", "filename": "missing.pdf"})
    assert response.status_code == 404
    assert fake_rag.retrieve_filenames == []


def test_model_refusal_is_reported_as_abstained(fake_rag):
    fake_rag.answer = "I don't know."
    client = TestClient(main.app)
    response = client.post("/query", json={"question": "q"})
    body = response.json()
    assert body["status"] == "abstained"
    assert body["sources"] == []


def test_documents_endpoint_lists_indexed_files(fake_rag):
    client = TestClient(main.app)
    response = client.get("/documents")
    assert response.status_code == 200
    assert response.json() == [{"filename": "a.pdf", "chunks": 5, "indexed_pages": 2}]