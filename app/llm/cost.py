"""Cost accounting from normalised usage (§H.2). Formulas and sources are in config/pricing.yaml.

Normalised usage (every provider): input_tokens = uncached prompt tokens, cached_tokens = prompt tokens read
from cache, cache_write_tokens = tokens written to cache, output_tokens = visible output, thinking_tokens =
thinking billed separately (Gemini; 0 for Claude, whose output_tokens already include thinking).
"""

from __future__ import annotations

import datetime as dt
from functools import lru_cache

import yaml

from app.config import get_settings


@lru_cache
def load_pricing() -> dict:
    with open(get_settings().pricing_file, encoding="utf-8") as f:
        return yaml.safe_load(f)["models"]


def model_info(model: str) -> dict | None:
    return load_pricing().get(model)


def allowed_answer_models(provider: str) -> list[str]:
    """Models a query may ask for: listed for this provider and, on the Gemini free tier, with a daily allowance."""
    out = []
    for name, info in load_pricing().items():
        if info.get("provider") != provider:
            continue
        if provider == "gemini" and not ((info.get("free_tier") or {}).get("rpd")):
            continue
        out.append(name)
    return out


def free_tier_limits(model: str) -> dict | None:
    info = model_info(model)
    return (info or {}).get("free_tier")


def prices_for(model: str, on: dt.date | None = None) -> dict | None:
    info = model_info(model)
    if not info:
        return None
    on = on or dt.date.today()
    periods = sorted(info["prices"], key=lambda p: p["from"])
    current = None
    for p in periods:
        if dt.date.fromisoformat(str(p["from"])) <= on:
            current = p
    return current or periods[0]


def call_cost(model: str, input_tokens: int, output_tokens: int, cached_tokens: int = 0, cache_write_tokens: int = 0,
              thinking_tokens: int = 0, on: dt.date | None = None) -> float:
    prices = prices_for(model, on)
    if prices is None:
        return 0.0
    total_prompt = input_tokens + cached_tokens + cache_write_tokens
    if prices.get("long_context") and total_prompt > prices.get("long_context_threshold", 10**12):
        prices = {**prices, **prices["long_context"]}
    cost = (input_tokens * prices["input"]
            + cached_tokens * prices.get("cache_read", prices["input"])
            + cache_write_tokens * prices.get("cache_write", prices["input"])
            + (output_tokens + thinking_tokens) * prices["output"]) / 1_000_000
    return round(cost, 6)
