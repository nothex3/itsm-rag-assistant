# itsm-rag-assistant

[![CI](https://github.com/nothex3/itsm-rag-assistant/actions/workflows/pytest.yml/badge.svg)](https://github.com/nothex3/itsm-rag-assistant/actions/workflows/pytest.yml)

FastAPI service that answers ITSM support questions from a markdown knowledge base. Each response includes **source citations** (`doc_id`, snippet, retrieval score). A labeled question set and scoring script measure retrieval and answer quality.

## Purpose

Tier-1 support questions (password reset, VPN, MFA, incidents, catalog requests) are answered from the knowledge base only. The service retrieves matching chunks, asks an OpenAI-compatible chat model (or an offline extractive stub) to stay inside that context, and returns citations so an agent or user can open the source article.

If the index is empty, `POST /ask` ingests the configured knowledge-base directory before answering. When the retrieved context is missing, the model is instructed to say so and suggest opening a support ticket.

## Architecture

```
Client
  │  POST /ingest, POST /ask, GET /health
  ▼
FastAPI (app/main.py)
  ▼
RagService (app/service.py)
  ├── chunk markdown (heading-aware overlapping windows; README.md skipped)
  ├── embed (hashing stub or OpenAI-compatible POST /embeddings)
  ├── store (local numpy .npz + JSON, or Postgres/pgvector)
  ├── retrieve top candidates, then lexical rerank (vector score + token overlap)
  └── chat (extractive stub or OpenAI-compatible chat completions)
        └── grounded prompt → answer + citations
```

| Component | Role |
|-----------|------|
| `app/chunking.py` | Load `*.md` from the KB directory, split by heading and overlapping windows |
| `app/embeddings.py` | Local hashing vectors, or HTTP embeddings |
| `app/store.py` | Cosine search on a local archive or pgvector |
| `app/llm.py` | Extractive stub, or HTTP chat completions |
| `app/service.py` | Ingest, retrieve, rerank, prompt, citations |
| `docs/kb/` | Markdown knowledge base (12 articles) |
| `eval/` | 25 labeled questions and the scoring script |

Default chunking: size `800`, overlap `120`. Default retrieval: `top_k=4`. Environment prefix: `ITSM_RAG_`.

## Features

- **FastAPI**: `POST /ingest`, `POST /ask`, `GET /health`
- **Citations** on every answer: `doc_id`, snippet, retrieval score
- **Vector retrieval**: local numpy store (default) or **pgvector** via Docker Compose
- **OpenAI-compatible** chat and embeddings HTTP client, plus offline **stub** providers for tests and CI
- **Eval**: 25 labeled questions; retrieval hit, keyword coverage, and latency
- **Optional ingest auth**: `ITSM_RAG_ADMIN_TOKEN` on `POST /ingest`
- **pytest**, **Docker Compose**, **GitHub Actions**

`ITSM_RAG_LLM_*` and `ITSM_RAG_EMBED_*` can point at an OpenAI-compatible gateway (for example [model-access-gateway](https://github.com/nothex3/model-access-gateway)) or directly at Groq. The gateway is not required to run tests or the stub eval.

## Setup

Python 3.12 is the version used in CI.

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Default `.env` uses stub LLM and hashing embeddings, so the service starts without an API key:

```bash
uvicorn app.main:app --reload --port 8080
```

```bash
curl -s -X POST localhost:8080/ingest -H 'content-type: application/json' -d '{"reset": true}'
curl -s -X POST localhost:8080/ask -H 'content-type: application/json' \
  -d '{"question":"How do I reset my corporate password?"}' | python3 -m json.tool
```

See [`.env.example`](.env.example) for the full variable list. Keep API keys in environment variables or a local secret store.

### Chat via model-access-gateway

Start the gateway, then:

```bash
export ITSM_RAG_LLM_PROVIDER=http
export ITSM_RAG_LLM_BASE_URL=http://127.0.0.1:8000/v1
export ITSM_RAG_LLM_API_KEY=test-key   # or gateway auth token
export ITSM_RAG_LLM_MODEL=groq-llama   # logical model id from the gateway
# Embeddings may stay stub/hashing if the gateway has no embed route:
export ITSM_RAG_EMBED_PROVIDER=stub
```

### Chat via Groq (OpenAI-compatible)

```bash
export ITSM_RAG_LLM_PROVIDER=http
export ITSM_RAG_LLM_BASE_URL=https://api.groq.com/openai/v1
export ITSM_RAG_LLM_API_KEY="$GROQ_API_KEY"
export ITSM_RAG_LLM_MODEL=openai/gpt-oss-20b
export ITSM_RAG_EMBED_PROVIDER=stub
```

Restart `uvicorn` (or the Compose service) after changing environment variables.

## Deploy

The image is defined in [`Dockerfile`](Dockerfile) (`python:3.12-slim`, Uvicorn on port `8080`). Compose profiles select the store and LLM wiring.

Local vector store (stub LLM and embeddings):

```bash
docker compose --profile local up --build
```

Postgres + pgvector:

```bash
docker compose --profile pgvector up --build
```

Chat via a host-side OpenAI-compatible gateway (for example [model-access-gateway](https://github.com/nothex3/model-access-gateway) on port `8000`). Embeddings default to stub/hashing; set `ITSM_RAG_EMBED_PROVIDER=http` if the gateway serves embeddings.

```bash
# Gateway must already be listening on the host (:8000).
export ITSM_RAG_LLM_API_KEY=test-key
export ITSM_RAG_LLM_MODEL=groq-llama
docker compose --profile gateway up --build
```

Then call `/ingest` and `/ask` on port `8080`. Set `ITSM_RAG_ADMIN_TOKEN` in the environment or a `.env` file next to the Compose file so ingest requires a token.

## API

| Method | Path | Body / notes |
|--------|------|----------------|
| `GET` | `/health` | `{status, store_backend, llm_provider, embed_provider, chunk_count}` |
| `POST` | `/ingest` | `{"docs_dir"?: str, "reset"?: true}` → `{documents, chunks, store_backend}` |
| `POST` | `/ask` | `{"question": str, "top_k"?: int}` → `{answer, citations: [{doc_id, snippet, score}], model}` |

`GET /health` always reports process liveness plus the active providers and indexed chunk count.

When `ITSM_RAG_ADMIN_TOKEN` is set, `POST /ingest` requires `Authorization: Bearer …` or `X-Admin-Token`. An empty token leaves ingest open (typical for local runs). `POST /ask` is not gated by this token.

Interactive OpenAPI docs are served at `/docs` by FastAPI.

## Knowledge base

Articles live under [`docs/kb/`](docs/kb/): password reset, VPN, incidents, service requests, email, laptops, access, change, MFA, printers, SLA, and knowledge-article guidance. Ingest skips `README.md`. Point `ITSM_RAG_DOCS_DIR` (or `docs_dir` on `/ingest`) at another markdown directory to load a different corpus.

## Evaluation

```bash
python3 eval/run_eval.py
```

Labeled set: [`eval/questions.jsonl`](eval/questions.jsonl) (25 questions). A retrieval hit is scored when any cited `doc_id` matches the expected set. An answer hit requires at least 50% of the expected keywords.

### Measured results — stub (offline)

Command: `python3 eval/run_eval.py` with stub LLM, stub hashing embeddings, and the local store.

| Metric | Value |
|--------|-------|
| Questions | 25 |
| Ingest | 12 docs / 47 chunks |
| Retrieval hit rate | **1.00** |
| Answer keyword hit rate (≥50% keywords) | **1.00** |
| Mean keyword coverage | **1.00** |
| Latency mean / p50 / p95 | **0.34 / 0.31 / 0.35 ms** |

These figures were recorded with the extractive stub LLM and hashing embeddings. Re-run `eval/run_eval.py` after corpus or retrieval changes.

### Measured results — live (Groq HTTP LLM)

Recorded with HTTP chat via Groq `openai/gpt-oss-20b`, stub hashing embeddings, local store, and `--ask-delay-seconds 2.5`:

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

Record live metrics only after a successful measured run. Never commit API keys.

## Tests

```bash
python3 -m pytest -q
```

Last recorded run: **15 passed** in **0.23s** (Python 3.12.3). Tests use stub providers and do not call an external model.

GitHub Actions runs pytest and the stub eval on push and pull requests to `main` (Python 3.12).

## Layout

```
app/           FastAPI app, chunking, embeddings, store, LLM client
docs/kb/       Markdown ITSM knowledge base
eval/          Labeled questions + scoring script
tests/         pytest suite (stub providers)
.env.example   Documented env vars (no secrets)
Dockerfile
docker-compose.yml
.github/workflows/pytest.yml
```

## Configuration

Environment variables use prefix `ITSM_RAG_`. Defaults for `store_backend`, `llm_provider`, `embed_provider`, chunk sizes, and related settings are in `.env.example` and `app/config.py`.
