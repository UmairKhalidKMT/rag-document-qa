from fastapi.testclient import TestClient
import src.api.main as m

CHUNK = {"text": "t", "filename": "f.pdf", "page": 1, "distance": 0.3}

class FakeRag:
    class collection:
        @staticmethod
        def count(): return 5
    def __init__(self, dist=0.3, boom=False):
        self.dist, self.boom = dist, boom
    def retrieve(self, query, top_k=3): return [{**CHUNK, "distance": self.dist}]
    def generate_answer(self, query, retrieved_chunks):
        if self.boom: raise RuntimeError("llm down")
        return {"answer": "A", "sources": [{"filename": "f.pdf", "page": 1}]}

def client(monkeypatch, **kw):
    monkeypatch.setattr(m, "get_pipeline", lambda: FakeRag(**kw))
    return TestClient(m.app)
def test_ingest_requires_key(monkeypatch):
    monkeypatch.setenv("INGEST_API_KEY", "secret")
    r = client(monkeypatch).post("/ingest", files={"file": ("a.pdf", b"%PDF-1.4", "application/pdf")})
    assert r.status_code == 401

def test_health(monkeypatch):
    assert client(monkeypatch).get("/health").status_code == 200

def test_query_ok(monkeypatch):
    r = client(monkeypatch).post("/query", json={"question": "q"}).json()
    assert r["status"] == "ok" and r["answer"] == "A"

def test_query_abstains_above_threshold(monkeypatch):
    r = client(monkeypatch, dist=0.9).post("/query", json={"question": "q"}).json()
    assert r["status"] == "abstained" and r["sources"] == []

def test_query_degrades_when_llm_fails(monkeypatch):
    r = client(monkeypatch, boom=True).post("/query", json={"question": "q"}).json()
    assert r["status"] == "degraded" and r["answer"] is None and r["sources"]

def test_blank_question_rejected(monkeypatch):
    assert client(monkeypatch).post("/query", json={"question": ""}).status_code == 422