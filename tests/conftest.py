from __future__ import annotations

from pathlib import Path

import pytest

from app.config import Settings
from app.service import RagService

ROOT = Path(__file__).resolve().parents[1]
KB_DIR = ROOT / "docs" / "kb"


@pytest.fixture()
def settings(tmp_path: Path) -> Settings:
    return Settings(
        llm_provider="stub",
        embed_provider="stub",
        store_backend="local",
        local_store_path=str(tmp_path / "store.npz"),
        docs_dir=str(KB_DIR),
        top_k=4,
        embed_dim=256,
    )


@pytest.fixture()
def service(settings: Settings) -> RagService:
    svc = RagService(settings)
    svc.ingest(KB_DIR, reset=True)
    return svc
