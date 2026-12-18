"""Application settings, loaded from environment variables and an optional `.env` file."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=PROJECT_ROOT / ".env", env_file_encoding="utf-8", extra="ignore")

    # Models (exact IDs, no date suffix)
    answer_model: str = "claude-sonnet-5-5"
    enrich_model: str = "claude-haiku-5-5"
    escalation_model: str = "claude-opus-5-5"
    answer_effort: str = "medium"
    enrich_effort: str = "low"
    answer_max_tokens: int = 16000
    enrich_max_tokens: int = 8000
    llm_timeout_s: float = 60.0
    llm_max_retries: int = 4
    escalate_on_failure: bool = True
    use_refusal_fallback: bool = True

    # Storage
    data_dir: Path = PROJECT_ROOT / "data"

    # Limits
    max_file_mb: int = 50
    max_pages: int = 300
    max_queued_jobs: int = 20
    max_question_chars: int = 2000

    # Rendering / OCR
    render_dpi: int = 150
    ocr_dpi: int = 300
    page_long_edge: int = 1568
    chart_page_long_edge: int = 2048

    # Retrieval / QA
    max_context_pages: int = 4
    max_context_pages_cross: int = 6
    max_context_pages_total: int = 8
    enable_reranker: bool = False
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    reranker_model: str = "BAAI/bge-reranker-base"
    gate_dense_threshold: float = 0.55
    gate_term_coverage: float = 0.3
    query_deadline_s: float = 90.0
    ingest_wait_timeout_s: float = 180.0
    page_concurrency: int = 4
    global_llm_concurrency: int = 8

    # Ops
    log_level: str = "INFO"
    api_key: str | None = None  # optional static X-API-Key for the REST API
    fault_inject: str | None = None  # e.g. "timeout" (tests only)
    pricing_file: Path = PROJECT_ROOT / "config" / "pricing.yaml"
    prompts_dir: Path = PROJECT_ROOT / "config" / "prompts"
    pipeline_version: str = "1"
    anthropic_api_key: SecretStr | None = None  # read from .env if present; exported for the SDK, never logged

    @property
    def db_path(self) -> Path:
        return self.data_dir / "app.db"

    @property
    def docs_dir(self) -> Path:
        return self.data_dir / "docs"


@lru_cache
def get_settings() -> Settings:
    import os

    s = Settings()
    if s.anthropic_api_key and s.anthropic_api_key.get_secret_value() and not os.environ.get("ANTHROPIC_API_KEY"):
        os.environ["ANTHROPIC_API_KEY"] = s.anthropic_api_key.get_secret_value()  # the SDK reads credentials from the environment
    return s
