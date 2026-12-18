"""Synchronous upload validation (§D.1). Raises AppError with a stable code on failure."""

from __future__ import annotations

import hashlib
import threading
from dataclasses import dataclass, field

import pymupdf

from app.config import get_settings
from app.errors import AppError

# PyMuPDF is not thread-safe: every MuPDF call in the process runs under this lock.
MUPDF_LOCK = threading.RLock()


@dataclass
class ValidatedPdf:
    data: bytes
    sha256: str
    page_count: int
    warnings: list[dict] = field(default_factory=list)


def open_pdf(data: bytes, password: str | None = None) -> pymupdf.Document:
    """Open PDF bytes, handling encryption. Used by validation and by the worker."""
    try:
        doc = pymupdf.open(stream=data, filetype="pdf")
    except Exception as exc:
        raise AppError("PDF_CORRUPT", f"The file could not be opened as a PDF ({type(exc).__name__}).", 422) from exc
    if doc.needs_pass:
        if password:
            if not doc.authenticate(password):
                raise AppError("PDF_PASSWORD_INVALID", "The supplied password does not open this PDF.", 422)
        elif not doc.authenticate(""):
            raise AppError("PDF_ENCRYPTED", "The PDF is password-protected. Supply the 'password' form field.", 422)
    return doc


def validate_pdf_bytes(data: bytes, password: str | None = None) -> ValidatedPdf:
    with MUPDF_LOCK:
        return _validate(data, password)


def _validate(data: bytes, password: str | None) -> ValidatedPdf:
    settings = get_settings()
    if not data:
        raise AppError("MISSING_FILE", "The uploaded file is empty.", 400)
    if len(data) > settings.max_file_mb * 1024 * 1024:
        raise AppError("FILE_TOO_LARGE", f"File exceeds {settings.max_file_mb} MB.", 413)
    if b"%PDF-" not in data[:1024]:
        raise AppError("UNSUPPORTED_MEDIA_TYPE", "The file is not a PDF (missing %PDF- header).", 415)

    doc = open_pdf(data, password)
    warnings: list[dict] = []
    try:
        if getattr(doc, "is_repaired", False):
            warnings.append({"code": "PDF_REPAIRED", "page": None,
                             "message": "The PDF structure was damaged and has been repaired; some content may be missing."})
        page_count = doc.page_count
        if page_count == 0:
            raise AppError("PDF_EMPTY", "The PDF has no pages.", 422)
        if page_count > settings.max_pages:
            raise AppError("TOO_MANY_PAGES", f"The PDF has {page_count} pages; the limit is {settings.max_pages}.", 413,
                           {"page_count": page_count, "max_pages": settings.max_pages})
        # A truncated file can open but fail on first page access.
        try:
            doc.load_page(0).get_text("text")
        except Exception as exc:
            raise AppError("PDF_CORRUPT", f"The PDF opened but its pages could not be read ({type(exc).__name__}).", 422) from exc
    finally:
        doc.close()
    return ValidatedPdf(data=data, sha256=hashlib.sha256(data).hexdigest(), page_count=page_count, warnings=warnings)
