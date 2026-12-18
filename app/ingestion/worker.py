"""In-process background worker: a bounded job queue drained by a small pool of threads."""

from __future__ import annotations

import queue
import threading
import time

import structlog

from app.storage import repo

log = structlog.get_logger()


class IngestWorker:
    def __init__(self, concurrency: int = 2, max_queued: int = 20):
        self._q: queue.Queue[tuple[str, str] | None] = queue.Queue(maxsize=max_queued)
        self._threads: list[threading.Thread] = []
        self._concurrency = concurrency
        self._events: dict[str, threading.Event] = {}
        self.running = False

    def start(self) -> None:
        self.running = True
        for i in range(self._concurrency):
            t = threading.Thread(target=self._loop, name=f"ingest-{i}", daemon=True)
            t.start()
            self._threads.append(t)

    def stop(self) -> None:
        self.running = False
        for _ in self._threads:
            try:
                self._q.put_nowait(None)
            except queue.Full:
                pass

    def queue_size(self) -> int:
        return self._q.qsize()

    def submit(self, job_id: str, doc_id: str) -> threading.Event:
        """Enqueue a job. Raises queue.Full when the queue is at capacity."""
        ev = threading.Event()
        self._events[job_id] = ev
        self._q.put_nowait((job_id, doc_id))
        return ev

    def wait(self, job_id: str, timeout: float) -> bool:
        ev = self._events.get(job_id)
        return ev.wait(timeout) if ev else True

    def _loop(self) -> None:
        while self.running:
            item = self._q.get()
            if item is None:
                break
            job_id, doc_id = item
            try:
                from app.ingestion.pipeline import run_ingestion

                run_ingestion(job_id, doc_id)
            except Exception as exc:  # pipeline records its own failures; this is a last resort
                log.exception("ingest_crash", job_id=job_id, doc_id=doc_id, error=str(exc))
                repo.update_job(job_id, status="failed", error_code="INTERNAL_ERROR", error_message=str(exc),
                                finished_at=time.time())
                repo.update_document(doc_id, status="failed", error_code="INTERNAL_ERROR", error_message=str(exc))
            finally:
                ev = self._events.pop(job_id, None)
                if ev:
                    ev.set()
                self._q.task_done()


def recover_interrupted_jobs() -> int:
    """Jobs left `running`/`queued` by a previous process are marked failed (re-upload resumes via caches)."""
    stale = repo.jobs_with_status("running", "queued")
    for job in stale:
        repo.update_job(job["job_id"], status="failed", error_code="INTERRUPTED",
                        error_message="Server restarted during ingestion; upload again to resume.", finished_at=time.time())
        repo.update_document(job["doc_id"], status="failed", error_code="INTERRUPTED",
                             error_message="Server restarted during ingestion; upload again to resume.")
    return len(stale)
