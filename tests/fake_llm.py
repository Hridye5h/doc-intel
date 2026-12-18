"""A fake LLM for unit tests: returns scripted structured outputs, no network."""

from __future__ import annotations

from typing import Callable

from app.llm.client import CallRecord


class FakeLLM:
    def __init__(self, responder: Callable[[str, type, list[dict]], object]):
        self.responder = responder
        self.calls: list[dict] = []

    def ping(self):
        return True

    def structured(self, *, model, purpose, system, content, output_format, max_tokens, effort, calls=None,
                   cache_system=False, deadline=None):
        self.calls.append({"model": model, "purpose": purpose, "content": content, "format": output_format.__name__})
        out = self.responder(purpose, output_format, content)
        if isinstance(out, Exception):
            raise out
        rec = CallRecord(model=model, purpose=purpose, provider="fake", input_tokens=1000, output_tokens=200,
                         cost_usd=0.004)
        if calls is not None:
            calls.add(rec)
        return out


def element_ids_in(content: list[dict]) -> list[str]:
    import re

    ids = []
    for block in content:
        if block.get("type") == "text":
            ids.extend(re.findall(r"\[(e_[0-9a-f]{4}_\d{3}_\d{3})\]", block["text"]))
    return ids


def text_of(content: list[dict]) -> str:
    return "\n".join(b["text"] for b in content if b.get("type") == "text")
