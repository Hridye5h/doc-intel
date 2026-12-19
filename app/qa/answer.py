"""Question-answering orchestration (§E): analyse → retrieve → context → answer → verify → status → evidence → response."""

from __future__ import annotations

import hashlib
import time
from pathlib import Path

import structlog

from app.config import get_settings
from app.errors import AppError
from app.llm.client import CallLog, LLMError, LLMInvalidOutput, LLMRefused, LLMTruncated, get_llm
from app.models.llm import ModelAnswer
from app.observability import metrics
from app.observability.logging import new_id
from app.observability.timing import StageRecorder
from app.qa import context as ctx_mod
from app.qa.evidence import map_evidence
from app.retrieval import search
from app.storage import repo

from app.qa.references import source_references

log = structlog.get_logger()
VISUAL_TYPES = {"chart", "diagram", "image", "table", "scanned"}


def _prompt(name: str) -> str:
    return (get_settings().prompts_dir / name).read_text(encoding="utf-8")


def cache_key(doc_id: str, question: str, model: str | None = None) -> str:
    norm = " ".join(question.lower().split())
    s = get_settings()
    return hashlib.sha256(f"{doc_id}|{norm}|{s.pipeline_version}|{model or s.answer_model}".encode()).hexdigest()


def resolve_answer_model(requested: str | None) -> str:
    s = get_settings()
    if not requested:
        return s.answer_model
    from app.llm.cost import allowed_answer_models

    allowed = allowed_answer_models(s.llm_provider)
    if requested not in allowed:
        raise AppError("INVALID_OPTION", f"answer_model must be one of {allowed}.", 400, {"allowed": allowed})
    return requested


def answer_question(doc_id: str, question: str, options: dict | None = None) -> dict:
    s = get_settings()
    options = options or {}
    question = (question or "").strip()
    if not question:
        raise AppError("EMPTY_QUESTION", "The question is empty.", 400)
    if len(question) > s.max_question_chars:
        raise AppError("QUESTION_TOO_LONG", f"Questions are limited to {s.max_question_chars} characters.", 400)
    doc = repo.get_document(doc_id)
    if not doc:
        raise AppError("DOCUMENT_NOT_FOUND", f"No document with id {doc_id}.", 404)
    if doc["status"] in ("queued", "running"):
        raise AppError("DOCUMENT_NOT_READY", "The document is still being processed.", 409, {"status": doc["status"]})
    if doc["status"] == "failed":
        raise AppError("DOCUMENT_FAILED", "Ingestion failed for this document.", 409,
                       {"error_code": doc.get("error_code"), "message": doc.get("error_message")})

    answer_model = resolve_answer_model(options.get("answer_model"))
    key = cache_key(doc_id, question, answer_model)
    if options.get("use_cache", True):
        cached = repo.find_cached_query(key)
        if cached and cached["response"].get("evidence_status"):
            resp = dict(cached["response"])
            resp["cache"] = "hit"
            return resp

    query_id = new_id("q")
    rec = StageRecorder("query", query_id)
    calls = CallLog("query", query_id)
    deadline = time.time() + s.query_deadline_s
    trace: dict = {"rounds": [], "answer_model": answer_model}
    t0 = time.perf_counter()

    try:
        # 1. analysis
        with rec.stage("analyze"):
            analysis = _analyze(doc, question, calls)
        trace["analysis"] = analysis

        # 2. retrieval
        with rec.stage("retrieve"):
            cross = "cross_page" in analysis["question_types"] or len(analysis["sub_queries"]) > 1
            max_pages = options.get("max_pages") or (s.max_context_pages_cross if cross else s.max_context_pages)
            retr = search.retrieve(doc_id, question, analysis["sub_queries"], analysis["page_refs"], analysis["label_refs"],
                                   max_pages=max_pages)
        trace["retrieval"] = {"pages": retr.pages, "page_reasons": retr.page_reasons, "max_dense_cos": retr.max_dense_cos,
                              "bm25_top": retr.bm25_top, "term_coverage": retr.term_coverage,
                              "top_chunks": [{"chunk_id": c, "score": round(v, 5), "pages": retr.chunks[c]["pages"],
                                              "text": retr.chunks[c]["embed_text"][:160]} for c, v in retr.ranked[:10]]}

        from app.qa import status as status_mod

        gate = status_mod.retrieval_gate(retr, analysis)
        if gate is not None:
            result = status_mod.gated_insufficient(retr, gate)
            return _finish(doc, query_id, question, key, result, [], {}, retr, rec, calls, trace, t0, options)

        ranked_elements = [eid for c, _ in retr.ranked for eid in retr.chunks[c]["element_ids"]]
        visual_pages = set(retr.pages) if set(analysis["question_types"]) & VISUAL_TYPES else set()
        hints = _hints(analysis)
        system = [{"type": "text", "text": _prompt("answer_system.md")},
                  {"type": "text", "text": "<document_outline>\n" + ctx_mod.outline_text(doc) + "\n</document_outline>"}]

        pages = list(retr.pages)
        model = answer_model
        model_answer: ModelAnswer | None = None
        verification: dict = {"passed": False, "rounds": 0, "checks_failed": [], "escalated": False}
        feedback: str | None = None
        ctx = None
        attempts = 0
        max_tokens = s.answer_max_tokens
        while True:
            attempts += 1
            if time.time() > deadline:
                raise AppError("MODEL_TIMEOUT", "The query deadline was exceeded.", 504, {"query_id": query_id})
            with rec.stage("assemble"):
                ctx = ctx_mod.build_context(doc, pages, question, hints + (f"\n<verifier_feedback>\n{feedback}\n</verifier_feedback>" if feedback else ""),
                                            ranked_elements, visual_pages)
            flagged = sorted((eid, el.get("page")) for eid, el in ctx.elements.items()
                             if "possible_prompt_injection" in (el.get("flags") or []))
            if flagged:  # every flagged element that was in the context, for the trace
                trace["flagged_elements"] = [{"element_id": eid, "page": pg} for eid, pg in flagged]
            try:
                with rec.stage("llm_answer"):
                    model_answer = get_llm().structured(
                        model=model, purpose="answer" if attempts == 1 else "answer_retry", system=system,
                        content=ctx.content, output_format=ModelAnswer, max_tokens=max_tokens, effort=s.answer_effort,
                        calls=calls, cache_system=True, deadline=deadline)
            except LLMTruncated:
                if attempts >= 2:
                    raise AppError("MODEL_ERROR", "The model output was truncated twice.", 502, {"query_id": query_id})
                max_tokens *= 2
                continue
            except LLMRefused:
                model_answer = None
                verification["checks_failed"].append("refused")
                break
            except LLMInvalidOutput:
                if attempts >= 2:
                    raise AppError("MODEL_ERROR", "The model returned invalid output twice.", 502, {"query_id": query_id})
                feedback = "Your previous output did not match the required JSON schema. Return valid JSON only."
                continue
            except LLMError as exc:
                headers = {"Retry-After": str(int(exc.retry_after + 0.999))} if exc.retry_after else {}
                if exc.code == "QUOTA_EXHAUSTED" and exc.details.get("resets_at"):
                    import datetime as dt

                    secs = (dt.datetime.fromisoformat(exc.details["resets_at"]) - dt.datetime.now(dt.timezone.utc)).total_seconds()
                    headers = {"Retry-After": str(max(1, int(secs)))}
                raise AppError(exc.code, str(exc), exc.http_status, {"query_id": query_id, **exc.details},
                               headers=headers) from exc

            with rec.stage("verify"):
                from app.qa import verify as verify_mod

                outcome = verify_mod.verify(model_answer, ctx.elements, doc_id)
            trace["rounds"].append({"model": model, "pages": pages, "raw": model_answer.model_dump(),
                                    "context": {"images": [{"page": p, "w": w, "h": h,
                                                            "detail": "high" if p in visual_pages else "standard"}
                                                           for p, (w, h) in ctx.image_sizes.items()],
                                                "est_tokens": ctx.est_tokens, "elements": len(ctx.elements)},
                                    "llm_call": calls.calls[-1].as_dict() if calls.calls else None,
                                    "verification": outcome.summary()})
            verification["rounds"] = len(trace["rounds"])
            if outcome.passed:
                verification["passed"] = True
                verification["checks_failed"] = []
                break
            verification["checks_failed"] = outcome.failed_checks()
            nxt = verify_mod.next_action(outcome, model_answer, pages, doc, trace, verification, s)
            if nxt is None:
                break
            action, payload = nxt
            if action == "repair":
                feedback = payload
            elif action == "more_pages":
                pages = pages + [p for p in payload if p not in pages][: max(0, s.max_context_pages_total - len(pages))]
                feedback = None
            elif action == "escalate":
                model = s.escalation_model
                verification["escalated"] = True
                feedback = outcome.feedback()

        with rec.stage("status"):
            result = status_mod.decide(model_answer, outcome if model_answer else None, verification, retr)
        with rec.stage("map_evidence"):
            evidence = map_evidence(result.pop("evidence_items"), ctx.elements if ctx else {}, doc_id)
        return _finish(doc, query_id, question, key, result, evidence, verification, retr, rec, calls, trace, t0, options)

    except AppError as exc:
        _record_failed_query(doc_id, query_id, question, exc, trace, calls, rec, t0)
        raise


def _record_failed_query(doc_id, query_id, question, exc, trace, calls, rec, t0) -> None:
    """Keep the trace of a failed query so GET /v1/queries/{id} can explain it (e.g. a 504 after a timeout)."""
    try:
        total_ms = round((time.perf_counter() - t0) * 1000, 1)
        trace["error"] = {"code": exc.code, "message": exc.message, "http_status": exc.http_status}
        trace["timings"] = list(rec.timings)
        rec.flush()
        response = {"query_id": query_id, "doc_id": doc_id, "question": question,
                    "error": {"code": exc.code, "message": exc.message},
                    "usage": {"latency_ms": {"total": total_ms}, **calls.summary()}}
        repo.insert_query(query_id, doc_id, question, f"error:{query_id}", "error", response, trace, total_ms,
                          calls.cost_usd)
        exc.details.setdefault("query_id", query_id)
    except Exception:  # never mask the original error
        log.exception("failed_query_record_error", query_id=query_id)


def _hints(analysis: dict) -> str:
    parts = [f"Question types: {', '.join(analysis['question_types'])}."]
    if len(analysis["sub_queries"]) > 1:
        parts.append("Information needed: " + "; ".join(analysis["sub_queries"]) + ".")
    if analysis.get("needs_calculation"):
        parts.append("This question needs a calculation: fill `calculation`.")
    if analysis.get("possibly_ambiguous"):
        parts.append("The question does not say which metric or period it means. Follow the Ambiguity rules: "
                     "answer the most direct reading with a stated assumption, or give labelled interpretations "
                     "starting with the most direct one.")
    elif analysis.get("period_unspecified"):
        parts.append("The question names no period. If the document reports this for more than one period, "
                     "follow the Ambiguity rules (usually: assume the latest full period and say so).")
    return "<hints>" + " ".join(parts) + "</hints>"


def _analyze(doc: dict, question: str, calls: CallLog) -> dict:
    from app.qa.analyze import analyze

    return analyze(doc, question, calls)


def _finish(doc, query_id, question, key, result, evidence, verification, retr, rec, calls, trace, t0, options) -> dict:
    total_ms = round((time.perf_counter() - t0) * 1000, 1)
    pages = sorted({e["page"] for e in evidence if e.get("page")}) or result.get("source_pages", [])
    refs, added = source_references(doc["doc_id"], evidence, result.get("answer"))
    if added:
        trace["references_added"] = added
    display = ", ".join(f"Page {p}" for p in pages)
    if refs:
        display += ", " + ", ".join(refs)
    resp = {
        "query_id": query_id,
        "doc_id": doc["doc_id"],
        "question": question,
        "answer": result.get("answer"),
        "source": {"pages": pages, "references": refs, "display": display or None},
        "evidence": evidence,
        "evidence_status": result["evidence_status"],
        "confidence": result.get("confidence"),
        "needs_clarification": result.get("needs_clarification", False),
        "clarifying_question": result.get("clarifying_question"),
        "interpretations": result.get("interpretations", []),
        "assumptions": result.get("assumptions", []),
        "missing_information": result.get("missing_information"),
        "calculation": result.get("calculation"),
        "verification": verification or {"passed": False, "rounds": 0, "checks_failed": [], "escalated": False},
        "warnings": _warnings(result.get("warnings", []),
                              any(f["page"] in pages for f in trace.get("flagged_elements") or [])),
        "cache": "miss",
        "usage": {
            "answer_model": trace.get("answer_model"),
            "latency_ms": {"total": total_ms, **rec.totals()},
            **calls.summary(),
            "llm_calls": [{k: v for k, v in c.as_dict().items() if k in (
                "provider", "model", "purpose", "input_tokens", "cached_tokens", "cache_write_tokens", "output_tokens",
                "thinking_tokens", "image_input_tokens", "cost_usd", "billed_usd", "latency_ms", "attempts",
                "finish_reason", "error")}
                for c in calls.calls],
        },
    }
    if result["evidence_status"] == "insufficient":
        metrics.ABSTENTIONS.labels(reason=result.get("abstain_reason", "model")).inc()
    trace["timings"] = rec.timings
    rec.flush()
    repo.insert_query(query_id, doc["doc_id"], question, key, resp["evidence_status"], resp, trace, total_ms, calls.cost_usd)
    log.info("query_done", query_id=query_id, status=resp["evidence_status"], ms=total_ms, cost=calls.cost_usd)
    return resp


def _warnings(found: list[str], flagged_on_cited_page: bool) -> list[str]:
    """Warning codes for the response. SUSPICIOUS_DOCUMENT_TEXT when a page the answer cites contains text that reads
    like instructions to an AI assistant. (Every flagged element that was sent, cited page or not, is in the trace as
    `flagged_elements`; warning on all of them would mark most answers on a document with one such line.)"""
    out = list(dict.fromkeys(found))
    if flagged_on_cited_page and "SUSPICIOUS_DOCUMENT_TEXT" not in out:
        out.append("SUSPICIOUS_DOCUMENT_TEXT")
    return out


def format_text(resp: dict) -> str:
    ev_parts = []
    for e in resp["evidence"][:4]:
        if e.get("quote"):
            ev_parts.append(f"\"{e['quote']}\" (p.{e['page']})")
        elif e.get("text"):
            ev_parts.append(f"{e['text']} (p.{e['page']})")
    status = resp["evidence_status"].capitalize()
    lines = [f"Answer: {resp['answer'] or 'Not answerable from this document.'}"]
    src = resp["source"]["display"] or "—"
    lines.append(f"Source: {src}. Evidence: {'; '.join(ev_parts) or '—'}.")
    if resp.get("needs_clarification") and resp.get("clarifying_question"):
        lines.append(f"Clarification needed: {resp['clarifying_question']}")
    if resp.get("missing_information"):
        lines.append(f"Missing: {resp['missing_information']}")
    lines.append(f"Evidence status: {status}.")
    return "\n".join(lines)
