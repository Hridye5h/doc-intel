"""VLM page enrichment (§D.2 step 8), only for pages that need it.

A page is sent to the enrichment model when it has figure/drawing regions or tables, is scanned, or has a poor
text layer. Plain text pages get no call. Results are cached on (page PNG hash, model, prompt version), so
re-ingesting a document costs nothing. Calls run in a small thread pool; the per-model free-tier limiter in the
LLM facade caps the request rate.
"""

from __future__ import annotations

import hashlib
import json
from concurrent.futures import ThreadPoolExecutor

import structlog

from app.config import get_settings
from app.ingestion import render
from app.llm.base import CallLog
from app.llm.client import LLMError, LLMQuotaExhausted, get_llm, image_part, text_part
from app.models.llm import PageEnrichment
from app.storage import files, repo

log = structlog.get_logger()

PROMPT_VERSION = "enrich-v1"
MAX_PAGE_TEXT_CHARS = 12000          # ~3k tokens
POOL_SIZE = 4


def needs_enrichment(kind: str, n_regions: int, n_tables: int) -> bool:
    """Scanned pages, and pages with figure/drawing regions or tables. Plain text pages get no model call."""
    if kind in ("empty", "failed"):
        return False
    return kind == "scanned" or n_regions > 0 or n_tables > 0


def page_needs_enrichment(pw) -> bool:
    return needs_enrichment(pw.kind, len(pw.extras.get("regions") or []), len(pw.extras.get("tables") or []))


def cache_key(png: bytes, model: str, want_transcription: bool) -> str:
    h = hashlib.sha256(png).hexdigest()
    return f"{h}|{model}|{PROMPT_VERSION}|{int(want_transcription)}"


def _prompt() -> str:
    llm = get_llm()
    text = (get_settings().prompts_dir / "enrich_page.md").read_text(encoding="utf-8")
    return text.replace("{box_instruction}", llm.box_instruction)


def _content(pw, png: bytes, want_transcription: bool) -> list[dict]:
    llm = get_llm()
    regions = []
    for r in pw.extras.get("regions") or []:
        box = llm.pt_to_box(r["bbox"], pw.png_w, pw.png_h, pw.width, pw.height)
        cap = (r.get("caption") or {}).get("text")
        regions.append(f"- {r['region_id']}: box {box}" + (f", caption: {cap[:160]}" if cap else ""))
    for t in pw.extras.get("tables") or []:
        box = llm.pt_to_box(t["bbox"], pw.png_w, pw.png_h, pw.width, pw.height)
        regions.append(f"- table at box {box} ({t['n_rows']} rows x {t['n_cols']} columns, text extracted)")
    page_text = "\n".join(b["text"] for b in pw.blocks)[:MAX_PAGE_TEXT_CHARS]
    instr = ("Transcribe the page into `reading_order_text` as Markdown in reading order (the extracted text below "
             "comes from OCR and may contain errors)." if want_transcription else
             "Do not transcribe the page: set `reading_order_text` to null.")
    return [
        text_part(f'<page n="{pw.page}" kind="{pw.kind}">'),
        image_part(png, "high"),
        text_part("<candidate_regions>\n" + ("\n".join(regions) or "(none detected)") + "\n</candidate_regions>\n"
                  f"<extracted_text>\n{page_text or '(none)'}\n</extracted_text>\n</page>\n{instr}"),
    ]


ORIGIN_FIELDS = ("model", "input_tokens", "output_tokens", "thinking_tokens", "cost_usd")


def _enrich_one(pw, doc_id: str, job_id: str) -> tuple[str, dict | None, str | None]:
    s = get_settings()
    png_path = files.page_png(doc_id, pw.page)
    png, _, _ = render.image_for_claude(png_path, s.chart_page_long_edge)
    want_tx = pw.kind == "scanned"
    key = cache_key(png, s.enrich_model, want_tx)
    cached = repo.get_enrichment_cache(key)
    if cached:
        pw.enrichment_cached = True
        return "ok", cached, None
    calls = CallLog("job", job_id)  # one log per page: the cache entry records exactly the call that produced it
    try:
        out = get_llm().structured(model=s.enrich_model, purpose="enrich", system=[{"type": "text", "text": _prompt()}],
                                   content=_content(pw, png, want_tx), output_format=PageEnrichment,
                                   max_tokens=s.enrich_max_tokens, effort=s.enrich_effort, calls=calls)
    except LLMQuotaExhausted as exc:
        return "skipped_quota", None, str(exc)
    except LLMError as exc:
        return "failed", None, f"{exc.code}: {exc}"
    data = out.model_dump()
    rec = calls.calls[-1].as_dict() if calls.calls else {}
    # what this page cost to enrich uncached, so a later run served from the cache can still report it
    data["_origin"] = {**{k: rec.get(k) for k in ORIGIN_FIELDS}, "calls": len(calls.calls), "source": "recorded"}
    repo.put_enrichment_cache(key, data)
    return "ok", data, None


def enrich_pages(pages: list, doc_id: str, job_id: str, rec, warnings: list[dict]) -> None:
    todo = [pw for pw in pages if page_needs_enrichment(pw)]
    for pw in pages:
        if pw not in todo:
            pw.enrichment_status = "skipped" if pw.kind not in ("empty", "failed") else "none"
    if not todo:
        return
    with rec.stage("enrichment"), ThreadPoolExecutor(max_workers=POOL_SIZE) as pool:
        results = list(pool.map(lambda pw: _enrich_one(pw, doc_id, job_id), todo))
    skipped_quota = []
    for pw, (status, data, err) in zip(todo, results):
        pw.enrichment_status = status
        pw.enrichment = data
        if data is not None:
            files.enrichment_json(doc_id, pw.page).write_text(json.dumps(data, indent=1, ensure_ascii=False),
                                                              encoding="utf-8")
        if status == "failed":
            warnings.append({"code": "ENRICHMENT_FAILED", "page": pw.page,
                             "message": f"visual enrichment failed ({err}); the page is indexed from its text"})
        elif status == "skipped_quota":
            skipped_quota.append(pw.page)
    if skipped_quota:
        warnings.append({"code": "ENRICHMENT_SKIPPED_QUOTA", "page": None,
                         "message": f"daily model quota exhausted; pages {skipped_quota} were indexed from their text "
                                    "only. Re-upload after the quota resets to enrich them."})
    log.info("enrichment_done", doc_id=doc_id, sent=len(todo), ok=sum(1 for r in results if r[0] == "ok"),
             from_cache=sum(1 for pw in todo if getattr(pw, "enrichment_cached", False)))


def enrichment_summary(pages: list) -> dict:
    """Enrichment calls made now vs. what the same ingestion costs uncached (from each cache entry's origin)."""
    enriched = [pw for pw in pages if pw.enrichment_status == "ok" and pw.enrichment]
    cached = [pw for pw in enriched if getattr(pw, "enrichment_cached", False)]
    origins = [(pw.enrichment or {}).get("_origin") for pw in enriched]
    known = [o for o in origins if o and o.get("cost_usd") is not None]
    return {"pages_enriched": len(enriched), "served_from_cache": len(cached),
            "uncached_equivalent": {"calls": sum(o.get("calls") or 1 for o in known) + (len(origins) - len(known)),
                                    "cost_usd": round(sum(o["cost_usd"] for o in known), 6),
                                    "input_tokens": sum(o.get("input_tokens") or 0 for o in known),
                                    "output_tokens": sum((o.get("output_tokens") or 0) + (o.get("thinking_tokens") or 0)
                                                         for o in known),
                                    "pages_without_origin": len(origins) - len(known),
                                    "origin_sources": sorted({o.get("source", "?") for o in known})}}
