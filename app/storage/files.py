"""Filesystem layout under data/docs/{doc_id}/."""

from __future__ import annotations

import shutil
from pathlib import Path

from app.config import get_settings


def doc_dir(doc_id: str) -> Path:
    return get_settings().docs_dir / doc_id


def original_pdf(doc_id: str) -> Path:
    return doc_dir(doc_id) / "original.pdf"


def page_png(doc_id: str, page: int) -> Path:
    return doc_dir(doc_id) / "pages" / f"{page}.png"


def figure_png(doc_id: str, element_id: str) -> Path:
    return doc_dir(doc_id) / "figures" / f"{element_id}.png"


def enrichment_json(doc_id: str, page: int) -> Path:
    return doc_dir(doc_id) / "enrichment" / f"{page}.json"


def index_dir(doc_id: str) -> Path:
    return doc_dir(doc_id) / "index"


def ensure_doc_dirs(doc_id: str) -> None:
    for sub in ("pages", "figures", "enrichment", "index"):
        (doc_dir(doc_id) / sub).mkdir(parents=True, exist_ok=True)


def remove_doc(doc_id: str) -> None:
    shutil.rmtree(doc_dir(doc_id), ignore_errors=True)


def disk_free_mb() -> int:
    d = get_settings().data_dir
    d.mkdir(parents=True, exist_ok=True)
    return int(shutil.disk_usage(d).free / (1024 * 1024))
