from __future__ import annotations

from app.llm import StubChatClient
from app.service import SYSTEM_PROMPT


def test_system_prompt_is_grounded_and_suggests_ticket():
    lower = SYSTEM_PROMPT.lower()
    assert "only from the provided context" in lower
    assert "do not invent" in lower
    assert "ticket" in lower


def test_stub_llm_suggests_ticket_when_context_empty():
    answer = StubChatClient().complete(
        system=SYSTEM_PROMPT,
        user="Context:\n\nQuestion:\nHow do I configure quantum fax routing?",
    )
    lower = answer.lower()
    assert "enough information" in lower
    assert "ticket" in lower
