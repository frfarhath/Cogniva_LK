# backend/tests/test_latency_fixes.py
"""Regression tests: CORS allows PUT, token verification is single flight, embedding is sliced."""

import json
import threading
import time
from types import SimpleNamespace

import httpx
import jwt
import numpy as np
from cryptography.hazmat.primitives.serialization import load_pem_public_key

from app.auth import clerk as clerk_module
from app.auth.clerk import ClerkVerifier
from app.embeddings.sentence_transformers_embedder import SentenceTransformerEmbedder
from tests.conftest import TEST_ISSUER


def test_cors_preflight_allows_put(client):
    response = client.options(
        "/api/v1/documents/x/chat/messages/y",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "PUT",
            "Access-Control-Request-Headers": "authorization,content-type",
        },
    )
    assert response.status_code == 200
    assert "PUT" in response.headers["access-control-allow-methods"]


def test_concurrent_requests_with_one_token_verify_it_once(settings, tokens, monkeypatch):
    calls: list[int] = []

    def slow_authenticate(_request, _options):
        calls.append(1)
        time.sleep(0.2)
        payload = {
            "sub": "user_alice",
            "sid": "sess_1",
            "iss": TEST_ISSUER,
            "exp": time.time() + 60,
        }
        return SimpleNamespace(is_signed_in=True, payload=payload)

    monkeypatch.setattr(clerk_module, "authenticate_request", slow_authenticate)
    verifier = ClerkVerifier(settings)
    token = tokens.make("user_alice")
    results = []

    def work():
        results.append(verifier.verify(object(), token))

    threads = [threading.Thread(target=work) for _ in range(6)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert len(calls) == 1
    assert {principal.clerk_user_id for principal in results} == {"user_alice"}


class CountingModel:
    def __init__(self):
        self.sizes: list[int] = []

    def encode(self, texts, **_kwargs):
        self.sizes.append(len(texts))
        return np.ones((len(texts), 4), dtype=np.float32)


def test_passages_are_encoded_in_slices_so_queries_can_interleave():
    embedder = SentenceTransformerEmbedder("some-model", batch_size=2)
    model = CountingModel()
    embedder._model = model

    vectors = embedder.embed_passages([f"text {i}" for i in range(7)])

    assert vectors.shape == (7, 4)
    assert model.sizes == [4, 3]


def test_without_jwt_key_signing_keys_are_fetched_once_from_the_issuer(
    client_factory, rsa_keys, tokens, monkeypatch
):
    public = load_pem_public_key(rsa_keys["primary"]["public"].encode())
    jwk = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(public))
    jwk["kid"] = "test-key"  # the kid used by TokenFactory
    urls: list[str] = []

    def fake_get(url, **_kwargs):
        urls.append(url)
        return httpx.Response(200, json={"keys": [jwk]}, request=httpx.Request("GET", url))

    monkeypatch.setattr(clerk_module.httpx, "get", fake_get)
    client = client_factory(clerk_jwt_key=None)

    for _ in range(3):
        response = client.get(
            "/api/v1/me", headers={"Authorization": f"Bearer {tokens.make('user_alice')}"}
        )
        assert response.status_code == 200, response.text
    assert urls == [f"{TEST_ISSUER}/.well-known/jwks.json"]
