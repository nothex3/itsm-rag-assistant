"""FastAPI entrypoint for the ITSM RAG assistant."""

from __future__ import annotations

from fastapi import FastAPI, HTTPException

from app.config import get_settings
from app.schemas import AskRequest, AskResponse, HealthResponse, IngestRequest, IngestResponse
from app.service import RagService

app = FastAPI(
    title="ITSM RAG Assistant",
    description="Answer ITSM support questions from a markdown knowledge base with source citations.",
    version="0.1.0",
)

_service: RagService | None = None


def get_service() -> RagService:
    global _service
    if _service is None:
        _service = RagService(get_settings())
    return _service


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    settings = get_settings()
    service = get_service()
    return HealthResponse(
        status="ok",
        store_backend=settings.store_backend,
        llm_provider=settings.llm_provider,
        embed_provider=settings.embed_provider,
        chunk_count=service.store.count(),
    )


@app.post("/ingest", response_model=IngestResponse)
def ingest(body: IngestRequest) -> IngestResponse:
    service = get_service()
    try:
        return service.ingest(body.docs_dir, reset=body.reset)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/ask", response_model=AskResponse)
def ask(body: AskRequest) -> AskResponse:
    service = get_service()
    if service.store.count() == 0:
        # Best-effort auto-ingest of default KB for empty local demos.
        try:
            service.ingest(reset=True)
        except FileNotFoundError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    return service.ask(body.question, top_k=body.top_k)
