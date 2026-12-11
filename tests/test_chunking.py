from __future__ import annotations

from pathlib import Path

from app.chunking import chunk_documents, split_markdown

ROOT = Path(__file__).resolve().parents[1]


def test_split_markdown_respects_headings():
    text = "# Title\n\nParagraph one.\n\n## Section\n\n" + ("word " * 200)
    chunks = split_markdown(text, chunk_size=120, chunk_overlap=20)
    assert len(chunks) >= 2
    assert chunks[0].startswith("# Title")


def test_chunk_kb_docs():
    chunks = chunk_documents(ROOT / "docs" / "kb", chunk_size=500, chunk_overlap=80)
    assert len(chunks) >= 10
    doc_ids = {c.doc_id for c in chunks}
    assert "password-reset" in doc_ids
    assert "vpn-access" in doc_ids
