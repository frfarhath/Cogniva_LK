# backend/tests/test_embedder_factory.py
"""The embedder factory (no model is downloaded or loaded)."""

from app.core.config import Settings
from app.embeddings.factory import build_embedder
from app.embeddings.sentence_transformers_embedder import SentenceTransformerEmbedder

MODEL = "sentence-transformers/all-MiniLM-L6-v2"


def test_blank_model_switches_retrieval_off():
    assert build_embedder(Settings(_env_file=None, embedding_model="")) is None


def test_configured_model_gives_a_lazy_embedder():
    embedder = build_embedder(Settings(_env_file=None, embedding_model=MODEL))
    assert isinstance(embedder, SentenceTransformerEmbedder)
    assert embedder.model_name == MODEL