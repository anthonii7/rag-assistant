"""My RAG pipeline: ingest my course notes, retrieve the best chunks
from ChromaDB, and have a local Ollama model answer from them.

    ollama serve                      (in another terminal)
    python my_rag.py                  ask questions until you type quit
    python my_rag.py --test           run the 3 test questions and save test_results.md
"""

import os
import sys

import chromadb
import requests

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")  # set OLLAMA_URL to use Ollama on another computer
MODEL = "llama3.2:1b"
DOCS_DIR = "docs"
CHROMA_PATH = "./rag_chroma"
COLLECTION_NAME = "my_notes"
TOP_K = 3

SYSTEM_PROMPT = (
    "You are a study assistant for a student learning Python and AI engineering. "
    "Answer the question using ONLY the context provided. "
    "If the context does not contain the answer, say: "
    "\"I don't have information about that in my notes.\" "
    "Do not use outside knowledge. "
    "Cite the source file for every fact, like [Source: fastapi.md]. "
    "Keep the answer under 150 words."
)

TEST_QUESTIONS = [
    ("Answerable", "How do I keep values between re-runs in Streamlit?"),
    ("Related, not directly covered", "How do I deploy a FastAPI app to the cloud?"),
    ("Out of scope", "What is the best recipe for chocolate chip cookies?"),
]


# ---------- Step 1: Ingest ----------
def load_documents(directory=DOCS_DIR):
    """Loads .txt and .md files and splits each one into paragraph chunks.

    A heading line is joined to the paragraph after it, so a chunk is never
    just a title on its own.
    """
    chunks = []
    for filename in sorted(os.listdir(directory)):
        if not filename.endswith((".txt", ".md")):
            continue
        with open(os.path.join(directory, filename), "r", encoding="utf-8") as f:
            content = f.read()

        paragraphs = [p.strip() for p in content.split("\n\n") if p.strip()]
        merged = []
        heading = ""
        for para in paragraphs:
            is_heading = para.startswith("#") or (len(para) < 60 and "\n" not in para and not para.endswith("."))
            if is_heading:
                heading = (heading + "\n" + para).strip()
                continue
            merged.append((heading + "\n" + para).strip() if heading else para)
            heading = ""

        for i, text in enumerate(merged):
            chunks.append({
                "id": f"{filename}_{i}",
                "text": text,
                "metadata": {"source": filename, "chunk_index": i},
            })
    return chunks


def get_collection():
    """Opens (or creates) the persistent ChromaDB collection."""
    client = chromadb.PersistentClient(path=CHROMA_PATH)
    return client.get_or_create_collection(
        name=COLLECTION_NAME,
        configuration={"hnsw": {"space": "cosine"}},
    )


def ingest(collection, directory=DOCS_DIR):
    """Stores every chunk in ChromaDB. Upsert means re-running is safe."""
    chunks = load_documents(directory)
    if not chunks:
        print("No documents found in", directory)
        return 0
    collection.upsert(
        ids=[c["id"] for c in chunks],
        documents=[c["text"] for c in chunks],
        metadatas=[c["metadata"] for c in chunks],
    )
    return len(chunks)


# ---------- Step 2: Retrieve ----------
def retrieve(collection, question, n_results=TOP_K):
    """Returns the top chunks for a question with source and distance."""
    results = collection.query(query_texts=[question], n_results=n_results)
    return [
        {"text": text, "source": meta["source"], "chunk_index": meta["chunk_index"], "distance": dist}
        for text, meta, dist in zip(results["documents"][0], results["metadatas"][0], results["distances"][0])
    ]


# ---------- Step 3: Generate ----------
def build_prompt(question, chunks):
    """Puts the retrieved chunks and the question into one user message."""
    context = "\n\n".join(f"[Source: {c['source']}]\n{c['text']}" for c in chunks)
    return f"CONTEXT:\n{context}\n\nQUESTION: {question}"


def generate(question, chunks):
    """Asks Ollama to answer from the chunks.

    Returns the answer text, or an error message if Ollama can't be reached.
    """
    payload = {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": build_prompt(question, chunks)},
        ],
        "stream": False,
        "options": {"temperature": 0.1},
    }
    try:
        response = requests.post(f"{OLLAMA_URL}/api/chat", json=payload, timeout=120)
    except requests.exceptions.ConnectionError:
        return "[Error] Can't reach Ollama. Start it with: ollama serve"
    except requests.exceptions.Timeout:
        return "[Error] Ollama took too long to respond. Try again."

    if response.status_code == 404:
        return f"[Error] Model {MODEL} not found. Pull it with: ollama pull {MODEL}"
    if not response.ok:
        return f"[Error] Ollama returned status {response.status_code}"
    return response.json()["message"]["content"].strip()


# ---------- Putting it together ----------
def ask(collection, question):
    """Runs the full pipeline for one question and prints each step."""
    chunks = retrieve(collection, question)

    print("\nRetrieved chunks:")
    for i, c in enumerate(chunks, start=1):
        preview = c["text"].replace("\n", " ")[:90]
        print(f"  {i}. {c['source']} (chunk {c['chunk_index']}, distance {c['distance']:.3f}) {preview}...")

    answer = generate(question, chunks)
    print(f"\nAnswer:\n{answer}\n")
    return chunks, answer


def run_tests(collection):
    """Runs the 3 test questions and saves the results to test_results.md."""
    lines = ["# Test Results", "", f"Model: {MODEL}", ""]
    for label, question in TEST_QUESTIONS:
        print("=" * 60)
        print(f"{label}: {question}")
        chunks, answer = ask(collection, question)

        lines.append(f"## {label}")
        lines.append(f"**Question:** {question}")
        lines.append("")
        lines.append("**Retrieved chunks:**")
        for c in chunks:
            lines.append(f"- {c['source']} (chunk {c['chunk_index']}, distance {c['distance']:.3f})")
        lines.append("")
        lines.append("**Answer:**")
        lines.append("")
        lines.append(answer)
        lines.append("")

    with open("test_results.md", "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print("Saved test_results.md")


if __name__ == "__main__":
    collection = get_collection()
    count = ingest(collection)
    print(f"Indexed {count} chunks from {DOCS_DIR}/")

    if "--test" in sys.argv:
        run_tests(collection)
    else:
        print("Ask a question about my notes (type 'quit' to stop).")
        while True:
            question = input("\nYou: ").strip()
            if question.lower() == "quit":
                print("Goodbye!")
                break
            if not question:
                print("Please type a question.")
                continue
            ask(collection, question)
