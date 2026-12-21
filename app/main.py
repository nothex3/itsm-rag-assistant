"""FastAPI entrypoint for the ITSM RAG assistant."""

from __future__ import annotations

from fastapi import FastAPI, Header, HTTPException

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


def _extract_admin_token(
    authorization: str | None,
    x_admin_token: str | None,
) -> str | None:
    if x_admin_token and x_admin_token.strip():
        return x_admin_token.strip()
    if authorization:
        parts = authorization.split(None, 1)
        if len(parts) == 2 and parts[0].lower() == "bearer" and parts[1].strip():
            return parts[1].strip()
    return None


def require_ingest_auth(
    *,
    authorization: str | None = None,
    x_admin_token: str | None = None,
) -> None:
    """When ITSM_RAG_ADMIN_TOKEN is set, require Bearer or X-Admin-Token."""
    expected = (get_settings().admin_token or "").strip()
    if not expected:
        return
    provided = _extract_admin_token(authorization, x_admin_token)
    if provided != expected:
        raise HTTPException(status_code=401, detail="Invalid or missing admin token")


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
def ingest(
    body: IngestRequest,
    authorization: str | None = Header(default=None),
    x_admin_token: str | None = Header(default=None, alias="X-Admin-Token"),
) -> IngestResponse:
    require_ingest_auth(authorization=authorization, x_admin_token=x_admin_token)
    service = get_service()
    try:
        return service.ingest(body.docs_dir, reset=body.reset)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/ask", response_model=AskResponse)
def ask(body: AskRequest) -> AskResponse:
    service = get_service()
    if service.store.count() == 0:
        # Best-effort auto-ingest of the default KB when the store is empty.
        try:
            service.ingest(reset=True)
        except FileNotFoundError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    return service.ask(body.question, top_k=body.top_k)
