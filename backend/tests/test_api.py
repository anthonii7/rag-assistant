"""Basic API tests. They don't need Ollama running - /health just reports it as unavailable."""

import rag
from fastapi.testclient import TestClient
from main import app

client = TestClient(app)


def test_root_returns_200():
    response = client.get("/")
    assert response.status_code == 200
    assert response.json()["message"] == "RAG API running"


def test_health_returns_expected_fields():
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    for field in ["status", "chromadb", "ollama", "model_available", "ollama_url", "documents"]:
        assert field in data
    assert data["chromadb"] is True
    assert data["ollama"] in ("connected", "unavailable")


def test_stats_has_document_count():
    response = client.get("/stats")
    assert response.status_code == 200
    data = response.json()
    assert "document_count" in data
    assert isinstance(data["document_count"], int)


def test_empty_question_is_rejected():
    response = client.post("/ask", json={"question": "   "})
    assert response.status_code == 422


def test_ask_returns_503_when_ollama_is_down(monkeypatch):
    def ollama_down(question, n_results=None, max_distance=None):
        raise rag.OllamaError("Ollama is not running.")

    monkeypatch.setattr(rag, "answer_question", ollama_down)
    response = client.post("/ask", json={"question": "What is a JOIN?"})
    assert response.status_code == 503
    assert "Ollama" in response.json()["detail"]
