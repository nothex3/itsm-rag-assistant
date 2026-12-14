# itsm-rag-assistant

[![CI](https://github.com/nothex3/itsm-rag-assistant/actions/workflows/pytest.yml/badge.svg)](https://github.com/nothex3/itsm-rag-assistant/actions/workflows/pytest.yml)

RAG assistant for ITSM support: answers from a markdown knowledge base with **source citations** (doc id + snippet) and a labeled eval set for quality measurement.

Portfolio project built for public demos. Sample KB only — no proprietary ITG content.

## Features

- **FastAPI** service: `POST /ingest`, `POST /ask`, `GET /health`
- **Citations** on every answer: `doc_id`, snippet, retrieval score
- **Vector retrieval**: local numpy store (default) or **pgvector** via Docker Compose
- **OpenAI-compatible** chat + embeddings HTTP client, plus offline **stub** providers for tests
- **Eval**: 25 labeled questions, keyword/retrieval scoring script
- **pytest** + **Docker Compose** + **GitHub Actions**

Optional: point `ITSM_RAG_LLM_*` / `ITSM_RAG_EMBED_*` at an OpenAI-compatible gateway (for example [model-access-gateway](https://github.com/nothex3/model-access-gateway)) or directly at Groq. The gateway is **not** required to run tests or the stub eval.

## Quick start (local stub)

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env

# ingest + ask via API (stub LLM + hashing embeddings)
uvicorn app.main:app --reload --port 8080
```

```bash
curl -s -X POST localhost:8080/ingest -H 'content-type: application/json' -d '{"reset": true}'
curl -s -X POST localhost:8080/ask -H 'content-type: application/json' \
  -d '{"question":"How do I reset my corporate password?"}' | python3 -m json.tool
```

## Pointing at model-access-gateway or Groq

See [`.env.example`](.env.example) for the full variable list. Never commit real API keys — keep them in environment variables or a local secret store.

### Via [model-access-gateway](https://github.com/nothex3/model-access-gateway)

Start the gateway locally, then:

```bash
export ITSM_RAG_LLM_PROVIDER=http
export ITSM_RAG_LLM_BASE_URL=http://127.0.0.1:8000/v1
export ITSM_RAG_LLM_API_KEY=test-key   # or gateway auth token
export ITSM_RAG_LLM_MODEL=groq-llama   # logical model id from the gateway
# Embeddings may stay stub/hashing if the gateway has no embed route:
export ITSM_RAG_EMBED_PROVIDER=stub
```

### Directly at Groq (OpenAI-compatible)

```bash
export ITSM_RAG_LLM_PROVIDER=http
export ITSM_RAG_LLM_BASE_URL=https://api.groq.com/openai/v1
export ITSM_RAG_LLM_API_KEY="$GROQ_API_KEY"
export ITSM_RAG_LLM_MODEL=openai/gpt-oss-20b
export ITSM_RAG_EMBED_PROVIDER=stub
```

Then restart `uvicorn` (or the Compose service) so settings reload.

## Docker Compose

Local vector store (stub LLM/embeddings):

```bash
docker compose --profile local up --build
```

Postgres + pgvector:

```bash
docker compose --profile pgvector up --build
```

### Compose profile: LLM via gateway

Wire chat to a host-side OpenAI-compatible gateway (for example [model-access-gateway](https://github.com/nothex3/model-access-gateway) on port `8000`). Embeddings default to stub/hashing; override with `ITSM_RAG_EMBED_PROVIDER=http` if the gateway serves embeddings.

```bash
# Gateway must already be listening on the host (:8000).
export ITSM_RAG_LLM_API_KEY=test-key
export ITSM_RAG_LLM_MODEL=groq-llama
docker compose --profile gateway up --build
```

Then call `/ingest` and `/ask` on port `8080`.

## Knowledge base

Sample articles live under [`docs/kb/`](docs/kb/) (password reset, VPN, incidents, service requests, email, laptops, access, change, MFA, printers, SLA, knowledge tips).

## Evaluation

```bash
python3 eval/run_eval.py
```

Labeled set: [`eval/questions.jsonl`](eval/questions.jsonl) (25 questions).

### Measured results — stub (offline)

Command: `python3 eval/run_eval.py` with **stub** LLM + **stub** hashing embeddings + local store.

| Metric | Value |
|--------|-------|
| Questions | 25 |
| Ingest | 12 docs / 47 chunks |
| Retrieval hit rate | **1.00** |
| Answer keyword hit rate (≥50% keywords) | **1.00** |
| Mean keyword coverage | **1.00** |
| Latency mean / p50 / p95 | **0.34 / 0.31 / 0.35 ms** |

These numbers are **stub / offline only** (extractive stub LLM + hashing embeddings). They are not hosted-model production metrics. Re-run `eval/run_eval.py` after corpus or retrieval changes.

### Measured results — live (Groq HTTP LLM)

Measured with HTTP chat via Groq `openai/gpt-oss-20b`, **stub hashing embeddings**, local store, and `--ask-delay-seconds 2.5`:

```bash
python3 eval/run_eval.py --llm-provider http \
  --llm-base-url https://api.groq.com/openai/v1 \
  --llm-api-key "$GROQ_API_KEY" \
  --llm-model openai/gpt-oss-20b \
  --ask-delay-seconds 2.5
```

| Metric | Value |
|--------|-------|
| Questions | 25 |
| Ingest | 12 docs / 47 chunks |
| Retrieval hit rate | **1.00** |
| Answer keyword hit rate (≥50% keywords) | **0.84** |
| Mean keyword coverage | **0.7800** |
| Latency mean / p50 / p95 | **413.48 / 387.88 / 584.19 ms** |
| LLM model | `openai/gpt-oss-20b` (all 25 asks) |

Only publish live metrics after a successful measured run. Never commit API keys.

### Tests

```bash
python3 -m pytest -q
```

Measured: **15 passed** in **0.23s** (Python 3.12.3).

## API sketch

```
POST /ingest  {"docs_dir"?: str, "reset"?: true}
POST /ask     {"question": str, "top_k"?: int}
→ {"answer": str, "citations": [{"doc_id", "snippet", "score"}], "model": str}
GET  /health
```

Optional: set `ITSM_RAG_ADMIN_TOKEN` so `POST /ingest` requires `Authorization: Bearer …` or `X-Admin-Token`.

## Layout

```
app/           FastAPI app, chunking, embeddings, store, LLM client
docs/kb/       Sample ITSM markdown KB
eval/          Labeled questions + scoring script
tests/         pytest suite (stub providers)
.env.example   Documented env vars (no secrets)
Dockerfile
docker-compose.yml
.github/workflows/pytest.yml
```

## Configuration

Environment variables use prefix `ITSM_RAG_`. See `.env.example` and `app/config.py` for defaults (`store_backend`, `llm_provider`, `embed_provider`, chunk sizes, etc.).
