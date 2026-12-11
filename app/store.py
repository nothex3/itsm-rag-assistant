"""Vector stores: local numpy archive or Postgres pgvector."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import numpy as np


@dataclass(frozen=True)
class StoredChunk:
    chunk_id: str
    doc_id: str
    text: str
    source_path: str
    index: int


@dataclass(frozen=True)
class SearchHit:
    chunk: StoredChunk
    score: float


class VectorStore(Protocol):
    def reset(self) -> None: ...

    def upsert(self, chunks: list[StoredChunk], vectors: np.ndarray) -> None: ...

    def search(self, query_vector: np.ndarray, top_k: int) -> list[SearchHit]: ...

    def count(self) -> int: ...


class LocalVectorStore:
    """Simple cosine-similarity store persisted as .npz + sidecar JSON metadata."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.meta_path = self.path.with_suffix(".json")
        self._vectors: np.ndarray = np.zeros((0, 0), dtype=np.float32)
        self._chunks: list[StoredChunk] = []
        self._load()

    def reset(self) -> None:
        self._vectors = np.zeros((0, 0), dtype=np.float32)
        self._chunks = []
        if self.path.exists():
            self.path.unlink()
        if self.meta_path.exists():
            self.meta_path.unlink()

    def upsert(self, chunks: list[StoredChunk], vectors: np.ndarray) -> None:
        if len(chunks) != len(vectors):
            raise ValueError("chunks and vectors length mismatch")
        if self._vectors.size == 0:
            self._vectors = vectors.astype(np.float32)
            self._chunks = list(chunks)
        else:
            self._vectors = np.vstack([self._vectors, vectors.astype(np.float32)])
            self._chunks.extend(chunks)
        self._persist()

    def search(self, query_vector: np.ndarray, top_k: int) -> list[SearchHit]:
        if self._vectors.size == 0 or not self._chunks:
            return []
        q = query_vector.astype(np.float32).reshape(-1)
        norms = np.linalg.norm(self._vectors, axis=1) * (np.linalg.norm(q) + 1e-12)
        scores = (self._vectors @ q) / (norms + 1e-12)
        k = min(top_k, len(scores))
        idx = np.argpartition(-scores, k - 1)[:k]
        idx = idx[np.argsort(-scores[idx])]
        return [SearchHit(chunk=self._chunks[i], score=float(scores[i])) for i in idx]

    def count(self) -> int:
        return len(self._chunks)

    def _persist(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(self.path, vectors=self._vectors)
        payload = [
            {
                "chunk_id": c.chunk_id,
                "doc_id": c.doc_id,
                "text": c.text,
                "source_path": c.source_path,
                "index": c.index,
            }
            for c in self._chunks
        ]
        self.meta_path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

    def _load(self) -> None:
        if not self.path.exists() or not self.meta_path.exists():
            return
        data = np.load(self.path)
        self._vectors = data["vectors"].astype(np.float32)
        raw = json.loads(self.meta_path.read_text(encoding="utf-8"))
        self._chunks = [StoredChunk(**row) for row in raw]


class PgVectorStore:
    """Postgres + pgvector backend (cosine distance via <=> )."""

    def __init__(self, database_url: str, dim: int) -> None:
        self.database_url = database_url
        self.dim = dim
        self._ensure_schema()

    def _connect(self):
        import psycopg

        return psycopg.connect(self.database_url)

    def _ensure_schema(self) -> None:
        with self._connect() as conn:
            conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
            conn.execute(
                f"""
                CREATE TABLE IF NOT EXISTS kb_chunks (
                    chunk_id TEXT PRIMARY KEY,
                    doc_id TEXT NOT NULL,
                    text TEXT NOT NULL,
                    source_path TEXT NOT NULL,
                    chunk_index INT NOT NULL,
                    embedding vector({self.dim}) NOT NULL
                )
                """
            )
            conn.commit()

    def reset(self) -> None:
        with self._connect() as conn:
            conn.execute("TRUNCATE TABLE kb_chunks")
            conn.commit()

    def upsert(self, chunks: list[StoredChunk], vectors: np.ndarray) -> None:
        if len(chunks) != len(vectors):
            raise ValueError("chunks and vectors length mismatch")
        with self._connect() as conn:
            for chunk, vector in zip(chunks, vectors, strict=True):
                embedding = "[" + ",".join(f"{float(x):.8f}" for x in vector.tolist()) + "]"
                conn.execute(
                    """
                    INSERT INTO kb_chunks (chunk_id, doc_id, text, source_path, chunk_index, embedding)
                    VALUES (%s, %s, %s, %s, %s, %s::vector)
                    ON CONFLICT (chunk_id) DO UPDATE SET
                        doc_id = EXCLUDED.doc_id,
                        text = EXCLUDED.text,
                        source_path = EXCLUDED.source_path,
                        chunk_index = EXCLUDED.chunk_index,
                        embedding = EXCLUDED.embedding
                    """,
                    (
                        chunk.chunk_id,
                        chunk.doc_id,
                        chunk.text,
                        chunk.source_path,
                        chunk.index,
                        embedding,
                    ),
                )
            conn.commit()

    def search(self, query_vector: np.ndarray, top_k: int) -> list[SearchHit]:
        embedding = "[" + ",".join(f"{float(x):.8f}" for x in query_vector.tolist()) + "]"
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT chunk_id, doc_id, text, source_path, chunk_index,
                       1 - (embedding <=> %s::vector) AS score
                FROM kb_chunks
                ORDER BY embedding <=> %s::vector
                LIMIT %s
                """,
                (embedding, embedding, top_k),
            ).fetchall()
        hits: list[SearchHit] = []
        for row in rows:
            hits.append(
                SearchHit(
                    chunk=StoredChunk(
                        chunk_id=row[0],
                        doc_id=row[1],
                        text=row[2],
                        source_path=row[3],
                        index=row[4],
                    ),
                    score=float(row[5]),
                )
            )
        return hits

    def count(self) -> int:
        with self._connect() as conn:
            row = conn.execute("SELECT COUNT(*) FROM kb_chunks").fetchone()
            return int(row[0]) if row else 0


def build_store(backend: str, *, local_path: str, database_url: str, dim: int) -> VectorStore:
    if backend == "local":
        return LocalVectorStore(local_path)
    if backend == "pgvector":
        return PgVectorStore(database_url, dim=dim)
    raise ValueError(f"Unknown store backend: {backend}")
