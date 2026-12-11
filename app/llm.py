"""OpenAI-compatible chat client with offline stub for tests."""

from __future__ import annotations

import re
from typing import Protocol

import httpx


class ChatClient(Protocol):
    model: str

    def complete(self, *, system: str, user: str) -> str: ...


class StubChatClient:
    """Extractive stub: pick sentences from context that overlap the question."""

    def __init__(self, model: str = "stub-chat") -> None:
        self.model = model

    def complete(self, *, system: str, user: str) -> str:
        context = _extract_block(user, "Context:")
        question = _extract_block(user, "Question:")
        q_tokens = _tokens(question)

        # Drop citation headers like "[1] doc_id=password-reset".
        cleaned_lines = []
        for line in context.splitlines():
            if re.match(r"^\[\d+\]\s+doc_id=", line.strip()):
                continue
            cleaned_lines.append(line)
        context = "\n".join(cleaned_lines).strip()

        raw_blocks = [b.strip() for b in re.split(r"\n\s*\n+", context) if b.strip()]
        # Re-attach heading-only fragments to the following body block.
        blocks: list[str] = []
        pending = ""
        for block in raw_blocks:
            lines = [ln for ln in block.splitlines() if ln.strip()]
            heading_only = bool(lines) and all(ln.lstrip().startswith("#") for ln in lines)
            if heading_only:
                pending = f"{pending}\n\n{block}".strip() if pending else block
                continue
            blocks.append(f"{pending}\n\n{block}".strip() if pending else block)
            pending = ""
        if pending:
            blocks.append(pending)

        scored_blocks: list[tuple[float, str]] = []
        for block in blocks:
            b_tokens = _tokens(block)
            overlap = len(q_tokens & b_tokens)
            if not overlap:
                continue
            # Prefer absolute overlap; small length bonus so short headings lose to body text.
            scored_blocks.append((overlap + min(len(block), 400) / 400.0, block))
        scored_blocks.sort(key=lambda item: item[0], reverse=True)

        if scored_blocks:
            answer = "\n\n".join(block for _, block in scored_blocks[:2])
            return answer[:1400]
        if context:
            return context[:500]
        return (
            "I do not have enough information in the knowledge base to answer. "
            "Please open an IT support ticket and include your user id, the error "
            "message or screenshot, asset/hostname if relevant, and how urgent this is."
        )


class HttpChatClient:
    """OpenAI-compatible chat completions client."""

    def __init__(
        self,
        *,
        base_url: str,
        api_key: str,
        model: str,
        timeout: float = 60.0,
        max_tokens: int = 1024,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.timeout = timeout
        self.max_tokens = max_tokens

    def complete(self, *, system: str, user: str) -> str:
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "temperature": 0,
            "max_tokens": self.max_tokens,
        }
        headers = {"Authorization": f"Bearer {self.api_key}"}
        with httpx.Client(timeout=self.timeout) as client:
            response = client.post(
                f"{self.base_url}/chat/completions",
                json=payload,
                headers=headers,
            )
            response.raise_for_status()
            return response.json()["choices"][0]["message"]["content"]


def build_chat_client(
    provider: str,
    *,
    base_url: str,
    api_key: str,
    model: str,
) -> ChatClient:
    if provider == "stub":
        return StubChatClient(model=model)
    if provider == "http":
        return HttpChatClient(base_url=base_url, api_key=api_key, model=model)
    raise ValueError(f"Unknown LLM provider: {provider}")


def _tokens(text: str) -> set[str]:
    return {t for t in re.findall(r"[a-z0-9а-яё]+", text.lower()) if len(t) > 2}


def _extract_block(text: str, label: str) -> str:
    if label not in text:
        return text
    after = text.split(label, 1)[1]
    # Stop at next labeled block if present
    for other in ("Context:", "Question:", "Instructions:"):
        if other == label:
            continue
        if other in after:
            after = after.split(other, 1)[0]
    return after.strip()
