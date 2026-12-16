#!/bin/bash
# Builds and starts all three services, then checks that they talk to each other.
#   bash stack_test.sh 2>&1 | tee stack_log.txt

step() { echo; echo "========== $1 =========="; }

wait_for() {
    for i in $(seq 1 90); do
        curl -s "$1" > /dev/null && return 0
        sleep 2
    done
    echo "$1 did not respond"; return 1
}

if ! docker info > /dev/null 2>&1; then
    echo "Docker is not running. Open Docker Desktop and wait for 'Engine running'."
    exit 1
fi

step "0. Stop the earlier stack so ports 8000 and 11435 are free"
(cd ~/my-rag-pipeline 2>/dev/null && docker compose down)
docker rm -f rag-api > /dev/null 2>&1
[ -f .env ] || cp .env.example .env

step "1. docker compose up --build"
docker compose up --build -d
wait_for http://localhost:8000/
wait_for http://localhost:8501/
docker compose ps

step "2. Model in the Ollama container"
# Reuse the model already downloaded by the earlier stack instead of downloading 1.3 GB again
if ! docker compose exec ollama ollama list | grep -q "llama3.2:1b"; then
    if docker volume inspect my-rag-pipeline_ollama_models > /dev/null 2>&1; then
        echo "Copying llama3.2:1b from the my-rag-pipeline volume..."
        docker run --rm -v my-rag-pipeline_ollama_models:/from -v rag-assistant_ollama_models:/to \
            python:3.11-slim cp -a /from/. /to/
    else
        docker compose exec ollama ollama pull llama3.2:1b
    fi
fi
docker compose exec ollama ollama list

step "3. Backend health"
curl -s http://localhost:8000/health; echo

step "4. Frontend can reach the backend (from inside the frontend container)"
docker compose exec frontend python -c "import requests; print(requests.get('http://backend:8000/health').json())"

step "5. Frontend page"
curl -s -o /dev/null -w "http://localhost:8501 returned %{http_code}\n" http://localhost:8501/

step "6. Backend healthcheck status"
sleep 5
docker inspect --format '{{.State.Health.Status}}' rag-assistant-backend-1

step "Done. Open http://localhost:8501"
