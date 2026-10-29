# backend/tests/test_vectors.py
"""Vector byte conversion and the test embedder."""

import numpy as np
import pytest

from app.embeddings.vectors import bytes_to_matrix, vector_to_bytes
from tests.fake_embedder import HashingEmbedder


def test_vector_bytes_roundtrip():
    vectors = np.arange(12, dtype=np.float32).reshape(3, 4)
    blobs = [vector_to_bytes(row) for row in vectors]
    assert all(len(blob) == 16 for blob in blobs)
    assert np.array_equal(bytes_to_matrix(blobs, 4), vectors)


def test_empty_input_gives_an_empty_matrix():
    assert bytes_to_matrix([], 4).shape == (0, 4)


def test_wrong_sizes_are_rejected():
    with pytest.raises(ValueError):
        bytes_to_matrix([b"\x00" * 15], 4)
    with pytest.raises(ValueError):
        vector_to_bytes(np.zeros((2, 2)))
    with pytest.raises(ValueError):
        vector_to_bytes(np.zeros(0))


def test_hashing_embedder_is_normalized_and_rewards_shared_words():
    embedder = HashingEmbedder()
    texts = ["mitochondria produce energy", "mitochondria energy cell", "volcanoes erupt lava"]
    matrix = embedder.embed_passages(texts)
    assert matrix.shape == (3, embedder.dimension) and matrix.dtype == np.float32
    assert np.allclose(np.linalg.norm(matrix, axis=1), 1.0, atol=1e-5)

    query = embedder.embed_query("how do mitochondria make energy")
    scores = matrix @ query
    assert scores[0] > scores[2] and scores[1] > scores[2]
    assert embedder.embed_passages([]).shape == (0, embedder.dimension)