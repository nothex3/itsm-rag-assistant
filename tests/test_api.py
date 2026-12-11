from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

import app.main as main
from app.config import Settings, get_settings
from app.service import RagService

ROOT = Path(__file__).resolve().parents[1]


def test_health_ingest_ask(tmp_path: Path, monkeypatch):
    settings = Settings(
        llm_provider="stub",
        embed_provider="stub",
        store_backend="local",
        local_store_path=str(tmp_path / "api_store.npz"),
        docs_dir=str(ROOT / "docs" / "kb"),
    )
    get_settings.cache_clear()
    monkeypatch.setattr(main, "_service", RagService(settings))
    monkeypatch.setattr(main, "get_settings", lambda: settings)

    client = TestClient(main.app)
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    ingest = client.post("/ingest", json={"reset": True})
    assert ingest.status_code == 200
    body = ingest.json()
    assert body["documents"] >= 10
    assert body["chunks"] >= 10

    ask = client.post("/ask", json={"question": "What is the P1 incident response target?"})
    assert ask.status_code == 200
    payload = ask.json()
    assert payload["citations"]
    assert any(c["doc_id"] == "incident-management" for c in payload["citations"])
    assert payload["answer"]


def test_stub_llm_and_http_embedder_shape(tmp_path: Path):
    from app.embeddings import HashingEmbedder
    from app.llm import StubChatClient

    vectors = HashingEmbedder(dim=32).embed(["password reset portal", "vpn client setup"])
    assert vectors.shape == (2, 32)

    answer = StubChatClient().complete(
        system="sys",
        user="Context:\nUse the identity portal to reset passwords.\n\nQuestion:\nHow to reset password?",
    )
    assert "portal" in answer.lower() or "password" in answer.lower()


def _api_client(tmp_path: Path, monkeypatch, *, admin_token: str = "") -> TestClient:
    settings = Settings(
        llm_provider="stub",
        embed_provider="stub",
        store_backend="local",
        local_store_path=str(tmp_path / "api_store.npz"),
        docs_dir=str(ROOT / "docs" / "kb"),
        admin_token=admin_token,
    )
    get_settings.cache_clear()
    monkeypatch.setattr(main, "_service", RagService(settings))
    monkeypatch.setattr(main, "get_settings", lambda: settings)
    return TestClient(main.app)


def test_ingest_open_when_admin_token_unset(tmp_path: Path, monkeypatch):
    client = _api_client(tmp_path, monkeypatch, admin_token="")
    ingest = client.post("/ingest", json={"reset": True})
    assert ingest.status_code == 200


def test_ingest_requires_admin_token_when_configured(tmp_path: Path, monkeypatch):
    client = _api_client(tmp_path, monkeypatch, admin_token="secret-admin")

    denied = client.post("/ingest", json={"reset": True})
    assert denied.status_code == 401

    wrong = client.post(
        "/ingest",
        json={"reset": True},
        headers={"Authorization": "Bearer wrong"},
    )
    assert wrong.status_code == 401

    ok_bearer = client.post(
        "/ingest",
        json={"reset": True},
        headers={"Authorization": "Bearer secret-admin"},
    )
    assert ok_bearer.status_code == 200
    assert ok_bearer.json()["documents"] >= 10

    ok_header = client.post(
        "/ingest",
        json={"reset": True},
        headers={"X-Admin-Token": "secret-admin"},
    )
    assert ok_header.status_code == 200


def test_ask_unaffected_by_admin_token(tmp_path: Path, monkeypatch):
    client = _api_client(tmp_path, monkeypatch, admin_token="secret-admin")
    # Auto-ingest path on empty store should still work for /ask demos.
    ask = client.post("/ask", json={"question": "How do I reset my corporate password?"})
    assert ask.status_code == 200
    assert ask.json()["answer"]
