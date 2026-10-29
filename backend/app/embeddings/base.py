# backend/app/embeddings/base.py
"""The embedder interface. The rest of the app depends on this, never on a library."""

from collections.abc import Sequence
from typing import Protocol

import numpy as np


class EmbeddingError(Exception):
    """An embedding failure. The message is safe to show; details are logged server-side."""


class Embedder(Protocol):
    """Turns text into L2-normalized float32 vectors.

    Passages (stored chunks) and queries are embedded separately because some model families
    need different prefixes for them.
    """

    @property
    def model_name(self) -> str: ...

    @property
    def dimension(self) -> int: ...

    def embed_passages(self, texts: Sequence[str]) -> np.ndarray:
        """Shape (len(texts), dimension), float32, rows L2-normalized."""
        ...

    def embed_query(self, text: str) -> np.ndarray:
        """Shape (dimension,), float32, L2-normalized."""
        ...