# backend/tests/fake_embedder.py
"""A deterministic embedder for tests: no model download, no network.

Words are hashed into a small vector, so texts that share words get higher cosine similarity.
This is NOT a real model; it only makes retrieval behaviour testable.
"""

import hashlib
import re
from collections.abc import Sequence

import numpy as np


class HashingEmbedder:
    def __init__(self, dimension: int = 64, model_name: str = "hashing-test") -> None:
        self._dimension = dimension
        self._model_name = model_name

    @property
    def model_name(self) -> str:
        return self._model_name

    @property
    def dimension(self) -> int:
        return self._dimension

    def _vector(self, text: str) -> np.ndarray:
        vector = np.zeros(self._dimension, dtype=np.float32)
        for word in re.findall(r"\w+", text.casefold()):
            digest = int(hashlib.sha256(word.encode("utf-8")).hexdigest(), 16)
            vector[digest % self._dimension] += 1.0
        norm = float(np.linalg.norm(vector))
        if norm == 0.0:
            vector[0] = 1.0
            return vector
        return vector / norm

    def embed_passages(self, texts: Sequence[str]) -> np.ndarray:
        if not texts:
            return np.empty((0, self._dimension), dtype=np.float32)
        return np.stack([self._vector(text) for text in texts]).astype(np.float32)

    def embed_query(self, text: str) -> np.ndarray:
        return self._vector(text)