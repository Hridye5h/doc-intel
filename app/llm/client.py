"""Claude API wrapper: structured outputs, refusal/truncation checks, error mapping, usage + cost recording.

Retries for 429/5xx/timeouts are done by the SDK itself (max_retries); we do not wrap our own retry loop around it.
"""

from __future__ import annotations

import base64
import threading
import time
from dataclasses import dataclass, field
from typing import Any, TypeVar

import anthropic
import structlog
from pydantic import BaseModel

from app.config import get_settings
from app.llm.cost import call_cost
from app.observability import metrics

log = structlog.get_logger()
T = TypeVar("T", bound=BaseModel)

FALLBACK_BETA = "server-side-fallback-2026-07-01"
FALLBACK_MODELS = {"claude-sonnet-5-5", "claude-opus-5-5"}  # Haiku 5.5 has no server-side fallback


class LLMError(Exception):
    code = "MODEL_ERROR"
    http_status = 502

    def __init__(self, message: str, retry_after: str | None = None):
        super().__init__(message)
        self.retry_after = retry_after


class LLMTimeout(LLMError):
    code, http_status = "MODEL_TIMEOUT", 504


class LLMRateLimited(LLMError):
    code, http_status = "RATE_LIMITED", 429


class LLMUnavailable(LLMError):
    code, http_status = "MODEL_UNAVAILABLE", 503


class LLMAuthError(LLMError):
    code, http_status = "MODEL_AUTH_ERROR", 503


class LLMRefused(LLMError):
    code, http_status = "MODEL_REFUSED", 502


class LLMTruncated(LLMError):
    code, http_status = "MODEL_TRUNCATED", 502


class LLMInvalidOutput(LLMError):
    code, http_status = "MODEL_INVALID_OUTPUT", 502


@dataclass
class CallRecord:
    model: str
    purpose: str
    input_tokens: int = 0
    cache_read_input_tokens: int = 0
    cache_creation_input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0
    latency_ms: float = 0.0
    stop_reason: str | None = None
    error: str | None = None

    def as_dict(self) -> dict:
        return dict(self.__dict__)


@dataclass
class CallLog:
    """Collects the LLM calls made for one owner (a job or a query)."""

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


def image_block(png: bytes) -> dict:
    return {"type": "image", "source": {"type": "base64", "media_type": "image/png",
                                        "data": base64.standard_b64encode(png).decode("ascii")}}


class LLM:
    def __init__(self, client: Any | None = None):
        s = get_settings()
        self._client = client  # created lazily so credential errors surface as LLMAuthError, not at startup
        self._sem = threading.Semaphore(s.global_llm_concurrency)

    def _get_client(self):
        if self._client is None:
            s = get_settings()
            self._client = anthropic.Anthropic(max_retries=s.llm_max_retries, timeout=s.llm_timeout_s)
        return self._client

    def ping(self) -> None:
        self._get_client().models.retrieve(get_settings().enrich_model)

    def structured(self, *, model: str, purpose: str, system: str | list[dict], content: list[dict],
                   output_format: type[T], max_tokens: int, effort: str, calls: CallLog | None = None,
                   cache_system: bool = False) -> T:
        s = get_settings()
        if s.fault_inject == "timeout":
            raise LLMTimeout("Injected fault: model timeout")
        if s.fault_inject == "rate_limit":
            raise LLMRateLimited("Injected fault: rate limited", retry_after="10")
        if isinstance(system, str):
            system = [{"type": "text", "text": system}]
        if cache_system and system:
            system = [*system[:-1], {**system[-1], "cache_control": {"type": "ephemeral"}}]
        kwargs: dict[str, Any] = dict(
            model=model, max_tokens=max_tokens, system=system,
            messages=[{"role": "user", "content": content}],
            thinking={"type": "adaptive"},
            output_config={"effort": effort},
            output_format=output_format,
        )
        rec = CallRecord(model=model, purpose=purpose)
        t0 = time.perf_counter()
        try:
            with self._sem:
                if s.use_refusal_fallback and model in FALLBACK_MODELS:
                    resp = self._get_client().beta.messages.parse(betas=[FALLBACK_BETA], fallbacks="default", **kwargs)
                else:
                    resp = self._get_client().messages.parse(**kwargs)
        except anthropic.APITimeoutError as exc:
            self._fail(rec, t0, calls, "timeout")
            raise LLMTimeout(f"Model call timed out: {exc}") from exc
        except anthropic.RateLimitError as exc:
            self._fail(rec, t0, calls, "rate_limit")
            raise LLMRateLimited("Rate limited by the model API.", retry_after=exc.response.headers.get("retry-after")) from exc
        except (anthropic.AuthenticationError, anthropic.PermissionDeniedError) as exc:
            self._fail(rec, t0, calls, "auth")
            raise LLMAuthError("Model API credentials are missing or invalid.") from exc
        except anthropic.BadRequestError as exc:
            self._fail(rec, t0, calls, "bad_request")
            raise LLMError(f"Model API rejected the request: {exc.message}") from exc
        except anthropic.APIStatusError as exc:
            self._fail(rec, t0, calls, f"status_{exc.status_code}")
            raise LLMUnavailable(f"Model API error {exc.status_code}.") from exc
        except anthropic.APIConnectionError as exc:
            self._fail(rec, t0, calls, "connection")
            raise LLMUnavailable("Could not reach the model API.") from exc
        except anthropic.AnthropicError as exc:  # e.g. missing credentials raised client-side
            self._fail(rec, t0, calls, type(exc).__name__)
            raise LLMAuthError(f"Model client error: {exc}") from exc
        except TypeError as exc:  # the SDK raises TypeError when no credentials can be resolved
            if "authentication" not in str(exc).lower():
                raise
            self._fail(rec, t0, calls, "no_credentials")
            raise LLMAuthError("No Claude API credentials are configured (run `ant auth login` or set ANTHROPIC_API_KEY).") from exc

        rec.latency_ms = round((time.perf_counter() - t0) * 1000, 1)
        u = resp.usage
        rec.model = getattr(resp, "model", None) or model
        rec.input_tokens = u.input_tokens or 0
        rec.output_tokens = u.output_tokens or 0
        rec.cache_read_input_tokens = getattr(u, "cache_read_input_tokens", 0) or 0
        rec.cache_creation_input_tokens = getattr(u, "cache_creation_input_tokens", 0) or 0
        rec.cost_usd = call_cost(rec.model, rec.input_tokens, rec.output_tokens, rec.cache_read_input_tokens,
                                 rec.cache_creation_input_tokens)
        rec.stop_reason = resp.stop_reason
        self._record(rec, calls)

        if resp.stop_reason == "refusal":
            raise LLMRefused("The model declined to answer.")
        if resp.stop_reason == "max_tokens":
            raise LLMTruncated("The model output hit max_tokens.")
        parsed = getattr(resp, "parsed_output", None)
        if parsed is None:
            raise LLMInvalidOutput("The model output did not match the schema.")
        return parsed

    def _fail(self, rec: CallRecord, t0: float, calls: CallLog | None, err: str) -> None:
        rec.latency_ms = round((time.perf_counter() - t0) * 1000, 1)
        rec.error = err
        metrics.LLM_ERRORS.labels(model=rec.model, error=err).inc()
        self._record(rec, calls)

    def _record(self, rec: CallRecord, calls: CallLog | None) -> None:
        for kind, n in (("input", rec.input_tokens), ("output", rec.output_tokens),
                        ("cache_read", rec.cache_read_input_tokens), ("cache_write", rec.cache_creation_input_tokens)):
            if n:
                metrics.LLM_TOKENS.labels(model=rec.model, purpose=rec.purpose, kind=kind).inc(n)
        if rec.cost_usd:
            metrics.LLM_COST.labels(model=rec.model, purpose=rec.purpose).inc(rec.cost_usd)
        log.info("llm_call", **rec.as_dict())
        if calls is not None:
            calls.add(rec)


_llm: LLM | None = None
_llm_lock = threading.Lock()


def get_llm() -> LLM:
    global _llm
    with _llm_lock:
        if _llm is None:
            _llm = LLM()
    return _llm


def set_llm(llm: LLM | None) -> None:
    """Tests inject a fake client here."""
    global _llm
    with _llm_lock:
        _llm = llm
