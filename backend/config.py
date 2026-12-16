"""All settings for the RAG API in one place.

Every value comes from an environment variable, with a default that works
when running locally without Docker. In Docker Compose the values come
from the .env file (see .env.example).
"""

import os


class Settings:
    """Application settings loaded from environment variables."""

    # Ollama
    OLLAMA_URL: str = os.environ.get("OLLAMA_URL", "http://localhost:11434")
    MODEL_NAME: str = os.environ.get("MODEL_NAME", "llama3.2:1b")

    # ChromaDB
    CHROMA_PATH: str = os.environ.get("CHROMA_PATH", "./rag_api_db")
    COLLECTION_NAME: str = os.environ.get("COLLECTION_NAME", "documents")
    DOCS_DIRECTORY: str = os.environ.get("DOCS_DIRECTORY", "docs")

    # RAG
    MAX_RESULTS: int = int(os.environ.get("MAX_RESULTS", "3"))
    CONFIDENCE_THRESHOLD: float = float(os.environ.get("CONFIDENCE_THRESHOLD", "0.8"))

    # App
    DEBUG: bool = os.environ.get("DEBUG", "false").lower() == "true"


settings = Settings()

if settings.DEBUG:
    print("=== Config ===")
    for name in ["OLLAMA_URL", "MODEL_NAME", "CHROMA_PATH", "COLLECTION_NAME",
                 "DOCS_DIRECTORY", "MAX_RESULTS", "CONFIDENCE_THRESHOLD", "DEBUG"]:
        print(f"  {name} = {getattr(settings, name)}")
