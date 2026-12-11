"""Markdown chunking for knowledge-base documents."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Chunk:
    chunk_id: str
    doc_id: str
    text: str
    source_path: str
    index: int


_HEADING = re.compile(r"(?m)^(#{1,6}\s+.+)$")


def _stable_id(*parts: str) -> str:
    digest = hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()
    return digest[:16]


def _is_heading_only(text: str) -> bool:
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    return bool(lines) and all(_HEADING.match(ln) for ln in lines)


def split_markdown(text: str, *, chunk_size: int = 500, chunk_overlap: int = 80) -> list[str]:
    """Split markdown into overlapping character windows, preferring heading boundaries."""
    text = text.strip()
    if not text:
        return []

    sections: list[str] = []
    parts = _HEADING.split(text)
    buffer = ""
    for part in parts:
        if not part:
            continue
        if _HEADING.match(part):
            # Keep title-only buffers attached to the next heading/body.
            if buffer.strip() and not _is_heading_only(buffer):
                sections.append(buffer.strip())
                buffer = part
            else:
                buffer = f"{buffer}\n{part}" if buffer else part
        else:
            buffer = f"{buffer}\n{part}" if buffer else part
    if buffer.strip():
        sections.append(buffer.strip())

    if not sections:
        sections = [text]

    # Merge any residual heading-only section into the following body section.
    merged: list[str] = []
    for section in sections:
        if merged and _is_heading_only(merged[-1]):
            merged[-1] = f"{merged[-1]}\n\n{section}".strip()
        else:
            merged.append(section)
    sections = merged

    chunks: list[str] = []
    for section in sections:
        if len(section) <= chunk_size:
            chunks.append(section)
            continue
        start = 0
        while start < len(section):
            end = min(start + chunk_size, len(section))
            piece = section[start:end].strip()
            if piece:
                chunks.append(piece)
            if end >= len(section):
                break
            start = max(end - chunk_overlap, start + 1)
    return chunks


def load_markdown_docs(docs_dir: Path) -> list[tuple[str, str, Path]]:
    """Return (doc_id, text, path) for each .md file under docs_dir."""
    docs: list[tuple[str, str, Path]] = []
    for path in sorted(docs_dir.rglob("*.md")):
        if path.name.lower() == "readme.md":
            continue
        rel = path.relative_to(docs_dir).as_posix()
        doc_id = path.stem
        docs.append((doc_id, path.read_text(encoding="utf-8"), path))
        _ = rel  # retained for clarity / future metadata
    return docs


def chunk_documents(
    docs_dir: Path,
    *,
    chunk_size: int = 500,
    chunk_overlap: int = 80,
) -> list[Chunk]:
    chunks: list[Chunk] = []
    for doc_id, text, path in load_markdown_docs(docs_dir):
        pieces = split_markdown(text, chunk_size=chunk_size, chunk_overlap=chunk_overlap)
        for index, piece in enumerate(pieces):
            chunk_id = _stable_id(doc_id, str(index), piece[:64])
            chunks.append(
                Chunk(
                    chunk_id=chunk_id,
                    doc_id=doc_id,
                    text=piece,
                    source_path=str(path),
                    index=index,
                )
            )
    return chunks
