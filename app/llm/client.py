"""The model-layer facade used by the rest of the app: provider choice, free-tier limiter, one bounded retry
policy, usage/cost recording and finish-reason handling. Nothing outside app/llm/ imports a model SDK.
"""

from __future__ import annotations

import threading
import time
from typing import TypeVar

import structlog
from pydantic import BaseModel

from app.config import get_settings
from app.llm.base import (CallLog, CallRecord, LLMError, LLMInvalidOutput, LLMQuotaExhausted, LLMRateLimited,
                          LLMRefused, LLMTimeout, LLMTruncated, LLMUnavailable, LLMAuthError, Provider,
                          estimate_input_tokens, image_part, text_part)
from app.llm.cost import call_cost
from app.llm.ratelimit import get_limiter, quota_report
from app.observability import metrics

__all__ = ["LLM", "get_llm", "set_llm", "CallLog", "CallRecord", "LLMError", "LLMTimeout", "LLMRateLimited",
           "LLMQuotaExhausted", "LLMUnavailable", "LLMAuthError", "LLMRefused", "LLMTruncated", "LLMInvalidOutput",
           "image_part", "text_part"]

log = structlog.get_logger()
T = TypeVar("T", bound=BaseModel)
MAX_BACKOFF_S = 60.0
SMALL_DAILY_QUOTA = 50  # requests per day at or below which retries are capped at 2 attempts


def make_provider() -> Provider:
    s = get_settings()
    if s.llm_provider == "anthropic":
        from app.llm.anthropic_provider import AnthropicProvider

        return AnthropicProvider(s.llm_max_retries, s.llm_timeout_s, s.use_refusal_fallback)
    from app.llm.gemini_provider import GeminiProvider

    key = s.gemini_api_key.get_secret_value() if s.gemini_api_key else None
    return GeminiProvider(key or None, s.llm_timeout_s)


def _system_texts(system) -> list[str]:
    if not system:
        return []
    if isinstance(system, str):
        return [system]
    return [b["text"] if isinstance(b, dict) else str(b) for b in system]


class LLM:
    def __init__(self, provider: Provider | None = None):
        self.provider = provider or make_provider()
        self._sem = threading.Semaphore(get_settings().global_llm_concurrency)

    # --- provider facts the rest of the app needs
    @property
    def box_instruction(self) -> str:
        return self.provider.box_instruction

    def pt_to_box(self, bbox_pt, image_w, image_h, page_w_pt, page_h_pt) -> list[float]:
        return self.provider.pt_to_box(bbox_pt, image_w, image_h, page_w_pt, page_h_pt)

    def box_to_pt(self, box, image_w, image_h, page_w_pt, page_h_pt) -> list[float]:
        return self.provider.box_to_pt(box, image_w, image_h, page_w_pt, page_h_pt)

    def quota(self) -> list[dict]:
        s = get_settings()
        return quota_report([s.answer_model, s.enrich_model, s.escalation_model])

    def ping(self) -> None:
        self.provider.ping(get_settings().answer_model)

    # --- the one call shape used by the app
    def structured(self, *, model: str, purpose: str, system, content: list[dict], output_format: type[T],
                   max_tokens: int, effort: str, calls: CallLog | None = None, cache_system: bool = False,
                   deadline: float | None = None) -> T:
        s = get_settings()
        if s.fault_inject == "timeout":
            raise LLMTimeout("Injected fault: model timeout")
        if s.fault_inject == "rate_limit":
            raise LLMRateLimited("Injected fault: rate limited", retry_after=10)
        if s.fault_inject == "quota":
            raise LLMQuotaExhausted("Injected fault: daily quota exhausted")
        system_texts = _system_texts(system)
        est = estimate_input_tokens(system_texts, content, getattr(self.provider, "image_tokens", {}))
        check = getattr(self.provider, "check_credentials", None)
        if check is not None:
            check()  # fail before counting a request against the daily allowance
        limiter = get_limiter(model)
        attempts_allowed = 1 if self.provider.self_retrying else max(1, s.llm_wrapper_retries)
        if limiter.rpd is not None and limiter.rpd <= SMALL_DAILY_QUOTA:
            # every failed attempt (503, timeout) still counts against a tiny daily allowance
            attempts_allowed = min(attempts_allowed, 2)
        if limiter.rpd is not None and limiter.rpd <= SMALL_DAILY_QUOTA:
            # every failed attempt (503, timeout) still counts against a tiny daily allowance
            attempts_allowed = min(attempts_allowed, 2)
        rec = CallRecord(model=model, purpose=purpose, provider=self.provider.name,
                         billing_tier=self.provider.billing_tier)
        t0 = time.perf_counter()
        attempt = 0
        while True:
            attempt += 1
            rec.attempts = attempt
            try:
                limiter.acquire(est, deadline)
                with self._sem:
                    gen = self.provider.generate_structured(
                        model=model, system=system_texts, parts=content, schema=output_format,
                        max_output_tokens=max_tokens, thinking=effort, cache_system=cache_system)
                break
            except LLMQuotaExhausted as exc:
                limiter.mark_exhausted()
                exc.details.setdefault("model", model)
                exc.details.setdefault("resets_at", limiter.status()["resets_at"])
                self._fail(rec, t0, calls, exc.code)
                raise
            except LLMError as exc:
                if not exc.retryable or attempt >= attempts_allowed:
                    self._fail(rec, t0, calls, exc.code)
                    raise
                delay = exc.retry_after if exc.retry_after is not None else min(MAX_BACKOFF_S, 2.0 ** attempt)
                if deadline is not None and time.time() + delay > deadline:
                    self._fail(rec, t0, calls, exc.code)
                    raise
                log.warning("llm_retry", model=model, purpose=purpose, attempt=attempt, error=exc.code,
                            sleep_s=round(delay, 2))
                time.sleep(delay)

        rec.latency_ms = round((time.perf_counter() - t0) * 1000, 1)
        rec.model = gen.model_version or model
        for k in ("input_tokens", "cached_tokens", "cache_write_tokens", "output_tokens", "thinking_tokens"):
            setattr(rec, k, int(gen.usage.get(k, 0) or 0))
        rec.image_input_tokens = int(gen.usage.get("image_input_tokens", 0) or 0)
        rec.cost_usd = call_cost(model, rec.input_tokens, rec.output_tokens, rec.cached_tokens, rec.cache_write_tokens,
                                 rec.thinking_tokens)
        rec.billed_usd = 0.0 if rec.billing_tier == "free" else rec.cost_usd
        rec.finish_reason = gen.raw_finish_reason or gen.finish_reason
        if gen.finish_reason != "stop":
            rec.error = gen.finish_reason
        self._record(rec, calls)

        if gen.finish_reason == "refusal":
            raise LLMRefused(f"The model declined to answer ({gen.raw_finish_reason}).")
        if gen.finish_reason == "max_tokens":
            raise LLMTruncated("The model output hit the output-token limit.")
        if gen.parsed is None:
            raise LLMInvalidOutput(f"The model output did not match the schema: {gen.detail or gen.raw_finish_reason}")
        return gen.parsed

    def _fail(self, rec: CallRecord, t0: float, calls: CallLog | None, err: str) -> None:
        rec.latency_ms = round((time.perf_counter() - t0) * 1000, 1)
        rec.error = err
        metrics.LLM_ERRORS.labels(model=rec.model, error=err).inc()
        self._record(rec, calls)

    def _record(self, rec: CallRecord, calls: CallLog | None) -> None:
        for kind, n in (("input", rec.input_tokens), ("output", rec.output_tokens), ("cache_read", rec.cached_tokens),
                        ("thinking", rec.thinking_tokens)):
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


def set_llm(llm) -> None:
    """Tests inject a fake here (anything with the same `structured` signature)."""
    global _llm
    with _llm_lock:
        _llm = llm
