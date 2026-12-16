"""RAG API: my RAG pipeline served with FastAPI.

    uvicorn main:app --reload
    then open http://localhost:8000/docs

Endpoints:
    POST /ask     - answer a question from my notes, with sources and confidence
    POST /ingest  - load the docs/ folder into ChromaDB
    GET  /stats   - chunk count, source files, and model info
    GET  /health  - is ChromaDB working and is Ollama running?
    GET  /        - simple check that the API is up
"""

import os

import chromadb
import requests
from config import settings
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from my_rag import load_documents
from pydantic import BaseModel, Field, field_validator

# --- Config (all values come from config.py / environment variables) ---
OLLAMA_URL = settings.OLLAMA_URL
MODEL = settings.MODEL_NAME
DB_PATH = settings.CHROMA_PATH
DOCS_DIR = settings.DOCS_DIRECTORY
COLLECTION_NAME = settings.COLLECTION_NAME
EMBEDDING_MODEL = "all-MiniLM-L6-v2 (ChromaDB default)"

HIGH_CONFIDENCE = 0.5
MEDIUM_CONFIDENCE = 1.0

SYSTEM_PROMPT = (
    "You are a study assistant for a student learning Python and AI engineering.\n"
    "Rules:\n"
    "1. Answer ONLY using the context provided. Never make up information.\n"
    "2. If the context does not answer the question, say \"I don't know\".\n"
    "3. Cite the source file after every fact, like [Source: fastapi.md].\n"
    "4. Keep the answer under 150 words."
)

app = FastAPI(title="RAG API", version="1.0",
              description="Ask questions about my course notes. Answers come only from the notes.")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True,
                   allow_methods=["*"], allow_headers=["*"])

# --- ChromaDB setup ---
client = chromadb.PersistentClient(path=DB_PATH)


def get_collection():
    """Returns the documents collection (cosine distance)."""
    return client.get_or_create_collection(COLLECTION_NAME, configuration={"hnsw": {"space": "cosine"}})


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


# --- RAG logic ---
def confidence_level(best_distance):
    """high < 0.5, medium < 1.0, low otherwise."""
    if best_distance < HIGH_CONFIDENCE:
        return "high"
    if best_distance < MEDIUM_CONFIDENCE:
        return "medium"
    return "low"


def ask_ollama(question, chunks):
    """Sends the question and context to Ollama.

    Raises HTTPException 503 if Ollama can't be reached.
    """
    context = "\n\n".join(f"[Source: {c.source}]\n{c.text}" for c in chunks)
    payload = {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": f"CONTEXT:\n{context}\n\nQUESTION: {question}"},
        ],
        "stream": False,
        "options": {"temperature": 0.1},
    }
    try:
        response = requests.post(f"{OLLAMA_URL}/api/chat", json=payload, timeout=120)
    except (requests.exceptions.ConnectionError, requests.exceptions.Timeout):
        raise HTTPException(status_code=503,
                            detail="Ollama is not running. Start the Ollama app or run: ollama serve")
    if response.status_code == 404:
        raise HTTPException(status_code=503, detail=f"Model {MODEL} not found. Run: ollama pull {MODEL}")
    if not response.ok:
        raise HTTPException(status_code=503, detail=f"Ollama returned status {response.status_code}")
    return response.json()["message"]["content"].strip()


# --- Endpoints ---
@app.post("/ask", response_model=AskResponse)
def ask(request: AskRequest):
    """Answers a question using only the closest chunks from my notes."""
    collection = get_collection()
    if collection.count() == 0:
        return AskResponse(answer="No documents have been ingested yet. Call POST /ingest first.",
                           sources=[], confidence="none")

    results = collection.query(query_texts=[request.question],
                               n_results=min(request.n_results, collection.count()))
    chunks = [
        SourceChunk(text=text, source=meta["source"], distance=round(dist, 3))
        for text, meta, dist in zip(results["documents"][0], results["metadatas"][0], results["distances"][0])
    ]
    confidence = confidence_level(chunks[0].distance)

    relevant = [c for c in chunks if c.distance < request.max_distance]
    if not relevant:
        return AskResponse(answer="I don't have relevant information about that in my notes.",
                           sources=[], confidence=confidence)

    answer = ask_ollama(request.question, relevant)
    return AskResponse(answer=answer, sources=relevant, confidence=confidence)


@app.post("/ingest", response_model=IngestResponse)
def ingest():
    """Loads every .txt and .md file in docs/ into ChromaDB (safe to run again)."""
    if not os.path.isdir(DOCS_DIR):
        raise HTTPException(status_code=404, detail=f"Folder '{DOCS_DIR}' not found")
    chunks = load_documents(DOCS_DIR)
    if not chunks:
        raise HTTPException(status_code=400, detail=f"No .txt or .md files in '{DOCS_DIR}'")

    get_collection().upsert(
        ids=[c["id"] for c in chunks],
        documents=[c["text"] for c in chunks],
        metadatas=[c["metadata"] for c in chunks],
    )
    files = {c["metadata"]["source"] for c in chunks}
    return IngestResponse(documents=len(files), chunks=len(chunks),
                          message=f"Ingested {len(chunks)} chunks from {len(files)} files")


@app.get("/stats", response_model=StatsResponse)
def stats():
    """Shows what is in the database and which models are used."""
    collection = get_collection()
    count = collection.count()
    sources = []
    if count:
        sources = sorted({m["source"] for m in collection.get(include=["metadatas"])["metadatas"]})
    return StatsResponse(document_count=count, chunk_count=count, source_files=sources, llm_model=MODEL,
                         embedding_model=EMBEDDING_MODEL, collection=COLLECTION_NAME)


@app.get("/health", response_model=HealthResponse)
def health():
    """Checks ChromaDB and Ollama. Status is "healthy" only if both work."""
    documents = 0
    try:
        documents = get_collection().count()
        chroma_ok = True
    except (ValueError, RuntimeError, OSError):
        chroma_ok = False

    ollama_ok = False
    model_ok = False
    try:
        r = requests.get(f"{OLLAMA_URL}/api/tags", timeout=5)
        ollama_ok = r.ok
        model_ok = any(m["name"] == MODEL for m in r.json().get("models", []))
    except requests.exceptions.RequestException:
        pass

    status = "healthy" if chroma_ok and ollama_ok and model_ok else "degraded"
    return HealthResponse(status=status, chromadb=chroma_ok,
                          ollama="connected" if ollama_ok else "unavailable",
                          model_available=model_ok, ollama_url=OLLAMA_URL, documents=documents)


@app.get("/")
def root():
    """Simple check that the API is running."""
    return {"message": "RAG API running", "model": MODEL, "docs": "/docs"}
