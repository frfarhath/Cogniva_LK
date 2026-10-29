# backend/app/embeddings/sentence_transformers_embedder.py
"""Local embeddings with sentence-transformers.

The library (and PyTorch) is imported lazily on first use, so importing this module is cheap and
tests never need it. All encoding runs under one lock: the model is loaded once and used by one
thread at a time, which is the conservative choice for several ingestion workers.
"""

import logging
import threading
from collections.abc import Sequence
from typing import Any

import numpy as np

from app.embeddings.base import EmbeddingError

logger = logging.getLogger(__name__)


class SentenceTransformerEmbedder:
    def __init__(
        self,
        model_name: str,
        *,
        device: str = "cpu",
        batch_size: int = 32,
        query_prefix: str = "",
        passage_prefix: str = "",
    ) -> None:
        if not model_name:
            raise ValueError("model_name is required.")
        self._model_name = model_name
        self._device = device
        self._batch_size = batch_size
        self._query_prefix = query_prefix
        self._passage_prefix = passage_prefix
        self._lock = threading.RLock()
        self._model: Any = None
        self._dimension: int | None = None

    @property
    def model_name(self) -> str:
        return self._model_name

    @property
    def dimension(self) -> int:
        with self._lock:
            if self._dimension is None:
                probe = self._encode([self._passage_prefix + "dimension probe"])
                self._dimension = int(probe.shape[1])
            return self._dimension

    def _load(self) -> Any:
        if self._model is None:
            try:
                from sentence_transformers import SentenceTransformer

                self._model = SentenceTransformer(self._model_name, device=self._device)
            except Exception:
                logger.error("embedding_model_load_failed", exc_info=True)
                raise EmbeddingError("The embedding model could not be loaded.") from None
        return self._model

    def _encode(self, texts: list[str]) -> np.ndarray:
        with self._lock:
            model = self._load()
            try:
                vectors = model.encode(
                    texts,
                    batch_size=self._batch_size,
                    normalize_embeddings=True,
                    convert_to_numpy=True,
                    show_progress_bar=False,
                )
            except Exception:
                logger.error("embedding_failed", extra={"texts": len(texts)}, exc_info=True)
                raise EmbeddingError("Embedding the text failed.") from None
        matrix = np.asarray(vectors, dtype=np.float32)
        if matrix.ndim != 2 or matrix.shape[0] != len(texts) or not np.isfinite(matrix).all():
            raise EmbeddingError("The embedding model returned unusable vectors.")
        return np.ascontiguousarray(matrix)

    def embed_passages(self, texts: Sequence[str]) -> np.ndarray:
        if not texts:
            return np.empty((0, self.dimension), dtype=np.float32)
        return self._encode([self._passage_prefix + text for text in texts])

    def embed_query(self, text: str) -> np.ndarray:
        return self._encode([self._query_prefix + text])[0]