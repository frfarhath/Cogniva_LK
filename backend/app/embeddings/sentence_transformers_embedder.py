# backend/app/embeddings/sentence_transformers_embedder.py
"""Local embeddings with sentence-transformers.

The library (and PyTorch) is imported lazily on first use, so importing this module is cheap and
tests never need it. The model is loaded once and used by one thread at a time.

Latency rules:
  * The model is loaded from the local cache first (no network calls). Only when it is not cached
    yet is it downloaded.
  * Passages are encoded in slices and the lock is released between slices, so a chat question
    (embed_query) never waits for a whole document to finish embedding.
  * PyTorch is told to leave one CPU core free, so the API stays responsive while embedding.
"""

import logging
import os
import threading
import time
from collections.abc import Sequence
from typing import Any

import numpy as np

from app.embeddings.base import EmbeddingError

logger = logging.getLogger(__name__)

# One lock slice = batch_size * this factor passages.
PASSAGE_SLICE_FACTOR = 2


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

    @staticmethod
    def _leave_one_core_free() -> None:
        """Keep one core for the web server while the model is working."""
        try:
            import torch

            cores = os.cpu_count() or 1
            if cores > 1:
                torch.set_num_threads(cores - 1)
        except Exception:
            logger.debug("torch_thread_limit_skipped", exc_info=True)

    def _load(self) -> Any:
        if self._model is None:
            started = time.perf_counter()
            try:
                # Do not import TensorFlow/Flax just because they happen to be installed.
                os.environ.setdefault("USE_TF", "0")
                os.environ.setdefault("USE_FLAX", "0")
                os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
                from sentence_transformers import SentenceTransformer

                try:
                    # Cached model: no round trips to huggingface.co.
                    self._model = SentenceTransformer(
                        self._model_name, device=self._device, local_files_only=True
                    )
                    source = "cache"
                except Exception:
                    # Not cached yet (or an old library): download it once.
                    self._model = SentenceTransformer(self._model_name, device=self._device)
                    source = "download"
                self._leave_one_core_free()
            except Exception:
                logger.error("embedding_model_load_failed", exc_info=True)
                raise EmbeddingError("The embedding model could not be loaded.") from None
            logger.info(
                "embedding_model_loaded",
                extra={
                    "source": source,
                    "duration_ms": round((time.perf_counter() - started) * 1000, 1),
                },
            )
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
        prefixed = [self._passage_prefix + text for text in texts]
        step = max(1, self._batch_size * PASSAGE_SLICE_FACTOR)
        # _encode takes the lock per slice, so queries can run between slices.
        parts = [self._encode(prefixed[i : i + step]) for i in range(0, len(prefixed), step)]
        return np.ascontiguousarray(np.vstack(parts), dtype=np.float32)

    def embed_query(self, text: str) -> np.ndarray:
        return self._encode([self._query_prefix + text])[0]