"""Download the local models into models_cache/ before first use.

    uv run python -m app.prefetch_models

Fetches the embedding model, and the reranker when ENABLE_RERANKER is on. Idempotent: files already cached are
not downloaded again. Prints a progress line while downloading and retries up to 3 times. How long the first
download takes depends on Hugging Face's speed (the embedding model is about 65 MB).
"""

from __future__ import annotations

import sys
import threading
import time
from collections.abc import Callable
from pathlib import Path

from app.config import get_settings
from app.retrieval.embed import CACHE_DIR

ATTEMPTS = 3
BACKOFF_S = (5.0, 15.0)


def _cache_bytes(path: Path) -> int:
    if not path.exists():
        return 0
    return sum(f.stat().st_size for f in path.rglob("*") if f.is_file())


def _load_embedding(name: str) -> None:
    from fastembed import TextEmbedding

    TextEmbedding(model_name=name, cache_dir=str(CACHE_DIR))


def _load_reranker(name: str) -> None:
    from fastembed.rerank.cross_encoder import TextCrossEncoder

    TextCrossEncoder(model_name=name, cache_dir=str(CACHE_DIR))


def fetch(label: str, name: str, loader: Callable[[str], None], out=sys.stdout,
          attempts: int = ATTEMPTS, sleep: Callable[[float], None] = time.sleep, tick_s: float = 5.0) -> bool:
    """Load `name` through `loader` (which downloads it if missing), with a progress line and retries."""
    before = _cache_bytes(CACHE_DIR)
    for attempt in range(1, attempts + 1):
        print(f"{label} {name}: fetching into {CACHE_DIR} (attempt {attempt}/{attempts})", file=out, flush=True)
        done = threading.Event()
        t0 = time.time()

        def progress() -> None:
            while not done.wait(tick_s):
                mb = (_cache_bytes(CACHE_DIR) - before) / 1e6
                print(f"  ... {mb:.1f} MB downloaded, {time.time() - t0:.0f} s", file=out, flush=True)

        ticker = threading.Thread(target=progress, daemon=True)
        ticker.start()
        try:
            loader(name)
        except Exception as exc:  # network errors, interrupted downloads
            done.set()
            print(f"  failed: {type(exc).__name__}: {exc}", file=out, flush=True)
            if attempt < attempts:
                wait = BACKOFF_S[min(attempt - 1, len(BACKOFF_S) - 1)]
                print(f"  retrying in {wait:.0f} s", file=out, flush=True)
                sleep(wait)
            continue
        done.set()
        added = (_cache_bytes(CACHE_DIR) - before) / 1e6
        state = "already cached" if added < 0.01 else f"downloaded {added:.1f} MB"
        print(f"  ok: {state} ({time.time() - t0:.1f} s)", file=out, flush=True)
        return True
    print(f"{label} {name}: giving up after {attempts} attempts. Check the connection to huggingface.co and "
          f"run this again; finished files are kept.", file=out, flush=True)
    return False


def main() -> int:
    s = get_settings()
    jobs = [("embedding model", s.embedding_model, _load_embedding)]
    if s.enable_reranker:
        jobs.append(("reranker", s.reranker_model, _load_reranker))
    ok = all(fetch(label, name, loader) for label, name, loader in jobs)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
