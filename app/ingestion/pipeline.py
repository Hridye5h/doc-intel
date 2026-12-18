"""Ingestion orchestration (§D): per-page CPU pass → (optional) VLM enrichment → document passes → chunks → index.

PyMuPDF is not thread-safe, so every MuPDF call happens on the worker thread, page by page. Only network-bound
work (VLM enrichment) runs in parallel threads.
"""

from __future__ import annotations

import time
from collections import Counter
from dataclasses import dataclass, field

import pymupdf
import structlog

from app.config import get_settings
from app.errors import AppError
from app.ingestion import chunking, injection, layout, ocr, render, text_layer
from app.ingestion.validate import MUPDF_LOCK, open_pdf
from app.observability import metrics
from app.observability.timing import StageRecorder
from app.retrieval.index import build_index
from app.storage import files, repo

log = structlog.get_logger()


@dataclass
class PageWork:
    page: int
    label: str | None
    width: float
    height: float
    rotation: int
    kind: str = "digital"                 # digital | scanned | empty | failed
    blocks: list[dict] = field(default_factory=list)
    ocr_quality: str | None = None
    png_w: int = 0
    png_h: int = 0
    error: str | None = None
    median_size: float = 10.0
    boxes: list[list[float]] = field(default_factory=list)
    extras: dict = field(default_factory=dict)   # tables / figure regions / drawings (M4)
    enrichment: dict | None = None
    enrichment_status: str = "none"


def run_ingestion(job_id: str, doc_id: str) -> None:
    settings = get_settings()
    rec = StageRecorder("job", job_id)
    t0 = time.time()
    repo.update_job(job_id, status="running", stage="start", started_at=t0)
    repo.update_document(doc_id, status="running")
    doc_row = repo.get_document(doc_id)
    warnings: list[dict] = list(doc_row.get("warnings") or [])
    try:
        files.ensure_doc_dirs(doc_id)
        repo.reset_document_content(doc_id)
        data = files.original_pdf(doc_id).read_bytes()
        with rec.stage("open"), MUPDF_LOCK:
            pdf = open_pdf(data)
        pages: list[PageWork] = []
        try:
            for i in range(pdf.page_count):
                with MUPDF_LOCK:  # lock per page so uploads can validate in between
                    pw = _process_page_cpu(pdf, i, doc_id, rec, settings)
                pages.append(pw)
                repo.update_job(job_id, stage="pages", pages_done=i + 1)
            with MUPDF_LOCK:
                _detect_extras(pdf, pages, doc_id, rec)  # tables & figure regions
        finally:
            with MUPDF_LOCK:
                pdf.close()

        repo.update_job(job_id, stage="enrichment")
        _enrich(pages, doc_id, job_id, rec, warnings)

        repo.update_job(job_id, stage="assemble")
        with rec.stage("assemble"):
            elements, outline = _assemble(doc_id, pages, warnings)
        with rec.stage("chunking"):
            chunks = _build_chunks(doc_id, elements, pages)
        with rec.stage("persist"):
            repo.insert_elements(elements)
            repo.insert_chunks(chunks)
            for pw in pages:
                repo.upsert_page(doc_id, pw.page, page_label=pw.label, width_pt=pw.width, height_pt=pw.height,
                                 rotation=pw.rotation, kind=pw.kind, ocr_quality=pw.ocr_quality,
                                 enrichment_status=pw.enrichment_status,
                                 summary=(pw.enrichment or {}).get("page_summary"),
                                 page_type=(pw.enrichment or {}).get("page_type"),
                                 png_w=pw.png_w, png_h=pw.png_h, error=pw.error)
            _store_mentions(doc_id, elements)
        if not chunks:
            warnings.append({"code": "NO_EXTRACTABLE_CONTENT", "page": None,
                             "message": "No text or visual content could be extracted; every question will be answered as insufficient."})
        repo.update_job(job_id, stage="index")
        with rec.stage("index"):
            build_index(doc_id, chunks)

        for pw in pages:
            metrics.INGEST_PAGES.labels(kind=pw.kind).inc()
        stats = _stats(pages, elements, chunks)
        status = "ready_with_warnings" if warnings else "ready"
        rec.flush()
        repo.update_document(doc_id, status=status, ready_at=time.time(), warnings=warnings, stats=stats, outline=outline,
                             error_code=None, error_message=None)
        repo.update_job(job_id, status="done", stage="done", finished_at=time.time())
        log.info("ingest_done", doc_id=doc_id, pages=len(pages), chunks=len(chunks), status=status,
                 ms=round((time.time() - t0) * 1000))
    except AppError as exc:
        rec.flush()
        _fail(job_id, doc_id, exc.code, exc.message)
    except Exception as exc:
        log.exception("ingest_failed", doc_id=doc_id)
        rec.flush()
        _fail(job_id, doc_id, "INGESTION_FAILED", f"{type(exc).__name__}: {exc}")


def _fail(job_id: str, doc_id: str, code: str, message: str) -> None:
    repo.update_job(job_id, status="failed", error_code=code, error_message=message, finished_at=time.time())
    repo.update_document(doc_id, status="failed", error_code=code, error_message=message)


# ------------------------------------------------------------------ per-page CPU pass
def _process_page_cpu(pdf: pymupdf.Document, i: int, doc_id: str, rec: StageRecorder, settings) -> PageWork:
    n = i + 1
    page = pdf.load_page(i)
    try:
        label = page.get_label() or None
    except Exception:
        label = None
    pw = PageWork(page=n, label=label or str(n), width=round(page.rect.width, 2), height=round(page.rect.height, 2),
                  rotation=page.rotation)
    try:
        with rec.stage("render", page=n):
            png, pw.png_w, pw.png_h = render.render_page(page, settings.render_dpi, files.page_png(doc_id, n))
        with rec.stage("text_layer", page=n):
            tl = text_layer.extract_text_layer(page)
            pw.median_size = tl.median_size
            pw.kind = text_layer.classify_page(tl)
        if pw.kind == "scanned":
            if render.pixel_std(png) < 3.0:
                pw.kind = "empty"
                return pw
            with rec.stage("ocr", page=n):
                lines, conf = ocr.ocr_page(page, settings.ocr_dpi)
            pw.ocr_quality = "low" if (not lines or conf < 0.6) else "ok"
            for b in ocr.group_ocr_lines(lines):
                pw.blocks.append({"bbox": b["bbox"], "text": b["text"], "lines": b["lines"], "size": 0, "bold": False,
                                  "n_lines": len(b["lines"]), "source": "ocr", "confidence": round(b["confidence"], 3)})
            pw.extras["ocr_lines"] = lines
            pw.extras["ocr_conf"] = conf
        else:
            pw.blocks = [{"bbox": b.bbox, "text": b.text, "lines": b.lines, "size": b.size, "bold": b.bold,
                          "n_lines": b.n_lines, "source": "text_layer", "confidence": 1.0} for b in tl.blocks]
        with rec.stage("layout", page=n):
            pw.boxes = layout.boxed_regions(page) if pw.kind == "digital" else []
    except Exception as exc:
        log.warning("page_failed", doc_id=doc_id, page=n, error=str(exc))
        pw.kind, pw.error, pw.blocks = "failed", f"{type(exc).__name__}: {exc}", []
    return pw


def _detect_extras(pdf: pymupdf.Document, pages: list[PageWork], doc_id: str, rec: StageRecorder) -> None:
    """Tables and figure regions (§D.2 steps 6–7). Implemented in app.ingestion.tables / figures."""
    try:
        from app.ingestion import figures, tables
    except ImportError:
        return
    for pw in pages:
        if pw.kind in ("empty", "failed"):
            continue
        page = pdf.load_page(pw.page - 1)
        try:
            if pw.kind == "digital":
                with rec.stage("tables", page=pw.page):
                    pw.extras["tables"] = tables.extract_tables(page, pw.page)
            with rec.stage("figures", page=pw.page):
                pw.extras["regions"] = figures.detect_regions(page, pw)
        except Exception as exc:
            log.warning("extras_failed", doc_id=doc_id, page=pw.page, error=str(exc))


def _enrich(pages: list[PageWork], doc_id: str, job_id: str, rec: StageRecorder, warnings: list[dict]) -> None:
    try:
        from app.ingestion import enrich
    except ImportError:
        return
    enrich.enrich_pages(pages, doc_id, job_id, rec, warnings)


# ------------------------------------------------------------------ assembly
def _assemble(doc_id: str, pages: list[PageWork], warnings: list[dict]) -> tuple[list[dict], list[dict]]:
    short = doc_id[2:6]
    # header/footer repetition across pages
    hf_counts: Counter[str] = Counter()
    for pw in pages:
        seen = set()
        for b in pw.blocks:
            x0, y0, x1, y1 = b["bbox"]
            if y1 <= pw.height * layout.HEADER_ZONE + 2 or y0 >= pw.height * layout.FOOTER_ZONE - 2:
                key = layout.header_footer_key(b["text"])
                if key and key not in seen:
                    hf_counts[key] += 1
                    seen.add(key)
    n_pages = max(1, sum(1 for p in pages if p.kind in ("digital", "scanned")))
    repeating = {k for k, c in hf_counts.items() if c >= 2 and c >= 0.5 * n_pages}

    elements: list[dict] = []
    outline: list[dict] = []
    heading_stack: list[tuple[float, str]] = []
    try:
        from app.ingestion import assemble_extras
    except ImportError:
        assemble_extras = None

    for pw in pages:
        if pw.kind == "failed":
            warnings.append({"code": "PAGE_PROCESSING_FAILED", "page": pw.page, "message": pw.error or "unknown error"})
        if pw.ocr_quality == "low":
            warnings.append({"code": "OCR_LOW_CONFIDENCE", "page": pw.page,
                             "message": f"mean OCR confidence {pw.extras.get('ocr_conf', 0):.2f}; page image is used at query time"})
        seq = 0

        def new_id() -> str:
            nonlocal seq
            seq += 1
            return f"e_{short}_{pw.page:03d}_{seq:03d}"

        # remove text blocks covered by tables/figures (they become structured elements)
        covered = [t["bbox"] for t in pw.extras.get("tables", [])]
        blocks = [b for b in pw.blocks if not any(_mostly_inside(b["bbox"], c) for c in covered)]
        layout.classify_blocks(blocks, pw.width, pw.height, pw.median_size, pw.boxes)
        for b in blocks:
            if b["element_type"] in ("header", "footer") and layout.header_footer_key(b["text"]) not in repeating \
                    and not layout._NUM_ONLY.match(b["text"]):
                b["element_type"] = "paragraph"  # top/bottom text that does not repeat is content
        ordered = layout.order_blocks(blocks, pw.width, pw.height)
        page_elements: list[dict] = []
        for b in ordered:
            etype = b["element_type"]
            if b["source"] == "ocr" and etype == "paragraph":
                etype = "paragraph"
            if etype == "heading":
                size = b.get("size") or 0
                while heading_stack and heading_stack[-1][0] <= size:
                    heading_stack.pop()
                heading_stack.append((size, b["text"][:80]))
            el = {
                "element_id": new_id(), "doc_id": doc_id, "page": pw.page, "page_label": pw.label,
                "element_type": etype, "label": None, "title": None,
                "section_path": [h[1] for h in heading_stack] if etype != "heading" else [h[1] for h in heading_stack[:-1]],
                "bbox": b["bbox"], "regions": [{"page": pw.page, "bbox": b["bbox"]}],
                "text": b["text"], "content": {"lines": b.get("lines", [])}, "units": None,
                "source": b["source"], "bbox_source": "ocr" if b["source"] == "ocr" else "pdf_text",
                "confidence": b.get("confidence", 1.0), "table_group_id": None, "parent_id": None,
            }
            flags = injection.flags_for(b["text"], b.get("size"))
            if flags:
                el["flags"] = flags
                warnings.append({"code": "PROMPT_INJECTION_SUSPECTED", "page": pw.page,
                                 "message": "text that reads like instructions to an AI assistant"
                                            + (" (hidden: tiny font)" if "hidden_text" in flags else "")
                                            + "; it is treated as document content only"})
            page_elements.append(el)
        if assemble_extras is not None:
            page_elements.extend(assemble_extras.page_elements(doc_id, pw, new_id, heading_stack))
        elements.extend(page_elements)
        outline.append(_outline_entry(pw, page_elements))
    if assemble_extras is not None:
        assemble_extras.document_passes(doc_id, pages, elements)
    return elements, outline


def _mostly_inside(inner: list[float], outer: list[float]) -> bool:
    ix0, iy0, ix1, iy1 = inner
    ox0, oy0, ox1, oy1 = outer
    w = max(0.0, min(ix1, ox1) - max(ix0, ox0))
    h = max(0.0, min(iy1, oy1) - max(iy0, oy0))
    area = max(1e-6, (ix1 - ix0) * (iy1 - iy0))
    return (w * h) / area > 0.6


def _outline_entry(pw: PageWork, page_elements: list[dict]) -> dict:
    summary = (pw.enrichment or {}).get("page_summary")
    if not summary:
        heads = [e["text"] for e in page_elements if e["element_type"] == "heading"][:2]
        body = next((e["text"] for e in page_elements if e["element_type"] in ("paragraph", "list")), "")
        summary = "; ".join(heads) + (" — " if heads and body else "") + body[:140]
    labels = sorted({e["label"] for e in page_elements if e.get("label")})
    return {"page": pw.page, "page_label": pw.label, "kind": pw.kind, "summary": summary.strip() or "(no text)",
            "labels": labels}


def _build_chunks(doc_id: str, elements: list[dict], pages: list[PageWork]) -> list[dict]:
    chunks = chunking.build_text_chunks(doc_id, elements)
    try:
        from app.ingestion import assemble_extras
        chunks.extend(assemble_extras.extra_chunks(doc_id, elements, pages))
    except ImportError:
        pass
    return chunking.renumber(chunks, doc_id)


def _store_mentions(doc_id: str, elements: list[dict]) -> None:
    import re

    pat = re.compile(r"\b(Figure|Fig\.?|Table|Chart|Exhibit|Diagram)\s*(\d+[A-Za-z]?)", re.I)
    rows = []
    for e in elements:
        if e["element_type"] in ("paragraph", "list", "sidebar", "heading"):
            for m in pat.finditer(e["text"]):
                kind = m.group(1).lower()
                kind = "Figure" if kind.startswith("fig") else kind.capitalize()
                rows.append((doc_id, e["element_id"], f"{kind} {m.group(2)}", e["page"]))
    if rows:
        repo.insert_mentions(rows)


def _stats(pages: list[PageWork], elements: list[dict], chunks: list[dict]) -> dict:
    kinds = Counter(p.kind for p in pages)
    etypes = Counter(e["element_type"] for e in elements)
    return {
        "pages": {"digital": kinds.get("digital", 0), "scanned": kinds.get("scanned", 0), "empty": kinds.get("empty", 0),
                  "failed": kinds.get("failed", 0),
                  "enrichment_failed": sum(1 for p in pages if p.enrichment_status == "failed")},
        "elements": {"tables": etypes.get("table", 0),
                     "logical_tables": len({e.get("table_group_id") for e in elements if e.get("table_group_id")}),
                     "figures": etypes.get("figure", 0), "charts": etypes.get("chart", 0),
                     "diagrams": etypes.get("diagram", 0), "text_blocks": etypes.get("paragraph", 0) + etypes.get("list", 0),
                     "chunks": len(chunks)},
    }
