"""Cost accounting from `usage` (§H.2).

`usage.input_tokens` already excludes cached tokens, so per call:
    cost = input_tokens*p_in + cache_read_input_tokens*p_cache_read
         + cache_creation_input_tokens*p_cache_write + output_tokens*p_out
"""

from __future__ import annotations

from functools import lru_cache

import yaml

from app.config import get_settings


@lru_cache
def load_pricing() -> dict:
    with open(get_settings().pricing_file, encoding="utf-8") as f:
        return yaml.safe_load(f)["models"]


def call_cost(model: str, input_tokens: int, output_tokens: int, cache_read: int = 0, cache_write: int = 0) -> float:
    prices = load_pricing().get(model)
    if prices is None:
        return 0.0
    total_prompt = input_tokens + cache_read + cache_write
    if prices.get("long_context") and total_prompt > prices.get("long_context_threshold", 10**12):
        prices = {**prices, **prices["long_context"]}
    cost = (input_tokens * prices["input"] + cache_read * prices.get("cache_read", prices["input"])
            + cache_write * prices.get("cache_write", prices["input"]) + output_tokens * prices["output"]) / 1_000_000
    return round(cost, 6)
