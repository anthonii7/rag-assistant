"""The RAG pipeline: load and chunk documents, retrieve chunks, and generate answers.

main.py only handles the HTTP endpoints. Everything about how answers are
found and written lives here.

Pipeline for one question:
    retrieve()  ->  filter_by_threshold()  ->  build_messages()  ->  generate()
"""

import os

import chromadb
import requests
from config import settings

HIGH_CONFIDENCE = 0.5     # best distance below this = high
MEDIUM_CONFIDENCE = 1.0   # best distance below this = medium, otherwise low

NO_DOCUMENTS_ANSWER = "No documents have been ingested yet. Call POST /ingest first."
NO_CONTEXT_ANSWER = "I don't have relevant information about that in my notes."

SYSTEM_PROMPT = (
    "You are a study assistant for a student learning Python and AI engineering.\n"
    "Rules:\n"
    "1. Answer ONLY using the context provided. Never make up information.\n"
    "2. If the context does not answer the question, say \"I don't know\".\n"
    "3. Cite the source file after every fact, like [Source: fastapi.md].\n"
    "4. Keep the answer under 150 words."
)


class OllamaError(Exception):
    """Raised when Ollama can't be reached or can't answer."""


# ---------- Ingestion ----------
def chunk_text(content):
    """Splits a document into paragraph chunks.

    Paragraphs are separated by a blank line. A heading line is joined to the
    paragraph after it, so a chunk is never just a title on its own.
    """
    paragraphs = [p.strip() for p in content.split("\n\n") if p.strip()]
    chunks = []
    heading = ""
    for para in paragraphs:
        is_heading = para.startswith("#") or (len(para) < 60 and "\n" not in para and not para.endswith("."))
        if is_heading:
            heading = (heading + "\n" + para).strip()
            continue
        chunks.append((heading + "\n" + para).strip() if heading else para)
        heading = ""
    return chunks


def load_documents(directory):
    """Loads every .txt and .md file in a folder and chunks it.

    Returns a list of {"id", "text", "metadata": {"source", "chunk_index"}}.
    """
    chunks = []
    for filename in sorted(os.listdir(directory)):
        if not filename.endswith((".txt", ".md")):
            continue
        with open(os.path.join(directory, filename), "r", encoding="utf-8") as f:
            content = f.read()
        for i, text in enumerate(chunk_text(content)):
            chunks.append({
                "id": f"{filename}_{i}",
                "text": text,
                "metadata": {"source": filename, "chunk_index": i},
            })
    return chunks


_client = None


def get_collection():
    """Returns the ChromaDB collection (cosine distance), opening the database once."""
    global _client
    if _client is None:
        _client = chromadb.PersistentClient(path=settings.CHROMA_PATH)
    return _client.get_or_create_collection(settings.COLLECTION_NAME,
                                            configuration={"hnsw": {"space": "cosine"}})


def ingest_documents(directory=None):
    """Stores every chunk from the docs folder in ChromaDB.

    Uses upsert, so running it again doesn't create duplicates.
    Returns (number_of_files, number_of_chunks).
    """
    directory = directory or settings.DOCS_DIRECTORY
    chunks = load_documents(directory)
    if not chunks:
        return 0, 0
    get_collection().upsert(
        ids=[c["id"] for c in chunks],
        documents=[c["text"] for c in chunks],
        metadatas=[c["metadata"] for c in chunks],
    )
    files = {c["metadata"]["source"] for c in chunks}
    return len(files), len(chunks)


# ---------- Retrieval ----------
def retrieve(question, n_results=None):
    """Finds the chunks closest to the question.

    Returns a list of {"text", "source", "distance"}, best match first.
    """
    collection = get_collection()
    count = collection.count()
    if count == 0:
        return []
    n_results = min(n_results or settings.MAX_RESULTS, count)
    results = collection.query(query_texts=[question], n_results=n_results)
    return [
        {"text": text, "source": meta["source"], "distance": round(dist, 3)}
        for text, meta, dist in zip(results["documents"][0], results["metadatas"][0], results["distances"][0])
    ]


def confidence_level(best_distance):
    """Turns the best chunk's distance into high / medium / low."""
    if best_distance < HIGH_CONFIDENCE:
        return "high"
    if best_distance < MEDIUM_CONFIDENCE:
        return "medium"
    return "low"


def filter_by_threshold(chunks, max_distance=None):
    """Guardrail: keeps only chunks closer than the threshold."""
    max_distance = settings.CONFIDENCE_THRESHOLD if max_distance is None else max_distance
    return [c for c in chunks if c["distance"] < max_distance]


# ---------- Generation ----------
def build_messages(question, chunks):
    """Builds the chat messages: system rules, then the labeled context and the question."""
    context = "\n\n".join(f"[Source: {c['source']}]\n{c['text']}" for c in chunks)
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": f"CONTEXT:\n{context}\n\nQUESTION: {question}"},
    ]


def generate(question, chunks):
    """Asks Ollama to answer from the chunks. Raises OllamaError if it can't."""
    payload = {
        "model": settings.MODEL_NAME,
        "messages": build_messages(question, chunks),
        "stream": False,
        "options": {"temperature": 0.1},
    }
    try:
        response = requests.post(f"{settings.OLLAMA_URL}/api/chat", json=payload, timeout=120)
    except (requests.exceptions.ConnectionError, requests.exceptions.Timeout) as error:
        raise OllamaError("Ollama is not running. Start it, or check OLLAMA_URL.") from error
    if response.status_code == 404:
        raise OllamaError(f"Model {settings.MODEL_NAME} not found. Run: ollama pull {settings.MODEL_NAME}")
    if not response.ok:
        raise OllamaError(f"Ollama returned status {response.status_code}")
    return response.json()["message"]["content"].strip()


def answer_question(question, n_results=None, max_distance=None):
    """The full pipeline for one question.

    Returns {"answer", "sources", "confidence"}. If nothing is close enough,
    it returns a fallback answer without calling the LLM, so the model never
    gets the chance to make something up.
    """
    chunks = retrieve(question, n_results)
    if not chunks:
        return {"answer": NO_DOCUMENTS_ANSWER, "sources": [], "confidence": "none"}

    confidence = confidence_level(chunks[0]["distance"])
    relevant = filter_by_threshold(chunks, max_distance)
    if not relevant:
        return {"answer": NO_CONTEXT_ANSWER, "sources": [], "confidence": confidence}

    return {"answer": generate(question, relevant), "sources": relevant, "confidence": confidence}


def check_ollama():
    """Returns (ollama_reachable, model_pulled)."""
    try:
        r = requests.get(f"{settings.OLLAMA_URL}/api/tags", timeout=5)
        models = [m["name"] for m in r.json().get("models", [])]
        return r.ok, settings.MODEL_NAME in models
    except requests.exceptions.RequestException:
        return False, False
