from __future__ import annotations

import httpx
import numpy as np

from app.embeddings import HttpEmbedder
from app.llm import HttpChatClient


def test_http_chat_client_parses_response(monkeypatch):
    def handler(request: httpx.Request) -> httpx.Response:
        assert str(request.url).endswith("/chat/completions")
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": "Reset via the identity portal."}}]},
        )

    transport = httpx.MockTransport(handler)
    original = httpx.Client

    def factory(*args, **kwargs):
        kwargs["transport"] = transport
        return original(*args, **kwargs)

    monkeypatch.setattr(httpx, "Client", factory)
    client = HttpChatClient(base_url="http://gateway.test/v1", api_key="k", model="m")
    text = client.complete(system="s", user="u")
    assert "identity portal" in text


def test_http_embedder_parses_response(monkeypatch):
    def handler(request: httpx.Request) -> httpx.Response:
        assert str(request.url).endswith("/embeddings")
        return httpx.Response(
            200,
            json={
                "data": [
                    {"index": 1, "embedding": [0.0, 1.0]},
                    {"index": 0, "embedding": [1.0, 0.0]},
                ]
            },
        )

    transport = httpx.MockTransport(handler)
    original = httpx.Client

    def factory(*args, **kwargs):
        kwargs["transport"] = transport
        return original(*args, **kwargs)

    monkeypatch.setattr(httpx, "Client", factory)
    embedder = HttpEmbedder(base_url="http://gateway.test/v1", api_key="k", model="e")
    vectors = embedder.embed(["a", "b"])
    assert vectors.shape == (2, 2)
    np.testing.assert_allclose(vectors[0], [1.0, 0.0])
