from pathlib import Path
import shutil
from fastapi import FastAPI, File, HTTPException, UploadFile
from pydantic import BaseModel, Field
from src.rag.pipeline import DISTANCE_THRESHOLD, GEN_MODEL, RAGPipeline

DATA_DIR = Path("data")
DATA_DIR.mkdir(parents=True, exist_ok=True)

app = FastAPI(
    title="RAG Document QA Service",
    version="0.1.0",
    description="Grounded document ingestion and question answering with ChromaDB and Gemini.",
)

pipeline: RAGPipeline | None = None


def get_pipeline() -> RAGPipeline:
    global pipeline
    if pipeline is None:
        pipeline = RAGPipeline()
    return pipeline


# Pydantic Models 

class HealthResponse(BaseModel):
    status: str
    model: str
    indexed_chunks: int


class IngestResponse(BaseModel):
    filename: str
    chunks_ingested: int
    message: str


class QueryRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=1000, description="Question to ask about ingested documents")
    top_k: int = Field(default=3, ge=1, le=10, description="Number of retrieved chunks to use as context")


class SourceItem(BaseModel):
    filename: str
    page: int


class QueryResponse(BaseModel):
    answer: str | None
    sources: list[SourceItem]
    status: str = "ok"
    message: str | None = None

#  Endpoints

@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    try:
        rag = get_pipeline()
        chunk_count = rag.collection.count()
        return HealthResponse(status="ok", model=GEN_MODEL, indexed_chunks=chunk_count)
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Service unhealthy: {exc}") from exc


@app.post("/ingest", response_model=IngestResponse)
async def ingest_pdf(file: UploadFile = File(...)) -> IngestResponse:
    if not file.filename:
        raise HTTPException(status_code=400, detail="Uploaded file must have a filename.")
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only .pdf files are supported for ingestion.")

    safe_name = Path(file.filename).name
    dest_path = DATA_DIR / safe_name

    try:
        with dest_path.open("wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        rag = get_pipeline()
        chunks = rag.ingest_file(dest_path)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Ingestion failed: {exc}") from exc
    finally:
        await file.close()

    if chunks == 0:
        raise HTTPException(
            status_code=422,
            detail="No extractable text found in PDF (it may be a scanned image without OCR).",
        )

    return IngestResponse(
        filename=safe_name,
        chunks_ingested=chunks,
        message="PDF ingested successfully." if chunks else "Already indexed; nothing new to add.",
    )


@app.post("/query", response_model=QueryResponse)
def query_docs(payload: QueryRequest) -> QueryResponse:
    cleaned_question = payload.question.strip()
    if not cleaned_question:
        raise HTTPException(status_code=400, detail="Question cannot be blank.")

    rag = get_pipeline()
    if rag.collection.count() == 0:
        raise HTTPException(
            status_code=503,
            detail="Index is empty. Ingest documents first.",
        )
    try:
        chunks = rag.retrieve(query=cleaned_question, top_k=payload.top_k)
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Retrieval failed: {exc}") from exc

    sources = [
        SourceItem(filename=src["filename"], page=src["page"])
        for src in { (c["filename"], c["page"]): c for c in chunks }.values()
    ]

    best_distance = chunks[0]["distance"] if chunks else None
    if not chunks or (best_distance is not None and best_distance > DISTANCE_THRESHOLD):
        return QueryResponse(
            answer="I don't know.",
            sources=[],
            status="abstained",
            message="No sufficiently relevant context found above similarity threshold.",
        )

    try:
        result = rag.generate_answer(query=cleaned_question, retrieved_chunks=chunks)
        return QueryResponse(
            answer=result["answer"],
            sources=[SourceItem(**src) for src in result["sources"]],
            status="ok",
        )
    except Exception as exc:
        return QueryResponse(
            answer=None,
            sources=sources,
            status="degraded",
            message=f"LLM generation unavailable ({exc}); returning retrieved sources only.",
        )