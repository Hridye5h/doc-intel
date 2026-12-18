"""Per-model free-tier limiter: token buckets for RPM and input-TPM, plus a daily request counter in SQLite.

Daily counts are keyed on the provider's quota day (midnight America/Los_Angeles for Gemini), so they survive
restarts. When the daily allowance would be exceeded the call fails fast with QUOTA_EXHAUSTED.
"""

from __future__ import annotations

import datetime as dt
import threading
import time
from zoneinfo import ZoneInfo

from app.config import get_settings
from app.llm.base import LLMQuotaExhausted, LLMRateLimited
from app.llm.cost import free_tier_limits
from app.storage import repo

MAX_WAIT_S = 70.0  # longest we wait for a per-minute bucket before giving up with RATE_LIMITED


def _tz() -> ZoneInfo:
    return ZoneInfo(get_settings().quota_timezone)


def quota_day(now: dt.datetime | None = None) -> str:
    now = now or dt.datetime.now(_tz())
    return now.astimezone(_tz()).date().isoformat()


def next_reset(now: dt.datetime | None = None) -> dt.datetime:
    now = (now or dt.datetime.now(_tz())).astimezone(_tz())
    tomorrow = (now + dt.timedelta(days=1)).date()
    return dt.datetime.combine(tomorrow, dt.time(0, 0), tzinfo=_tz())


class _Bucket:
    def __init__(self, capacity: float, per_minute: float):
        self.capacity = capacity
        self.rate = per_minute / 60.0
        self.level = capacity
        self.t = time.monotonic()

    def _refill(self) -> None:
        now = time.monotonic()
        self.level = min(self.capacity, self.level + (now - self.t) * self.rate)
        self.t = now

    def wait_time(self, amount: float) -> float:
        self._refill()
        amount = min(amount, self.capacity)
        return 0.0 if self.level >= amount else (amount - self.level) / self.rate

    def take(self, amount: float) -> None:
        self._refill()
        self.level -= min(amount, self.capacity)


class ModelLimiter:
    def __init__(self, model: str, rpm: int | None, tpm: int | None, rpd: int | None):
        self.model, self.rpm, self.tpm, self.rpd = model, rpm, tpm, rpd
        self._lock = threading.Lock()
        self._req = _Bucket(rpm, rpm) if rpm else None
        self._tok = _Bucket(tpm, tpm) if tpm else None

    def status(self) -> dict:
        day = quota_day()
        used = repo.quota_used(self.model, day)
        return {"model": self.model, "rpm": self.rpm, "tpm": self.tpm, "rpd": self.rpd, "quota_day": day,
                "used_today": used, "remaining_today": (max(0, self.rpd - used) if self.rpd else None),
                "resets_at": next_reset().isoformat()}

    def acquire(self, est_tokens: int, deadline: float | None = None) -> None:
        """Block until a request may be sent (bounded), then count it against today's allowance."""
        while True:
            with self._lock:
                day = quota_day()
                if self.rpd is not None and repo.quota_used(self.model, day) >= self.rpd:
                    raise LLMQuotaExhausted(
                        f"The daily free-tier limit of {self.rpd} requests for {self.model} is used up.",
                        details={"model": self.model, "limit_per_day": self.rpd, "resets_at": next_reset().isoformat()})
                wait = max(self._req.wait_time(1) if self._req else 0.0,
                           self._tok.wait_time(est_tokens) if self._tok else 0.0)
                if wait <= 0:
                    if self._req:
                        self._req.take(1)
                    if self._tok:
                        self._tok.take(est_tokens)
                    repo.quota_increment(self.model, day)
                    return
            limit = min(MAX_WAIT_S, (deadline - time.time()) if deadline else MAX_WAIT_S)
            if wait > limit:
                raise LLMRateLimited(f"Per-minute limit for {self.model} reached.", retry_after=round(wait, 1))
            time.sleep(min(wait, limit) + 0.05)

    def mark_exhausted(self) -> None:
        """The server said the daily quota is used up: record it so later calls fail fast."""
        if self.rpd:
            repo.quota_set(self.model, quota_day(), self.rpd)


_limiters: dict[str, ModelLimiter] = {}
_lock = threading.Lock()


def get_limiter(model: str) -> ModelLimiter:
    with _lock:
        lim = _limiters.get(model)
        if lim is None:
            ft = free_tier_limits(model) if get_settings().llm_provider == "gemini" else None
            ft = ft or {}
            lim = ModelLimiter(model, ft.get("rpm"), ft.get("tpm"), ft.get("rpd"))
            _limiters[model] = lim
        return lim


def reset_limiters() -> None:
    with _lock:
        _limiters.clear()


def quota_report(models: list[str]) -> list[dict]:
    return [get_limiter(m).status() for m in models if m]
