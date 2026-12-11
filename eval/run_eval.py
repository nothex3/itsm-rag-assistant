#!/usr/bin/env python3
"""Run labeled evaluation against the local RAG service (stub-friendly)."""

from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.config import Settings
from app.service import RagService


def load_questions(path: Path) -> list[dict]:
    rows: list[dict] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            rows.append(json.loads(line))
    return rows


def keyword_coverage(answer: str, keywords: list[str]) -> float:
    if not keywords:
        return 0.0
    lower = answer.lower()
    hits = sum(1 for kw in keywords if kw.lower() in lower)
    return hits / len(keywords)


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate ITSM RAG assistant")
    parser.add_argument(
        "--questions",
        type=Path,
        default=ROOT / "eval" / "questions.jsonl",
    )
    parser.add_argument(
        "--docs-dir",
        type=Path,
        default=ROOT / "docs" / "kb",
    )
    parser.add_argument(
        "--store-path",
        type=Path,
        default=ROOT / ".data" / "eval_store.npz",
    )
    parser.add_argument("--top-k", type=int, default=4)
    parser.add_argument(
        "--json-out",
        type=Path,
        default=ROOT / "eval" / "last_run.json",
    )
    parser.add_argument(
        "--llm-provider",
        default="stub",
        choices=["stub", "http"],
        help="LLM provider (default stub; use http for live Groq/gateway)",
    )
    parser.add_argument("--llm-base-url", default=os.environ.get("ITSM_RAG_LLM_BASE_URL", "http://127.0.0.1:8000/v1"))
    parser.add_argument(
        "--llm-api-key",
        default=os.environ.get("ITSM_RAG_LLM_API_KEY") or os.environ.get("GROQ_API_KEY") or "test-key",
    )
    parser.add_argument("--llm-model", default=os.environ.get("ITSM_RAG_LLM_MODEL", "stub-chat"))
    parser.add_argument(
        "--embed-provider",
        default="stub",
        choices=["stub", "http"],
        help="Embedding provider (default stub/hashing)",
    )
    parser.add_argument(
        "--ask-delay-seconds",
        type=float,
        default=0.0,
        help="Sleep between asks (useful under free-tier rate limits)",
    )
    args = parser.parse_args()

    settings = Settings(
        llm_provider=args.llm_provider,
        llm_base_url=args.llm_base_url,
        llm_api_key=args.llm_api_key,
        llm_model=args.llm_model if args.llm_provider != "stub" else "stub-chat",
        embed_provider=args.embed_provider,
        store_backend="local",
        local_store_path=str(args.store_path),
        docs_dir=str(args.docs_dir),
        top_k=args.top_k,
    )
    # Do not print api keys.
    print(
        "=== ITSM RAG eval ===\n"
        f"llm_provider={settings.llm_provider} model={settings.llm_model}\n"
        f"embed_provider={settings.embed_provider} store=local"
    )

    service = RagService(settings)
    ingest = service.ingest(args.docs_dir, reset=True)

    questions = load_questions(args.questions)
    retrieval_hits = 0
    keyword_hits = 0
    coverages: list[float] = []
    latencies_ms: list[float] = []
    details: list[dict] = []

    for idx, row in enumerate(questions):
        if idx and args.ask_delay_seconds > 0:
            time.sleep(args.ask_delay_seconds)
        started = time.perf_counter()
        result = service.ask(row["question"], top_k=args.top_k)
        latency_ms = (time.perf_counter() - started) * 1000
        latencies_ms.append(latency_ms)

        cited_docs = {c.doc_id for c in result.citations}
        expected_docs = set(row["expected_doc_ids"])
        retrieval_ok = bool(cited_docs & expected_docs)
        if retrieval_ok:
            retrieval_hits += 1

        coverage = keyword_coverage(result.answer, row["expected_keywords"])
        coverages.append(coverage)
        answer_ok = coverage >= 0.5
        if answer_ok:
            keyword_hits += 1

        details.append(
            {
                "id": row["id"],
                "retrieval_hit": retrieval_ok,
                "keyword_coverage": round(coverage, 3),
                "answer_keyword_hit": answer_ok,
                "latency_ms": round(latency_ms, 2),
                "cited_docs": sorted(cited_docs),
                "model": result.model,
            }
        )

    n = len(questions)
    summary = {
        "questions": n,
        "documents_ingested": ingest.documents,
        "chunks_ingested": ingest.chunks,
        "llm_provider": settings.llm_provider,
        "llm_model": settings.llm_model,
        "embed_provider": settings.embed_provider,
        "retrieval_hit_rate": round(retrieval_hits / n, 4) if n else 0.0,
        "answer_keyword_hit_rate": round(keyword_hits / n, 4) if n else 0.0,
        "mean_keyword_coverage": round(statistics.mean(coverages), 4) if coverages else 0.0,
        "latency_ms": {
            "mean": round(statistics.mean(latencies_ms), 2) if latencies_ms else 0.0,
            "p50": round(statistics.median(latencies_ms), 2) if latencies_ms else 0.0,
            "p95": round(sorted(latencies_ms)[max(int(0.95 * (n - 1)), 0)], 2)
            if latencies_ms
            else 0.0,
        },
        "details": details,
    }

    args.json_out.parent.mkdir(parents=True, exist_ok=True)
    args.json_out.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"questions: {summary['questions']}")
    print(f"ingest: {summary['documents_ingested']} docs / {summary['chunks_ingested']} chunks")
    print(f"retrieval_hit_rate: {summary['retrieval_hit_rate']:.2f}")
    print(f"answer_keyword_hit_rate: {summary['answer_keyword_hit_rate']:.2f}")
    print(f"mean_keyword_coverage: {summary['mean_keyword_coverage']:.4f}")
    lat = summary["latency_ms"]
    print(f"latency_ms mean/p50/p95: {lat['mean']:.2f} / {lat['p50']:.2f} / {lat['p95']:.2f}")
    print(f"wrote: {args.json_out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
