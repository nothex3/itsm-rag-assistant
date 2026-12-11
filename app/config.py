"""Runtime settings (env-overridable)."""

from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="ITSM_RAG_", env_file=".env", extra="ignore")

    # LLM (OpenAI-compatible HTTP API). Point at a real gateway or leave stub.
    llm_base_url: str = "http://127.0.0.1:8000/v1"
    llm_api_key: str = "test-key"
    llm_model: str = "stub-chat"
    llm_provider: str = "stub"  # stub | http

    # Embeddings (same OpenAI-compatible surface, or local hashing stub).
    embed_base_url: str = "http://127.0.0.1:8000/v1"
    embed_api_key: str = "test-key"
    embed_model: str = "stub-embed"
    embed_provider: str = "stub"  # stub | http
    embed_dim: int = 256

    # Vector store: local (numpy/json) or pgvector.
    store_backend: str = "local"  # local | pgvector
    local_store_path: str = ".data/vector_store.npz"
    database_url: str = "postgresql://rag:rag@localhost:5432/itsm_rag"

    # Retrieval
    chunk_size: int = 800
    chunk_overlap: int = 120
    top_k: int = 4

    # Docs root for default ingest
    docs_dir: str = "docs/kb"

    # Optional admin token for POST /ingest. Empty = open (local demos).
    admin_token: str = ""


@lru_cache
def get_settings() -> Settings:
    return Settings()
