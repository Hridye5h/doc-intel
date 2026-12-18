"""Provider-neutral pieces of the model layer: errors, content parts, usage records, the provider interface.

Nothing outside app/llm/ imports a model SDK; the rest of the app uses these types and app.llm.client.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass, field
from typing import Any, Protocol

from pydantic import BaseModel


# ------------------------------------------------------------------ errors (mapped to API error codes)
class LLMError(Exception):
    code = "MODEL_ERROR"
    http_status = 502
    retryable = False

    def __init__(self, message: str, retry_after: float | None = None, details: dict | None = None):
        super().__init__(message)
        self.retry_after = retry_after
        self.details = details or {}


class LLMTimeout(LLMError):
    code, http_status, retryable = "MODEL_TIMEOUT", 504, True


class LLMRateLimited(LLMError):
    code, http_status, retryable = "RATE_LIMITED", 429, True


class LLMQuotaExhausted(LLMError):
    """The model's daily free-tier allowance is used up; fails fast until the reset time."""

    code, http_status, retryable = "QUOTA_EXHAUSTED", 429, False


class LLMUnavailable(LLMError):
    code, http_status, retryable = "MODEL_UNAVAILABLE", 503, True


class LLMAuthError(LLMError):
    code, http_status = "MODEL_AUTH_ERROR", 503


class LLMRefused(LLMError):
    code, http_status = "MODEL_REFUSED", 502


class LLMTruncated(LLMError):
    code, http_status = "MODEL_TRUNCATED", 502


class LLMInvalidOutput(LLMError):
    code, http_status = "MODEL_INVALID_OUTPUT", 502


# ------------------------------------------------------------------ content parts
def text_part(text: str) -> dict:
    return {"type": "text", "text": text}


def image_part(png: bytes, detail: str = "standard") -> dict:
    """A PNG page image. detail: "standard" for ordinary pages, "high" for chart/scanned pages."""
    return {"type": "image", "data": png, "mime_type": "image/png", "detail": detail}


# ------------------------------------------------------------------ results and records
@dataclass
class Generation:
    parsed: BaseModel | None
    finish_reason: str                     # normalised: stop | max_tokens | refusal | invalid
    raw_finish_reason: str | None
    usage: dict                            # input_tokens, cached_tokens, cache_write_tokens, output_tokens, thinking_tokens
    model_version: str | None = None
    detail: str | None = None              # e.g. block reason or validation error


@dataclass
class CallRecord:
    model: str
    purpose: str
    provider: str = ""
    input_tokens: int = 0
    cached_tokens: int = 0
    cache_write_tokens: int = 0
    output_tokens: int = 0
    thinking_tokens: int = 0
    cost_usd: float = 0.0
    billed_usd: float = 0.0
    billing_tier: str = "free"
    latency_ms: float = 0.0
    attempts: int = 1
    image_input_tokens: int = 0
    finish_reason: str | None = None
    error: str | None = None

    def as_dict(self) -> dict:
        return dict(self.__dict__)


@dataclass
class CallLog:
    """Collects the LLM calls made for one owner (a job or a query) and persists each one."""

    owner_type: str
    owner_id: str
    calls: list[CallRecord] = field(default_factory=list)
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def add(self, rec: CallRecord) -> None:
        from app.storage import repo

        with self._lock:
            self.calls.append(rec)
        repo.insert_llm_call(self.owner_type, self.owner_id, rec.as_dict())

    @property
    def cost_usd(self) -> float:
        return round(sum(c.cost_usd for c in self.calls), 6)

    @property
    def billed_usd(self) -> float:
        return round(sum(c.billed_usd for c in self.calls), 6)

    def summary(self) -> dict:
        tiers = {c.billing_tier for c in self.calls}
        return {
            "llm_call_count": len(self.calls),
            "input_tokens": sum(c.input_tokens for c in self.calls),
            "cached_tokens": sum(c.cached_tokens for c in self.calls),
            "output_tokens": sum(c.output_tokens for c in self.calls),
            "thinking_tokens": sum(c.thinking_tokens for c in self.calls),
            "cost_usd": self.cost_usd,
            "billed_usd": self.billed_usd,
            "billing_tier": tiers.pop() if len(tiers) == 1 else ("mixed" if tiers else None),
        }


# ------------------------------------------------------------------ provider interface
class Provider(Protocol):
    name: str
    self_retrying: bool          # True if the SDK already retries 429/5xx (then the wrapper does not)
    billing_tier: str            # "free" or "paid"
    box_instruction: str         # how the model should report regions in an image

    def generate_structured(self, *, model: str, system: list[str], parts: list[dict], schema: type[BaseModel],
                            max_output_tokens: int, thinking: str, cache_system: bool) -> Generation: ...

    def box_to_pt(self, box: list[float], image_w: int, image_h: int, page_w_pt: float,
                  page_h_pt: float) -> list[float]: ...

    def ping(self, model: str) -> None: ...


def estimate_input_tokens(system: list[str], parts: list[dict[str, Any]], image_tokens: dict[str, int]) -> int:
    n = sum(len(s) for s in system) // 4
    for p in parts:
        if p["type"] == "text":
            n += len(p["text"]) // 4
        elif p["type"] == "image":
            n += image_tokens.get(p.get("detail", "standard"), 1100)
    return n
