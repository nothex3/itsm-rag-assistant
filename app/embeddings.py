"""Embedding providers: hashing stub (offline) or OpenAI-compatible HTTP."""

from __future__ import annotations

import hashlib
import re
from typing import Protocol

import httpx
import numpy as np

_TOKEN = re.compile(r"[a-z0-9а-яё]+", re.IGNORECASE)


class Embedder(Protocol):
    def embed(self, texts: list[str]) -> np.ndarray: ...


class HashingEmbedder:
    """Deterministic bag-of-tokens hashing embedder for local/stub mode."""

    def __init__(self, dim: int = 256) -> None:
        self.dim = dim

    def embed(self, texts: list[str]) -> np.ndarray:
        vectors = np.zeros((len(texts), self.dim), dtype=np.float32)
        for i, text in enumerate(texts):
            tokens = _TOKEN.findall(text.lower())
            if not tokens:
                vectors[i, 0] = 1.0
                continue
            for token in tokens:
                digest = hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest()
                idx = int.from_bytes(digest[:4], "little") % self.dim
                sign = 1.0 if digest[4] % 2 == 0 else -1.0
                vectors[i, idx] += sign
            norm = np.linalg.norm(vectors[i])
            if norm > 0:
                vectors[i] /= norm
        return vectors


class HttpEmbedder:
    """OpenAI-compatible embeddings client (`POST /v1/embeddings`)."""

    def __init__(
        self,
        *,
        base_url: str,
        api_key: str,
        model: str,
        timeout: float = 30.0,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.timeout = timeout

    def embed(self, texts: list[str]) -> np.ndarray:
        if not texts:
            return np.zeros((0, 0), dtype=np.float32)
        payload = {"model": self.model, "input": texts}
        headers = {"Authorization": f"Bearer {self.api_key}"}
        with httpx.Client(timeout=self.timeout) as client:
            response = client.post(f"{self.base_url}/embeddings", json=payload, headers=headers)
            response.raise_for_status()
            data = response.json()["data"]
            data = sorted(data, key=lambda row: row["index"])
            return np.asarray([row["embedding"] for row in data], dtype=np.float32)


def build_embedder(
    provider: str,
    *,
    dim: int,
    base_url: str,
    api_key: str,
    model: str,
) -> Embedder:
    if provider == "stub":
        return HashingEmbedder(dim=dim)
    if provider == "http":
        return HttpEmbedder(base_url=base_url, api_key=api_key, model=model)
    raise ValueError(f"Unknown embed provider: {provider}")
