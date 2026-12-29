from functools import lru_cache
from pathlib import Path

import chromadb
from chromadb.api import ClientAPI
from chromadb.api.models.Collection import Collection
from chromadb.utils.embedding_functions import DefaultEmbeddingFunction

from backend.core.config import get_settings


@lru_cache
def get_embedding_function():
    """Return the embedding function used by ChromaDB collections.

    Uses SentenceTransformers if installed; otherwise falls back to ChromaDB's
    built-in ONNX all-MiniLM-L6-v2 DefaultEmbeddingFunction.
    """
    settings = get_settings()
    try:
        from chromadb.utils.embedding_functions import (
            SentenceTransformerEmbeddingFunction,
        )
        import sentence_transformers  # noqa: F401

        return SentenceTransformerEmbeddingFunction(
            model_name=settings.EMBEDDING_MODEL_NAME
        )
    except ImportError:
        return DefaultEmbeddingFunction()


def get_chroma_client(persist_dir: str | None = None) -> ClientAPI:
    """Create a persistent ChromaDB client."""
    settings = get_settings()
    target_dir = Path(persist_dir or settings.CHROMA_PERSIST_DIR)
    target_dir.mkdir(parents=True, exist_ok=True)
    return chromadb.PersistentClient(path=str(target_dir))


def get_policy_collection(
    persist_dir: str | None = None,
    collection_name: str | None = None,
) -> Collection:
    """Get or create the HR policies ChromaDB collection."""
    settings = get_settings()
    client = get_chroma_client(persist_dir=persist_dir)
    return client.get_or_create_collection(
        name=collection_name or settings.CHROMA_COLLECTION_NAME,
        embedding_function=get_embedding_function(),
        metadata={"hnsw:space": "cosine"},
    )
