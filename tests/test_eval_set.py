from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_eval_questions_cover_twenty_plus():
    path = ROOT / "eval" / "questions.jsonl"
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(rows) >= 20
    for row in rows:
        assert row["id"]
        assert row["question"]
        assert row["expected_doc_ids"]
        assert row["expected_keywords"]
