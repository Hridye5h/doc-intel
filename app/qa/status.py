"""Final evidence status, abstention and ambiguity policy (§E.7, §E.8)."""

from __future__ import annotations

import re

from app.config import get_settings
from app.models.llm import ModelAnswer
from app.qa import numbers


def retrieval_gate(retr, analysis: dict) -> str | None:
    """Return an abstention reason when retrieval clearly found nothing relevant; otherwise None."""
    if not retr.chunks:
        return "no_content"
    if analysis.get("page_refs") or analysis.get("label_refs") or retr.direct_hits:
        return None
    s = get_settings()
    if retr.max_dense_cos < s.gate_dense_threshold and retr.term_coverage < s.gate_term_coverage and retr.bm25_top <= 0:
        return "no_relevant_content"
    return None


def gated_insufficient(retr, reason: str) -> dict:
    msg = ("The document has no extractable content." if reason == "no_content"
           else "Nothing in the document appears to address this question.")
    return {"answer": None, "evidence_status": "insufficient", "confidence": 0.9, "evidence_items": [],
            "missing_information": msg, "warnings": [f"abstained_{reason}"], "abstain_reason": reason,
            "source_pages": []}


def _ev_dict(ev, verified: bool, notes: list[str]) -> dict:
    d = ev.model_dump()
    d["table_cell"] = ev.table_cell.model_dump() if ev.table_cell else None
    d["verified"] = verified
    d["verification_notes"] = notes
    return d


def _strip_ungrounded(answer: str, ungrounded: list[str]) -> str:
    for raw in ungrounded:
        answer = answer.replace(raw, "[unverified]")
    return answer


def decide(ans: ModelAnswer | None, outcome, verification: dict, retr) -> dict:
    if ans is None:  # refused
        return {"answer": None, "evidence_status": "insufficient", "confidence": 0.0, "evidence_items": [],
                "missing_information": "The model declined to answer this question.", "warnings": ["model_refused"],
                "abstain_reason": "refused"}
    warnings: list[str] = []
    checks = {i.index: i for i in outcome.items}
    items = [_ev_dict(ev, checks[i].ok if i in checks else False, checks[i].notes if i in checks else [])
             for i, ev in enumerate(ans.evidence)]
    verified_items = [d for d in items if d["verified"]]
    status = ans.evidence_status
    answer = ans.answer
    confidence = max(0.0, min(1.0, float(ans.confidence)))

    # calculator override
    calc = outcome.calc_result
    if calc is not None and answer:
        computed = calc["result"]
        decimals = numbers.Num(raw=str(computed), value=computed, is_percent=False, scale=1).decimals
        stated = numbers.extract_numbers(answer)
        replaced = False
        for n in stated:
            if n.raw in outcome.ungrounded_numbers:
                answer = answer.replace(n.raw, calc["result_display"].replace(" ", "") if n.is_percent else
                                        numbers.format_number(computed, decimals), 1)
                replaced = True
        if replaced:
            warnings.append("calc_override")
            outcome.ungrounded_numbers = [u for u in outcome.ungrounded_numbers
                                          if u not in [n.raw for n in stated]]
        elif not any(abs(n.value - computed) <= 0.5 * 10 ** (-n.decimals) + 1e-9 for n in stated):
            answer = f"{answer} (computed: {calc['expression']} = {calc['result_display']})"
            warnings.append("calc_appended")
        if calc.get("unverified_operands"):
            warnings.append("unverified_operands")

    if not verification.get("passed"):
        warnings.append("verification_failed")
        if outcome.ungrounded_numbers and answer:
            answer = _strip_ungrounded(answer, outcome.ungrounded_numbers)
        if status == "sufficient":
            status = "partial" if verified_items else "insufficient"
        elif status == "partial" and not verified_items:
            status = "insufficient"
    if status in ("sufficient", "partial") and not verified_items:
        status = "insufficient"
    if status == "sufficient" and confidence < 0.4:
        status = "partial"
        warnings.append("low_confidence")
    if any(d["evidence_type"] in ("chart_value", "figure_region") and not d["quote"] for d in verified_items):
        warnings.append("approximate_visual_reading")

    amb = ans.ambiguity
    needs_clar = bool(amb.is_ambiguous and amb.clarifying_question and not answer)
    if needs_clar:
        status = "insufficient"
    assumptions = [amb.assumption] if amb.is_ambiguous and amb.assumption else []
    if amb.is_ambiguous and answer and not needs_clar:
        if assumptions and not re.search(r"\bassum", answer, re.I):
            answer = f"Assuming {assumptions[0].rstrip('.')}: {answer}"
        if status == "sufficient" and not assumptions:
            # several readings answered, none chosen: complete only once the reader picks one
            status = "partial"
            warnings.append("ambiguous_no_assumption")
    if status == "insufficient" and answer and not needs_clar and not re.search(r"\b(not|no|does not|doesn't|cannot)\b", answer, re.I):
        answer = None
    result = {
        "answer": answer,
        "evidence_status": status,
        "confidence": round(confidence, 3),
        "evidence_items": items if status != "insufficient" else items,  # closest evidence is still shown
        "missing_information": ans.missing_information,
        "calculation": calc,
        "needs_clarification": needs_clar,
        "clarifying_question": amb.clarifying_question if amb.is_ambiguous else None,
        "interpretations": amb.interpretations if amb.is_ambiguous else [],
        "assumptions": assumptions,
        "warnings": warnings,
        "abstain_reason": "model" if status == "insufficient" else None,
    }
    if any("ignore" in (d.get("quote") or "").lower() and "instruction" in (d.get("quote") or "").lower() for d in items):
        result["warnings"].append("SUSPICIOUS_DOCUMENT_TEXT")
    return result
