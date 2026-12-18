"""Prometheus collectors exposed at GET /metrics."""

from __future__ import annotations

from prometheus_client import Counter, Histogram

REQUESTS = Counter("die_requests_total", "HTTP requests", ["endpoint", "method", "status"])
STAGE_DURATION = Histogram(
    "die_stage_duration_seconds", "Pipeline stage duration", ["pipeline", "stage"],
    buckets=(0.01, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10, 20, 40, 80),
)
STAGE_FAILURES = Counter("die_stage_failures_total", "Pipeline stage failures", ["pipeline", "stage", "error"])
LLM_TOKENS = Counter("die_llm_tokens_total", "LLM tokens", ["model", "purpose", "kind"])
LLM_COST = Counter("die_llm_cost_usd_total", "Estimated LLM cost in USD", ["model", "purpose"])
LLM_ERRORS = Counter("die_llm_errors_total", "LLM call errors", ["model", "error"])
INGEST_PAGES = Counter("die_ingest_pages_total", "Ingested pages by kind", ["kind"])
ABSTENTIONS = Counter("die_abstentions_total", "Answers with status insufficient", ["reason"])
VERIFICATION_FAILURES = Counter("die_verification_failures_total", "Grounding check failures", ["check"])
