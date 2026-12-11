"""Ingest and ask orchestration."""

from __future__ import annotations

import re
from pathlib import Path

from app.chunking import chunk_documents
from app.config import Settings
from app.embeddings import Embedder, build_embedder
from app.llm import ChatClient, build_chat_client
from app.schemas import AskResponse, Citation, IngestResponse
from app.store import SearchHit, StoredChunk, VectorStore, build_store

SYSTEM_PROMPT = (
    "You are a Tier-1 ITSM support assistant helping end users and agents. "
    "Answer ONLY from the provided Context (knowledge-base excerpts). "
    "Do not invent policies, SLAs, tools, URLs, phone numbers, or steps that are "
    "not present in the Context. Do not use outside knowledge. "
    "If the Context is missing, incomplete, or ambiguous for the question, say so "
    "clearly and suggest opening an IT support ticket (include what details to "
    "attach: user id, error text, asset/hostname, urgency). "
    "Prefer short, actionable steps; use a calm, professional support tone."
)

_TOKEN = re.compile(r"[a-z0-9а-яё]+", re.IGNORECASE)


def _tokens(text: str) -> set[str]:
    return {t for t in _TOKEN.findall(text.lower()) if len(t) > 2}


def _rerank(question: str, hits: list[SearchHit], top_k: int) -> list[SearchHit]:
    """Blend vector score with lexical overlap for sparse ITSM terms (SLA, CSAT, MFA)."""
    q = _tokens(question)
    q_terms = [t for t in re.findall(r"[a-z0-9а-яё]+", question.lower()) if len(t) > 2]
    if not hits:
        return []
    rescored: list[SearchHit] = []
    for hit in hits:
        text_lower = hit.chunk.text.lower()
        overlap = len(q & _tokens(hit.chunk.text)) / max(len(q), 1)
        rare = [t for t in q if len(t) >= 5]
        rare_hits = sum(1 for t in rare if t in text_lower) / max(len(rare), 1)
        # Bigram continuity bonus (e.g. "change types", "stolen device").
        bigram_hits = 0
        bigram_total = max(len(q_terms) - 1, 1)
        for i in range(len(q_terms) - 1):
            if f"{q_terms[i]} {q_terms[i + 1]}" in text_lower:
                bigram_hits += 1
        score = 0.55 * hit.score + 0.25 * overlap + 0.10 * rare_hits + 0.10 * (
            bigram_hits / bigram_total
        )
        rescored.append(SearchHit(chunk=hit.chunk, score=score))
    rescored.sort(key=lambda h: h.score, reverse=True)
    return rescored[:top_k]


class RagService:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or Settings()
        self.embedder: Embedder = build_embedder(
            self.settings.embed_provider,
            dim=self.settings.embed_dim,
            base_url=self.settings.embed_base_url,
            api_key=self.settings.embed_api_key,
            model=self.settings.embed_model,
        )
        self.llm: ChatClient = build_chat_client(
            self.settings.llm_provider,
            base_url=self.settings.llm_base_url,
            api_key=self.settings.llm_api_key,
            model=self.settings.llm_model,
        )
        self.store: VectorStore = build_store(
            self.settings.store_backend,
            local_path=self.settings.local_store_path,
            database_url=self.settings.database_url,
            dim=self.settings.embed_dim,
        )

    def ingest(self, docs_dir: str | Path | None = None, *, reset: bool = True) -> IngestResponse:
        root = Path(docs_dir or self.settings.docs_dir)
        if not root.exists():
            raise FileNotFoundError(f"docs_dir not found: {root}")
        chunks = chunk_documents(
            root,
            chunk_size=self.settings.chunk_size,
            chunk_overlap=self.settings.chunk_overlap,
        )
        if reset:
            self.store.reset()
        if not chunks:
            return IngestResponse(documents=0, chunks=0, store_backend=self.settings.store_backend)

        stored = [
            StoredChunk(
                chunk_id=c.chunk_id,
                doc_id=c.doc_id,
                text=c.text,
                source_path=c.source_path,
                index=c.index,
            )
            for c in chunks
        ]
        vectors = self.embedder.embed([c.text for c in stored])
        self.store.upsert(stored, vectors)
        doc_ids = {c.doc_id for c in stored}
        return IngestResponse(
            documents=len(doc_ids),
            chunks=len(stored),
            store_backend=self.settings.store_backend,
        )

    def ask(self, question: str, *, top_k: int | None = None) -> AskResponse:
        k = top_k or self.settings.top_k
        query_vec = self.embedder.embed([question])[0]
        candidates = self.store.search(query_vec, top_k=max(k * 3, k))
        hits = _rerank(question, candidates, top_k=k)
        citations = [
            Citation(doc_id=hit.chunk.doc_id, snippet=hit.chunk.text[:400], score=hit.score)
            for hit in hits
        ]
        if not hits:
            return AskResponse(
                answer=(
                    "I do not have enough information in the knowledge base to answer. "
                    "Please open an IT support ticket and include your user id, the error "
                    "message or screenshot, asset/hostname if relevant, and how urgent this is."
                ),
                citations=[],
                model=self.llm.model,
            )

        context_blocks = []
        for i, hit in enumerate(hits, start=1):
            context_blocks.append(f"[{i}] doc_id={hit.chunk.doc_id}\n{hit.chunk.text}")
        context = "\n\n".join(context_blocks)
        user = (
            f"Context:\n{context}\n\n"
            f"Question:\n{question}\n\n"
            "Instructions:\n"
            "1) Use only the Context above — do not invent outside the knowledge base.\n"
            "2) Give concise support-style steps grounded in that Context.\n"
            "3) If Context is insufficient, say so and suggest opening a support ticket "
            "with useful diagnostic details."
        )
        answer = self.llm.complete(system=SYSTEM_PROMPT, user=user)
        return AskResponse(answer=answer, citations=citations, model=self.llm.model)
