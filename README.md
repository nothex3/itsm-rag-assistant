# itsm-rag-assistant

RAG assistant for ITSM support: answers from a markdown knowledge base with **source citations** (doc id + snippet) and a labeled eval set for quality measurement.

Built from scratch for a public portfolio. Sample KB only — no proprietary ITG content.

## Features

- **FastAPI** service: `POST /ingest`, `POST /ask`, `GET /health`
- **Citations** on every answer: `doc_id`, snippet, retrieval score
- **Vector retrieval**: local numpy store (default) or **pgvector** via Docker Compose
- **OpenAI-compatible** chat + embeddings HTTP client, plus offline **stub** providers for tests
- **Eval**: 25 labeled questions, keyword/retrieval scoring script
- **pytest** + **Docker Compose**

Optional: point `ITSM_RAG_LLM_*` / `ITSM_RAG_EMBED_*` at an OpenAI-compatible gateway (for example [model-access-gateway](https://github.com/nothex3/model-access-gateway)). The gateway is **not** required to run tests or the stub eval.

## Quick start (local stub)

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# ingest + ask via API
uvicorn app.main:app --reload --port 8080
```

```bash
curl -s -X POST localhost:8080/ingest -H 'content-type: application/json' -d '{"reset": true}'
curl -s -X POST localhost:8080/ask -H 'content-type: application/json' \
  -d '{"question":"How do I reset my corporate password?"}' | python3 -m json.tool
```

## Docker Compose

Local vector store (stub LLM/embeddings):

```bash
docker compose --profile local up --build
```

Postgres + pgvector:

```bash
docker compose --profile pgvector up --build
```

Then call `/ingest` and `/ask` on port `8080`.

### Pointing at a real OpenAI-compatible API

```bash
export ITSM_RAG_LLM_PROVIDER=http
export ITSM_RAG_LLM_BASE_URL=http://127.0.0.1:8000/v1
export ITSM_RAG_LLM_API_KEY=sk-...
export ITSM_RAG_LLM_MODEL=your-model
export ITSM_RAG_EMBED_PROVIDER=http
export ITSM_RAG_EMBED_BASE_URL=http://127.0.0.1:8000/v1
export ITSM_RAG_EMBED_MODEL=your-embed-model
```

## Knowledge base

Sample articles live under [`docs/kb/`](docs/kb/) (password reset, VPN, incidents, service requests, email, laptops, access, change, MFA, printers, SLA, knowledge tips).

## Evaluation

```bash
python3 eval/run_eval.py
```

Labeled set: [`eval/questions.jsonl`](eval/questions.jsonl) (25 questions).

### Measured results (this environment)

Command: `python3 eval/run_eval.py` with stub LLM + stub hashing embeddings + local store.

| Metric | Value |
|--------|-------|
| Questions | 25 |
| Ingest | 12 docs / 47 chunks |
| Retrieval hit rate | **1.00** |
| Answer keyword hit rate (≥50% keywords) | **1.00** |
| Mean keyword coverage | **1.00** |
| Latency mean / p50 / p95 | **0.31 / 0.29 / 0.33 ms** |

Numbers are from the stub extractive LLM + hashing embeddings on this labeled set (not a hosted production model). Re-run `eval/run_eval.py` after corpus or retrieval changes.

### Tests

```bash
python3 -m pytest -q
```

Measured: **10 passed** in **0.17s** (Python 3.12.3).

## API sketch

```
POST /ingest  {"docs_dir"?: str, "reset"?: true}
POST /ask     {"question": str, "top_k"?: int}
→ {"answer": str, "citations": [{"doc_id", "snippet", "score"}], "model": str}
GET  /health
```

## Layout

```
app/           FastAPI app, chunking, embeddings, store, LLM client
docs/kb/       Sample ITSM markdown KB
eval/          Labeled questions + scoring script
tests/         pytest suite (stub providers)
Dockerfile
docker-compose.yml
```

## Configuration

Environment variables use prefix `ITSM_RAG_`. See `app/config.py` for defaults (`store_backend`, `llm_provider`, `embed_provider`, chunk sizes, etc.).
