"""Tests for the RAG pipeline in rag.py. None of them need Ollama."""

import pytest
import rag


def test_chunk_text_joins_headings_to_paragraphs():
    content = "# Title\n\n## Section\n\nFirst paragraph.\n\nSecond paragraph."
    chunks = rag.chunk_text(content)
    assert chunks == ["# Title\n## Section\nFirst paragraph.", "Second paragraph."]


def test_load_documents_adds_source_and_chunk_index():
    chunks = rag.load_documents("docs")
    assert len(chunks) > 0
    first = chunks[0]
    assert set(first["metadata"]) == {"source", "chunk_index"}
    assert first["id"] == f"{first['metadata']['source']}_{first['metadata']['chunk_index']}"


@pytest.mark.parametrize("distance, expected", [(0.3, "high"), (0.7, "medium"), (1.2, "low")])
def test_confidence_level(distance, expected):
    assert rag.confidence_level(distance) == expected


def test_filter_by_threshold_drops_far_chunks():
    chunks = [{"text": "a", "source": "a.md", "distance": 0.4},
              {"text": "b", "source": "b.md", "distance": 0.9}]
    assert [c["source"] for c in rag.filter_by_threshold(chunks, 0.8)] == ["a.md"]


def test_build_messages_has_rules_context_and_question():
    chunks = [{"text": "Use st.session_state.", "source": "streamlit.md", "distance": 0.5}]
    messages = rag.build_messages("How do I keep values?", chunks)
    assert messages[0]["role"] == "system"
    assert "ONLY" in messages[0]["content"]
    assert "[Source: streamlit.md]" in messages[1]["content"]
    assert "How do I keep values?" in messages[1]["content"]


def test_no_context_fallback_does_not_call_the_llm(monkeypatch):
    far_chunk = [{"text": "Cookies need flour.", "source": "x.md", "distance": 0.95}]
    monkeypatch.setattr(rag, "retrieve", lambda question, n_results=None: far_chunk)

    def fail_if_called(question, chunks):
        raise AssertionError("generate() should not be called")

    monkeypatch.setattr(rag, "generate", fail_if_called)
    result = rag.answer_question("What is the best cookie recipe?", max_distance=0.8)
    assert result["answer"] == rag.NO_CONTEXT_ANSWER
    assert result["sources"] == []
