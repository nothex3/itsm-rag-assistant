"""API request/response models."""

from __future__ import annotations

from pydantic import BaseModel, Field


class IngestRequest(BaseModel):
    docs_dir: str | None = Field(
        default=None,
        description="Directory of markdown KB files. Defaults to configured docs_dir.",
    )
    reset: bool = Field(default=True, description="Clear existing vectors before ingest.")


class IngestResponse(BaseModel):
    documents: int
    chunks: int
    store_backend: str


class Citation(BaseModel):
    doc_id: str
    snippet: str
    score: float


class AskRequest(BaseModel):
    question: str = Field(min_length=1)
    top_k: int | None = None


class AskResponse(BaseModel):
    answer: str
    citations: list[Citation]
    model: str


class HealthResponse(BaseModel):
    status: str
    store_backend: str
    llm_provider: str
    embed_provider: str
    chunk_count: int
