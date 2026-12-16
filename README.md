# RAG Assistant

A question-answering app over my Coding Temple course notes. Ask a question in a Streamlit chat, the FastAPI backend finds the closest chunks in ChromaDB, and a local Ollama model answers using only those chunks, with the sources it used. All three parts run as Docker containers with one command.

## Run it

```bash
cp .env.example .env
docker compose up --build -d
docker compose exec ollama ollama pull llama3.2:1b   # first time only (1.3 GB)
```

- Streamlit app: http://localhost:8501 - click **Re-index Documents**, then ask a question
- API docs: http://localhost:8000/docs
- Health: http://localhost:8000/health

Stop with `docker compose down` (documents and the model are kept in volumes).

## Architecture

```
Browser ──► frontend (Streamlit, :8501) ──► backend (FastAPI, :8000) ──► ollama (LLM, :11434 inside / 11435 on my Mac)
                                                    │
                                                    └──► ChromaDB (chroma_data volume)
```

| Service | Built from | Port | Talks to |
|---|---|---|---|
| `frontend` | `frontend/Dockerfile` | 8501 | `API_URL=http://backend:8000` |
| `backend` | `backend/Dockerfile` | 8000 | `OLLAMA_URL=http://ollama:11434` (from `.env`) |
| `ollama` | `ollama/ollama` image | 11435 on my Mac (11434 is used by my Ollama app) | - |

- Inside the Compose network each service reaches the others by **service name** (`backend`, `ollama`), not `localhost`.
- **Volumes:** `chroma_data` (documents) and `ollama_models` (the model) survive `docker compose down`.
- **Healthcheck:** Compose calls the backend's `/health` every 30 seconds (with Python, since `python:3.11-slim` has no curl).
- **Config:** the backend reads every setting from `.env` through `config.py`. `.env.example` lists them, and `.env` is in `.gitignore` and both `.dockerignore` files.

## Project Structure

```
rag-assistant/
├── docker-compose.yml
├── .env.example
├── .gitignore
├── stack_test.sh          # starts the stack and checks the services can reach each other
├── stack_log.txt          # my output from stack_test.sh
├── backend/
│   ├── Dockerfile
│   ├── .dockerignore
│   ├── requirements.txt   # chromadb and tokenizers pinned
│   ├── config.py          # Settings class - every value from an environment variable
│   ├── main.py            # FastAPI: /ask, /ingest, /stats, /health, /
│   ├── my_rag.py          # loads docs/ and splits them into paragraph chunks
│   └── docs/              # 6 files of my course notes
└── frontend/
    ├── Dockerfile
    ├── .dockerignore
    ├── requirements.txt
    └── app.py             # Streamlit chat
```

## The Streamlit App

- **Sidebar:** API status, Ollama status, document count, **Re-index Documents**, **Clear Chat**
- **Chat:** history kept in `st.session_state`, a spinner while the model answers
- **Every answer** shows its confidence and a **Sources** expander with each file, its distance, and the text
- **Errors:** "API not available" if the backend is down, and the backend's 503 message if Ollama isn't running

## End-to-End Test (on my Mac)

`stack_test.sh` output is in [stack_log.txt](stack_log.txt). Then I tested the app in the browser.

| Check | Result |
|---|---|
| `docker compose up --build` | All three containers running: frontend 8501, backend 8000, ollama 11435 |
| Model | Copied `llama3.2:1b` from my earlier stack's volume instead of downloading it again |
| `/health` | `healthy`, `"ollama": "connected"` at `http://ollama:11434` |
| Frontend container → backend | `requests.get("http://backend:8000/health")` from inside the frontend container returned healthy |
| http://localhost:8501 | Loaded: "API: Connected", "Ollama: connected", Documents 0 |
| **Re-index Documents** | Documents went from 0 to **44** (the first time also downloads ChromaDB's embedding model in the container) |
| Asked "How do I keep values between re-runs in Streamlit?" | Correct `st.session_state` answer, confidence medium, Sources: streamlit.md (0.523, 0.676, 0.697) |
| Asked "What is the difference between a Docker image and a container?" | "I don't know." - my notes don't cover Docker, so the guardrails stopped it from making something up |
| http://localhost:8000/health after testing | `healthy`, 44 documents |
