"""`stage()` context manager: times a pipeline stage, records it in SQLite and Prometheus."""

from __future__ import annotations

import time
from contextlib import contextmanager
from dataclasses import dataclass, field

import structlog

from app.observability import metrics

log = structlog.get_logger()


@dataclass
class StageRecorder:
    """Collects stage timings for one owner (a job or a query) and flushes them to the DB."""

    owner_type: str  # "job" | "query"
    owner_id: str
    timings: list[dict] = field(default_factory=list)

    @contextmanager
    def stage(self, name: str, page: int | None = None):
        pipeline = "ingest" if self.owner_type == "job" else "query"
        start = time.perf_counter()
        started_at = time.time()
        status, error_code = "ok", None
        try:
            yield
        except Exception as exc:  # recorded, then re-raised
            status = "error"
            error_code = getattr(exc, "code", type(exc).__name__)
            metrics.STAGE_FAILURES.labels(pipeline=pipeline, stage=name, error=str(error_code)).inc()
            raise
        finally:
            duration_ms = (time.perf_counter() - start) * 1000
            metrics.STAGE_DURATION.labels(pipeline=pipeline, stage=name).observe(duration_ms / 1000)
            self.timings.append({"stage": name, "page": page, "started_at": started_at,
                                 "duration_ms": round(duration_ms, 2), "status": status, "error_code": error_code})
            log.debug("stage", owner=self.owner_id, stage=name, page=page, duration_ms=round(duration_ms, 1), status=status)

    def totals(self) -> dict[str, float]:
        """Sum of durations per stage name (pages summed)."""
        out: dict[str, float] = {}
        for t in self.timings:
            out[t["stage"]] = round(out.get(t["stage"], 0.0) + t["duration_ms"], 1)
        return out

    def flush(self) -> None:
        from app.storage import repo

        repo.insert_stage_timings(self.owner_type, self.owner_id, self.timings)
        self.timings = []
