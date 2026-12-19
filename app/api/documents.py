"""Document endpoints (§F.1, §F.2)."""

from __future__ import annotations

import asyncio
import io
import queue
import time

import pymupdf
from fastapi import APIRouter, File, Form, Query, Request, UploadFile
from fastapi.responses import JSONResponse, Response

from app.config import get_settings
from app.errors import AppError
from app.ingestion.validate import MUPDF_LOCK, open_pdf, validate_pdf_bytes
from app.observability.logging import new_id
from app.retrieval.index import drop_cache
from app.storage import files, repo

router = APIRouter()


async def _read_limited(upload: UploadFile, limit: int) -> bytes:
    buf = io.BytesIO()
    while True:
        chunk = await upload.read(1024 * 1024)
        if not chunk:
            break
        buf.write(chunk)
        if buf.tell() > limit:
            raise AppError("FILE_TOO_LARGE", f"File exceeds {limit // (1024 * 1024)} MB.", 413)
    return buf.getvalue()


def _decrypt(data: bytes, password: str) -> bytes:
    with MUPDF_LOCK:
        doc = open_pdf(data, password)
        try:
            return doc.tobytes(encryption=pymupdf.PDF_ENCRYPT_NONE)
        finally:
            doc.close()


@router.post("/documents")
async def upload_document(request: Request, file: UploadFile | None = File(None), password: str | None = Form(None),
                          wait: bool = Query(False)):
    settings = get_settings()
    if file is None:
        raise AppError("MISSING_FILE", "Upload a PDF in the multipart field 'file'.", 400)
    data = await _read_limited(file, settings.max_file_mb * 1024 * 1024)
    validated = await asyncio.to_thread(validate_pdf_bytes, data, password)

    existing = repo.get_document_by_hash(validated.sha256)
    worker = request.app.state.worker
    if existing and existing["status"] in ("ready", "ready_with_warnings", "queued", "running"):
        body = _upload_body(existing, repo.latest_job(existing["doc_id"]), deduplicated=True)
        return JSONResponse(status_code=200, content=body)

    if existing:  # failed earlier: re-run under the same doc_id
        doc_id = existing["doc_id"]
        repo.update_document(doc_id, status="queued", error_code=None, error_message=None, warnings=validated.warnings)
    else:
        doc_id = "d_" + validated.sha256[:8]
        if repo.get_document(doc_id):  # extremely unlikely prefix collision
            doc_id = new_id("d")
        repo.create_document(doc_id, file.filename or "upload.pdf", validated.sha256, validated.page_count)
        repo.update_document(doc_id, warnings=validated.warnings)
    files.ensure_doc_dirs(doc_id)
    stored = await asyncio.to_thread(_decrypt, data, password) if password else data
    files.original_pdf(doc_id).write_bytes(stored)

    job_id = new_id("j")
    repo.create_job(job_id, doc_id, validated.page_count)
    try:
        worker.submit(job_id, doc_id)
    except queue.Full:
        repo.update_job(job_id, status="failed", error_code="QUEUE_FULL", finished_at=time.time())
        repo.update_document(doc_id, status="failed", error_code="QUEUE_FULL", error_message="Ingestion queue is full.")
        raise AppError("QUEUE_FULL", "The ingestion queue is full; retry later.", 503, headers={"Retry-After": "30"})

    if wait:
        await asyncio.to_thread(worker.wait, job_id, settings.ingest_wait_timeout_s)
    doc = repo.get_document(doc_id)
    status_code = 200 if wait and doc["status"] not in ("queued", "running") else 202
    return JSONResponse(status_code=status_code, content=_upload_body(doc, repo.latest_job(doc_id), deduplicated=False))


def _upload_body(doc: dict, job: dict | None, deduplicated: bool) -> dict:
    body = {
        "doc_id": doc["doc_id"],
        "job_id": job["job_id"] if job else None,
        "status": doc["status"],
        "deduplicated": deduplicated,
        "filename": doc["filename"],
        "sha256": doc["sha256"],
        "page_count": doc["page_count"],
        "links": {"self": f"/v1/documents/{doc['doc_id']}", "query": f"/v1/documents/{doc['doc_id']}/query"},
    }
    if doc["status"] == "failed":
        body["error"] = {"code": doc.get("error_code"), "message": doc.get("error_message")}
    return body


def _require_doc(doc_id: str) -> dict:
    doc = repo.get_document(doc_id)
    if not doc:
        raise AppError("DOCUMENT_NOT_FOUND", f"No document with id {doc_id}.", 404)
    return doc


@router.get("/documents")
async def list_documents():
    return {"documents": [{"doc_id": d["doc_id"], "filename": d["filename"], "status": d["status"],
                           "page_count": d["page_count"], "created_at": _iso(d["created_at"])}
                          for d in repo.list_documents()]}


@router.get("/documents/{doc_id}")
async def get_document(doc_id: str):
    doc = _require_doc(doc_id)
    job = repo.latest_job(doc_id)
    stats = doc.get("stats") or {}
    body = {
        "doc_id": doc_id,
        "filename": doc["filename"],
        "status": doc["status"],
        "progress": {"stage": job["stage"] if job else None, "pages_done": job["pages_done"] if job else 0,
                     "pages_total": job["pages_total"] if job else doc["page_count"]},
        "page_count": doc["page_count"],
        "pages": stats.get("pages", {}),
        "elements": stats.get("elements", {}),
        "warnings": doc.get("warnings", []),
        "processing": {
            "total_ms": round(((doc.get("ready_at") or time.time()) - (job["started_at"] or doc["created_at"])) * 1000)
            if job and job.get("started_at") and doc.get("ready_at") else None,
            "stages_ms": repo.stage_totals("job", job["job_id"]) if job else {},
            "failures": repo.stage_failures("job", job["job_id"]) if job else [],
            "llm": {**_llm_summary(job), **({"enrichment": stats["enrichment"]} if stats.get("enrichment") else {})},
        },
        "created_at": _iso(doc["created_at"]),
        "ready_at": _iso(doc.get("ready_at")),
    }
    if doc["status"] == "failed":
        body["error"] = {"code": doc.get("error_code"), "message": doc.get("error_message")}
    return body


@router.get("/documents/{doc_id}/pages/{page}/image")
async def page_image(doc_id: str, page: int, highlight: str | None = None):
    _require_doc(doc_id)
    path = files.page_png(doc_id, page)
    if not path.exists():
        raise AppError("PAGE_NOT_FOUND", f"Page {page} not found.", 404)
    if not highlight:
        return Response(path.read_bytes(), media_type="image/png")
    from app.qa.highlight import draw_evidence

    png = await asyncio.to_thread(draw_evidence, doc_id, page, highlight)
    return Response(png, media_type="image/png")


@router.get("/documents/{doc_id}/elements")
async def elements(doc_id: str, page: int | None = None, type: str | None = None):
    _require_doc(doc_id)
    return {"elements": repo.get_elements(doc_id, page=page, element_type=type)}


@router.delete("/documents/{doc_id}", status_code=204)
async def delete_document(doc_id: str):
    _require_doc(doc_id)
    repo.delete_document(doc_id)
    files.remove_doc(doc_id)
    drop_cache(doc_id)
    return Response(status_code=204)


def _iso(ts: float | None) -> str | None:
    if not ts:
        return None
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ts))


def _llm_summary(job: dict | None) -> dict:
    t = repo.llm_totals("job", job["job_id"]) if job else {"calls": 0}
    t["llm_call_count"] = t.get("calls", 0)
    t["billing_tier"] = "free" if get_settings().llm_provider == "gemini" else "paid"
    return t
