# RAG Assistant

![CI](https://github.com/anthonii7/rag-assistant/actions/workflows/ci.yml/badge.svg)

A question-answering chatbot over my Coding Temple course notes. You ask a question in a Streamlit chat, the FastAPI backend finds the closest chunks in ChromaDB, and a local Ollama model answers using **only** those chunks - with the sources it used and a confidence level. If nothing in the notes is close enough, it says so instead of guessing. All three parts run as Docker containers with `docker compose up`.

## Quick Start

**You need:** Docker Desktop (running). Nothing else - Python, ChromaDB, and Ollama all run inside the containers.

```bash
git clone https://github.com/anthonii7/rag-assistant.git
cd rag-assistant
cp .env.example .env
docker compose up --build -d
```

**Pull the model (first time only, about 1.3 GB):**

```bash
docker compose exec ollama ollama pull llama3.2:1b
```

The model is `llama3.2:1b` - small enough to run on a laptop, and good enough for RAG because the retrieved notes do most of the work. It is saved in the `ollama_models` volume, so you only pull it once.

Then open **http://localhost:8501**.

| URL | What it is |
|---|---|
| http://localhost:8501 | The chat app |
| http://localhost:8000/docs | API docs (Swagger) |
| http://localhost:8000/health | Health check |

Stop everything with `docker compose down`. Documents, the model, and the embedding model cache are kept in volumes, so the next `docker compose up -d` starts in seconds.

## Usage Guide

1. **Check the sidebar.** It should say **API: Connected** and **Ollama: connected**. If the document count is 0, the notes haven't been loaded yet.
2. **Click Re-index Documents.** This loads the 6 files in `backend/docs/` into ChromaDB (44 chunks). The first time takes a little longer because ChromaDB downloads its embedding model. Running it again is safe - it updates instead of duplicating.
3. **Ask a question** in the box at the bottom.
4. **Read the answer.** Under it you'll see:
   - **Confidence** - `high` (best match distance under 0.5), `medium` (under 1.0), or `low`
   - **Sources** - click to expand and see each file, its distance (lower = closer), and the text the answer came from
5. **Clear Chat** starts a new conversation. The chat history is kept while you use the app.

**Questions to try:**

| Question | What happens |
|---|---|
| What does a JOIN do in SQL? | Answer from `databases_sql.txt`, confidence **high** |
| How do I keep values between re-runs in Streamlit? | Answer about `st.session_state` from `streamlit.md` |
| How does JWT authentication work in FastAPI? | Answer from `fastapi.md`, confidence **high** (best distance 0.198) |
| What is cosine similarity? | Answer from `embeddings.md`, confidence **high** (best distance 0.334) |
| What is the best recipe for chocolate chip cookies? | "I don't have relevant information about that in my notes." - blocked by the guardrail, the model is never called |

**To use your own documents:** put `.txt` or `.md` files in `backend/docs/`, run `docker compose up --build -d`, then click **Re-index Documents**.

## Architecture

```
                 ┌──────────────────────┐
 Browser ──────► │ frontend (Streamlit) │  :8501
                 └──────────┬───────────┘
                            │ http://backend:8000
                 ┌──────────▼───────────┐       ┌────────────────────┐
                 │  backend (FastAPI)   │ ────► │  ollama (LLM)      │
                 │  main.py + rag.py    │       │  llama3.2:1b       │
                 └──────────┬───────────┘       └─────────┬──────────┘
                            │                             │
                   chroma_data volume            ollama_models volume
                   chroma_cache volume
```

| Service | Built from | Port on my Mac | Talks to |
|---|---|---|---|
| `frontend` | `frontend/Dockerfile` | 8501 | `API_URL=http://backend:8000` |
| `backend` | `backend/Dockerfile` | 8000 | `OLLAMA_URL=http://ollama:11434` (from `.env`) |
| `ollama` | `ollama/ollama` image | 11435 (11434 is used by the Ollama app on my Mac) | - |

- Inside the Compose network each service reaches the others by **service name** (`backend`, `ollama`), not `localhost`.
- **Volumes:** `chroma_data` (the stored chunks), `chroma_cache` (ChromaDB's embedding model), `ollama_models` (the LLM). All survive `docker compose down` and rebuilds.
- **Healthcheck:** Compose calls the backend's `/health` every 30 seconds.

### How a question is answered (`backend/rag.py`)

```
question
   │
   ▼
retrieve()            ChromaDB finds the 3 closest chunks (all-MiniLM-L6-v2 embeddings, cosine distance)
   │
   ▼
confidence_level()    best distance → high / medium / low
   │
   ▼
filter_by_threshold() GUARDRAIL: drop chunks with distance ≥ 0.8
   │                  nothing left? → "I don't have relevant information..." (LLM not called)
   ▼
build_messages()      system rules (answer only from context, say "I don't know", cite sources)
   │                  + labeled chunks + the question
   ▼
generate()            Ollama /api/chat, temperature 0.1
   │
   ▼
{answer, sources, confidence}
```

**Ingestion:** `load_documents()` reads every `.txt`/`.md` file and `chunk_text()` splits it on blank lines into paragraphs, joining each heading to the paragraph under it (so a chunk is never just a title). Each chunk is stored with `source` and `chunk_index` metadata and an id like `fastapi.md_3`, using `upsert`.

### API (`backend/main.py`)

| Endpoint | What it does |
|---|---|
| `POST /ask` | `{"question", "n_results", "max_distance"}` → `{"answer", "sources", "confidence"}`. 422 for a blank question, 503 if Ollama is down |
| `POST /ingest` | Loads `docs/` into ChromaDB |
| `GET /stats` | `document_count`, source files, LLM and embedding model |
| `GET /health` | ChromaDB, Ollama (`connected`/`unavailable`), model pulled, document count |
| `GET /` | Simple "API running" check |

## Configuration

Every setting comes from `.env` through the `Settings` class in `backend/config.py` - no URLs are hardcoded. `.env.example` lists them all; `.env` is in `.gitignore` and both `.dockerignore` files.

| Setting | Value in `.env.example` | What it controls |
|---|---|---|
| `OLLAMA_URL` | `http://ollama:11434` | Where the backend finds Ollama |
| `MODEL_NAME` | `llama3.2:1b` | Which model answers |
| `CHROMA_PATH` | `/app/chroma_data` | ChromaDB folder (the volume) |
| `COLLECTION_NAME` | `documents` | ChromaDB collection |
| `DOCS_DIRECTORY` | `docs` | Folder that gets ingested |
| `MAX_RESULTS` | `3` | Chunks retrieved per question |
| `CONFIDENCE_THRESHOLD` | `0.8` | Chunks at or above this distance are never sent to the model |
| `DEBUG` | `true` | Prints the loaded settings when the backend starts |

Change a value in `.env` and run `docker compose up -d` - no rebuild needed.

## Project Structure

```
rag-assistant/
├── docker-compose.yml       # backend + frontend + ollama, 3 volumes
├── .env.example             # every setting, no secrets
├── .gitignore
├── .github/workflows/
│   └── ci.yml               # tests, Docker builds, lint on every push
├── stack_test.sh            # starts the stack and checks the services reach each other
├── stack_log.txt            # my output from stack_test.sh
├── backend/
│   ├── Dockerfile
│   ├── .dockerignore
│   ├── requirements.txt     # chromadb and tokenizers pinned
│   ├── config.py            # Settings - every value from an environment variable
│   ├── rag.py               # the RAG pipeline: chunk, ingest, retrieve, guardrail, generate
│   ├── main.py              # FastAPI endpoints and schemas
│   ├── docs/                # 6 files of my course notes
│   └── tests/
│       ├── conftest.py      # separate test ChromaDB folder
│       ├── test_api.py      # 5 endpoint tests
│       └── test_rag.py      # 8 pipeline tests
└── frontend/
    ├── Dockerfile
    ├── .dockerignore
    ├── requirements.txt
    └── app.py               # Streamlit chat
```

## Tests and CI

```bash
cd backend
pip install -r requirements.txt pytest httpx
pytest tests/ -v
```

**13 tests, all passing - none of them need Ollama:**
- `test_api.py`: `/` returns 200; `/health` has all its fields; `/stats` has an integer `document_count`; a blank question returns 422; `/ask` returns 503 when Ollama is down
- `test_rag.py`: headings join their paragraph; every chunk has `source` and `chunk_index`; confidence levels for 3 distances; the threshold drops far chunks; the prompt has the rules, labeled sources, and the question; the no-context fallback **never calls the LLM**

**GitHub Actions** (`.github/workflows/ci.yml`) runs on every push and pull request to `main`: `test` (pytest), `docker` (builds both images), `lint` (ruff). Results are in the **Actions** tab.

## End-to-End Test (on my Mac)

| Check | Result |
|---|---|
| `docker compose up --build` | frontend 8501, backend 8000, ollama 11435 all running |
| Frontend container → backend | `http://backend:8000/health` returned healthy from inside the frontend container |
| `/health` | `healthy`, `"ollama": "connected"`, 44 documents |
| **Re-index Documents** | 0 → 44 documents |
| "What does a JOIN do in SQL?" | Correct answer, confidence **high**, sources from `databases_sql.txt` (best distance 0.290) |
| "How do I keep values between re-runs in Streamlit?" | Correct `st.session_state` answer, sources from `streamlit.md` |
| "What is the best recipe for chocolate chip cookies?" | "I don't have relevant information about that in my notes." - blocked by the 0.8 threshold |
| Rebuilt the backend, then asked a question | `200 in 3.4s` - no re-download thanks to the `chroma_cache` volume |
| GitHub Actions | All 3 jobs passing |

## Problems I Hit and How I Fixed Them

1. **Unpinned versions broke the container.** The first image installed the newest `tokenizers` (1.0.0), which removed a function ChromaDB 1.5.9 uses, so `/ingest` crashed with a 500. Pinning `chromadb==1.5.9` and `tokenizers==0.23.3` fixed it.
2. **CI couldn't pull the base image.** GitHub's shared runner got `429` and then `401` from Docker Hub. The `docker` job now logs out and pulls `python:3.11-slim` from Google's public Docker Hub mirror (`mirror.gcr.io`) first. The Dockerfiles didn't change.
3. **The first question after a rebuild returned a 500.** The backend log showed `httpx.ReadTimeout` inside ChromaDB's `_download_model_if_not_exists`: every new container had to download the embedding model (about 80 MB) again, and the download timed out. Adding the `chroma_cache` volume keeps the model between containers - after the fix, a freshly recreated backend answered in 3.4 seconds.
4. **The threshold was too loose.** In my guardrail experiment, real questions scored 0.29-0.70 but an off-topic cookie question still scored 0.891, so with a 1.0 threshold it reached the model. Lowering it to 0.8 blocks off-topic questions before the LLM is called.

## What I Would Add Next

- Stream the answer word by word with `st.write_stream` so long answers don't feel slow
- Upload documents from the Streamlit sidebar instead of copying them into `backend/docs/`
- Compare paragraph chunking with fixed-size chunking on the same test questions
