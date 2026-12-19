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


_DOWN = re.compile(r"\b(decreas\w*|declin\w*|fell|fall\w*|drop\w*|lower|down|loss\w*|reduc\w*|shrank|"
                   r"contract\w*|dip\w*)\b", re.I)
_UP = re.compile(r"\b(increas\w*|grew|grow\w*|rose|rise\w*|gain\w*|higher|up|improv\w*)\b", re.I)


def _states_result(n: numbers.Num, calc: dict, answer: str = "") -> bool:
    """Does the answer already state the calculator's result? A size written with matching wording counts:
    "a decrease of 7.14%" states -7.14%."""
    d = n.decimals
    near = answer[max(0, n.num_start - 40):n.num_end + 15] if n.num_start >= 0 else ""
    for v in (calc.get("result"), calc.get("raw_result")):
        if v is None:
            continue
        v = float(v)
        if abs(round(v, d) - n.value) <= 0.5 * 10 ** (-d) + 1e-9:
            return True
        if abs(round(abs(v), d) - abs(n.value)) <= 0.5 * 10 ** (-d) + 1e-9 and near:
            if (v < 0 and _DOWN.search(near)) or (v > 0 and n.value < 0 and _UP.search(near)):
                return True
    return False


def _calc_override(answer: str, calc: dict, ungrounded: list[str]) -> tuple[str, str | None, list[str]]:
    """Correct the model's arithmetic without rewriting its prose.

    Replace a number only when it is clearly the stated result of the calculation: the single ungrounded amount of
    the result's kind (a percentage for a % result), appearing once. Otherwise leave the text and append the result.
    Returns (answer, warning or None, numbers still ungrounded).
    """
    stated = numbers.extract_amounts(answer)
    if any(_states_result(n, calc, answer) for n in stated):
        return answer, None, ungrounded
    want_pct = (calc.get("result_unit") or "").strip().lower() in ("%", "percent")
    cands = [n for n in stated if n.raw in ungrounded and n.is_percent == want_pct]
    if len(cands) == 1 and answer.count(cands[0].raw) == 1:
        n = cands[0]
        res = float(calc["result"])
        digits = numbers.format_number(res, numbers.Num(raw=str(res), value=res, is_percent=False, scale=1).decimals)
        return answer[:n.num_start] + digits + answer[n.num_end:], "calc_override", [u for u in ungrounded if u != n.raw]
    return f"{answer} (computed: {calc['expression']} = {calc['result_display']})", "calc_appended", ungrounded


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

    # calculator override (the answer text is never otherwise edited)
    calc = outcome.calc_result
    if calc is not None and answer:
        answer, w, outcome.ungrounded_numbers = _calc_override(answer, calc, list(outcome.ungrounded_numbers))
        if w:
            warnings.append(w)
        if calc.get("unverified_operands"):
            warnings.append("unverified_operands")
        if (w == "calc_override" and not verification.get("passed") and not outcome.ungrounded_numbers
                and set(outcome.failures) == {"numbers_grounded"}):
            # the only failure was the model's arithmetic, now replaced by the calculator's result
            verification["passed"] = True
            verification["checks_failed"] = []

    if not verification.get("passed"):
        warnings.append("verification_failed")
        if outcome.ungrounded_numbers and answer:
            # left in the text as written; the reader is told which values could not be grounded
            warnings.append("UNGROUNDED_NUMBER: " + ", ".join(dict.fromkeys(outcome.ungrounded_numbers)))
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
