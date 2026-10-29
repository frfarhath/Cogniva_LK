# backend/app/embeddings/vectors.py
"""Converting vectors to and from the bytes stored in the database (float32, native order)."""

from collections.abc import Sequence

import numpy as np

FLOAT32_BYTES = 4


def vector_to_bytes(vector: np.ndarray) -> bytes:
    array = np.ascontiguousarray(vector, dtype=np.float32)
    if array.ndim != 1 or array.size == 0:
        raise ValueError("A vector must be a non-empty 1-D array.")
    return array.tobytes()


def bytes_to_matrix(blobs: Sequence[bytes], dimension: int) -> np.ndarray:
    """Stack stored vectors into a (len(blobs), dimension) float32 matrix."""
    if dimension < 1:
        raise ValueError("dimension must be positive.")
    matrix = np.empty((len(blobs), dimension), dtype=np.float32)
    for row, blob in enumerate(blobs):
        if len(blob) != dimension * FLOAT32_BYTES:
            raise ValueError(f"Vector {row} has {len(blob)} bytes; expected {dimension * 4}.")
        matrix[row] = np.frombuffer(blob, dtype=np.float32)
    return matrix