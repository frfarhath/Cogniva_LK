# backend/app/embeddings/factory.py
"""Builds the configured embedder, or None when retrieval is not configured."""

from app.core.config import Settings
from app.embeddings.base import Embedder
from app.embeddings.sentence_transformers_embedder import SentenceTransformerEmbedder


def build_embedder(settings: Settings) -> Embedder | None:
    """A blank EMBEDDING_MODEL switches embedding and search off. The model loads lazily."""
    if not settings.embedding_model:
        return None
    return SentenceTransformerEmbedder(
        settings.embedding_model,
        device=settings.embedding_device,
        batch_size=settings.embedding_batch_size,
        query_prefix=settings.embedding_query_prefix,
        passage_prefix=settings.embedding_passage_prefix,
    )