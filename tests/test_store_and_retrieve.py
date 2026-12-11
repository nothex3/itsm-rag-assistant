from __future__ import annotations

from app.service import RagService


def test_ingest_and_count(service: RagService):
    assert service.store.count() > 0


def test_retrieve_password_question(service: RagService):
    result = service.ask("How do I reset my corporate password?")
    assert result.citations
    assert any(c.doc_id == "password-reset" for c in result.citations)
    assert result.answer
    assert "portal" in result.answer.lower() or "password" in result.answer.lower()


def test_retrieve_vpn_profile(service: RagService):
    result = service.ask("Which VPN configuration profile should I import?")
    assert any(c.doc_id == "vpn-access" for c in result.citations)
    assert "corp-remote" in result.answer.lower() or "corp-remote" in " ".join(
        c.snippet.lower() for c in result.citations
    )
