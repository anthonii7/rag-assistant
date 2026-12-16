"""RAG API: the FastAPI endpoints for the RAG Assistant.

The pipeline itself (chunking, retrieval, generation) is in rag.py.

    uvicorn main:app --reload
    then open http://localhost:8000/docs

Endpoints:
    POST /ask     - answer a question from my notes, with sources and confidence
    POST /ingest  - load the docs/ folder into ChromaDB
    GET  /stats   - document count, source files, and model info
    GET  /health  - is ChromaDB working and is Ollama running?
    GET  /        - simple check that the API is up
"""

import os

import rag
from config import settings
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, field_validator

EMBEDDING_MODEL = "all-MiniLM-L6-v2 (ChromaDB default)"

app = FastAPI(title="RAG API", version="1.0",
              description="Ask questions about my course notes. Answers come only from the notes.")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True,
                   allow_methods=["*"], allow_headers=["*"])


# --- Schemas ---
class AskRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=500,
                          examples=["How do I keep values between re-runs in Streamlit?"])
    n_results: int = Field(settings.MAX_RESULTS, ge=1, le=10)
    max_distance: float = Field(settings.CONFIDENCE_THRESHOLD, gt=0, le=2)

    @field_validator("question")
    @classmethod
    def question_not_blank(cls, value):
        """Rejects questions that are only spaces."""
        if not value.strip():
            raise ValueError("Question cannot be empty")
        return value.strip()


class SourceChunk(BaseModel):
    text: str
    source: str
    distance: float


class AskResponse(BaseModel):
    answer: str
    sources: list[SourceChunk]
    confidence: str


class IngestResponse(BaseModel):
    documents: int
    chunks: int
    message: str


class StatsResponse(BaseModel):
    document_count: int
    chunk_count: int
    source_files: list[str]
    llm_model: str
    embedding_model: str
    collection: str


class HealthResponse(BaseModel):
    status: str
    chromadb: bool
    ollama: str
    model_available: bool
    ollama_url: str
    documents: int


# --- Endpoints ---
@app.post("/ask", response_model=AskResponse)
def ask(request: AskRequest):
    """Answers a question using only the closest chunks from my notes."""
    try:
        result = rag.answer_question(request.question, request.n_results, request.max_distance)
    except rag.OllamaError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    return AskResponse(**result)


@app.post("/ingest", response_model=IngestResponse)
def ingest():
    """Loads every .txt and .md file in docs/ into ChromaDB (safe to run again)."""
    if not os.path.isdir(settings.DOCS_DIRECTORY):
        raise HTTPException(status_code=404, detail=f"Folder '{settings.DOCS_DIRECTORY}' not found")
    files, chunks = rag.ingest_documents()
    if chunks == 0:
        raise HTTPException(status_code=400, detail=f"No .txt or .md files in '{settings.DOCS_DIRECTORY}'")
    return IngestResponse(documents=files, chunks=chunks,
                          message=f"Ingested {chunks} chunks from {files} files")


@app.get("/stats", response_model=StatsResponse)
def stats():
    """Shows what is in the database and which models are used."""
    collection = rag.get_collection()
    count = collection.count()
    sources = []
    if count:
        sources = sorted({m["source"] for m in collection.get(include=["metadatas"])["metadatas"]})
    return StatsResponse(document_count=count, chunk_count=count, source_files=sources,
                         llm_model=settings.MODEL_NAME, embedding_model=EMBEDDING_MODEL,
                         collection=settings.COLLECTION_NAME)


@app.get("/health", response_model=HealthResponse)
def health():
    """Checks ChromaDB and Ollama. Status is "healthy" only if both work."""
    documents = 0
    try:
        documents = rag.get_collection().count()
        chroma_ok = True
    except (ValueError, RuntimeError, OSError):
        chroma_ok = False

    ollama_ok, model_ok = rag.check_ollama()
    status = "healthy" if chroma_ok and ollama_ok and model_ok else "degraded"
    return HealthResponse(status=status, chromadb=chroma_ok,
                          ollama="connected" if ollama_ok else "unavailable",
                          model_available=model_ok, ollama_url=settings.OLLAMA_URL, documents=documents)


@app.get("/")
def root():
    """Simple check that the API is running."""
    return {"message": "RAG API running", "model": settings.MODEL_NAME, "docs": "/docs"}
