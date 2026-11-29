import logging
import os
import secrets
import shutil
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, File, Header, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from src.rag.pipeline import DISTANCE_THRESHOLD, RAGPipeline

logger = logging.getLogger("rag.api")

DATA_DIR = Path("data")
DATA_DIR.mkdir(parents=True, exist_ok=True)

pipeline: RAGPipeline | None = None


def get_pipeline() -> RAGPipeline:
    global pipeline
    if pipeline is None:
        pipeline = RAGPipeline()
    return pipeline


def require_ingest_key(x_api_key: str | None = Header(default=None)) -> None:
    expected = os.getenv("INGEST_API_KEY")
    if not expected:
        return  # local dev: no key configured
    if not x_api_key or not secrets.compare_digest(x_api_key, expected):
        raise HTTPException(status_code=401, detail="Invalid or missing API key.")


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        rag = get_pipeline()
        if rag.collection.count() == 0 and Path("demo_data").exists():
            rag.ingest_directory("demo_data")
    except Exception:
        logger.exception("Startup seeding failed")
    yield


app = FastAPI(
    title="RAG Document QA Service",
    version="0.1.0",
    description="Grounded document ingestion and question answering with ChromaDB and Gemini.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in os.getenv("CORS_ORIGINS", "*").split(",") if o.strip()],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


# Pydantic Models


class HealthResponse(BaseModel):
    status: str
    model: str
    indexed_chunks: int


class IngestResponse(BaseModel):
    filename: str
    chunks_ingested: int
    message: str


class DocumentItem(BaseModel):
    filename: str
    chunks: int
    indexed_pages: int


class QueryRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=1000, description="Question to ask about ingested documents")
    top_k: int = Field(default=3, ge=1, le=10, description="Number of retrieved chunks to use as context")
    filename: str | None = Field(
        default=None,
        max_length=255,
        description="Optional: only search this indexed document.",
    )


class SourceItem(BaseModel):
    filename: str
    page: int


class QueryResponse(BaseModel):
    answer: str | None
    sources: list[SourceItem]
    status: str = "ok"
    message: str | None = None


# Endpoints


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    try:
        rag = get_pipeline()
        chunk_count = rag.collection.count()
        return HealthResponse(
            status="ok",
            model=os.getenv("GEN_MODELS", "not configured"),
            indexed_chunks=chunk_count,
        )
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Service unhealthy: {exc}") from exc


@app.get("/documents", response_model=list[DocumentItem])
def list_documents() -> list[DocumentItem]:
    try:
        return [DocumentItem(**d) for d in get_pipeline().list_documents()]
    except Exception as exc:
        logger.exception("Listing documents failed")
        raise HTTPException(status_code=503, detail="Could not list documents.") from exc


@app.post("/ingest", response_model=IngestResponse, dependencies=[Depends(require_ingest_key)])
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
    filename = (payload.filename or "").strip() or None

    rag = get_pipeline()
    if rag.collection.count() == 0:
        raise HTTPException(
            status_code=503,
            detail="Index is empty. Ingest documents first.",
        )
    if filename and not rag.has_document(filename):
        raise HTTPException(status_code=404, detail=f"Document not found: {filename}")

    scope = {"filename": filename} if filename else {}
    try:
        chunks = rag.retrieve(query=cleaned_question, top_k=payload.top_k, **scope)
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Retrieval failed: {exc}") from exc

    sources = [
        SourceItem(filename=src["filename"], page=src["page"])
        for src in {(c["filename"], c["page"]): c for c in chunks}.values()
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
        if result["answer"] == "I don't know.":
            return QueryResponse(
                answer="I don't know.",
                sources=[],
                status="abstained",
                message="The model found no answer in the retrieved context.",
            )
        return QueryResponse(
            answer=result["answer"],
            sources=[SourceItem(**src) for src in result["sources"]],
            status="ok",
        )
    except Exception:
        logger.exception("LLM generation failed")
        return QueryResponse(
            answer=None,
            sources=sources,
            status="degraded",
            message="LLM temporarily unavailable; returning retrieved sources only.",
        )