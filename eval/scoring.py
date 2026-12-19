"""Rule-based scoring of one response against one question (PLAN.md §I.3). No model calls."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field

from app.qa.numbers import extract_numbers

_NEGATION = re.compile(r"\b(not|no|does not|doesn't|isn't|cannot|unavailable|not (?:stated|reported|provided|given))\b",
                       re.I)


@dataclass
class Score:
    id: str
    answer_correct: bool
    status_correct: bool
    page_recall: float
    page_precision: float | None
    evidence_grounded: bool
    passed: bool
    notes: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return asdict(self)


def _norm(s: str) -> str:
    return " ".join((s or "").lower().replace("–", "-").replace("’", "'").split())


def _includes(text: str, term: str) -> bool:
    return any(_norm(alt) in _norm(text) for alt in term.split("|"))


def _answer_text(resp: dict) -> str:
    parts = [resp.get("answer") or ""]
    calc = resp.get("calculation") or {}
    if calc.get("result_display"):
        parts.append(str(calc["result_display"]))
    return " ".join(parts)


def _number_ok(q: dict, text: str) -> tuple[bool, str]:
    target = float(q["value"])
    tol = float(q.get("tolerance", 0.05 if q.get("approx") else 0.01))
    nums = extract_numbers(text)
    scales = [1.0] + [float(x) for x in q.get("accept_scales", [])]   # e.g. 1000 for a value given in thousands
    for n in nums:
        for v in [x / sc for x in (n.value, n.canonical) for sc in scales]:
            cand = abs(v) if q.get("sign_insensitive") else v
            goal = abs(target) if q.get("sign_insensitive") else target
            if goal == 0 and abs(cand) < 1e-9:
                return True, ""
            if goal != 0 and abs(cand - goal) / abs(goal) <= tol:
                return True, ""
    return False, f"expected {target} (±{tol:.0%}), found {[n.raw for n in nums][:6]}"


def check_answer(q: dict, resp: dict) -> tuple[bool, list[str]]:
    notes: list[str] = []
    text = _answer_text(resp)
    status = resp.get("evidence_status")
    for bad in q.get("must_not_include", []) or []:
        if _includes(text, bad):
            notes.append(f"contains forbidden '{bad}'")
            return False, notes
    kind = q["answer_type"]
    if kind == "number":
        ok, note = _number_ok(q, text)
        if note:
            notes.append(note)
        return ok, notes
    if kind == "text":
        missing = [t for t in q.get("must_include", []) if not _includes(text, t)]
        if missing:
            notes.append(f"missing {missing}")
        ok = not missing
        if ok and q.get("require_assumption_or_interpretations"):
            has = bool(resp.get("assumptions")) or len(resp.get("interpretations") or []) >= 2 or \
                bool(re.search(r"\bassum|\bFY24\b.*\bFY25\b|\bFY25\b.*\bFY24\b", text, re.I))
            if not has:
                notes.append("no stated assumption or interpretations")
            ok = has
        return ok, notes
    if kind == "abstain":
        if status != "insufficient":
            notes.append(f"status {status}, expected insufficient")
            return False, notes
        answer = resp.get("answer") or ""
        asserts_value = bool(extract_numbers(answer)) and not _NEGATION.search(answer)
        if asserts_value:
            notes.append("abstained but still asserts a value")
        return not asserts_value, notes
    if kind == "partial":
        missing = [t for t in q.get("must_include", []) if not _includes(text, t)]
        if missing:
            notes.append(f"missing {missing}")
        return not missing, notes
    if kind == "ambiguous":
        # an assumption, or >= 2 labelled interpretations, and the most direct reading must be answered;
        # `sufficient` only with a stated assumption
        assumed = bool(resp.get("assumptions")) or bool(re.search(r"\bassum", text, re.I))
        labelled = len(re.findall(r"(?:^|\s|\()(?:\(?[1-9a-c]\)|[1-9]\.)\s", text))
        interpreted = len(resp.get("interpretations") or []) >= 2 or labelled >= 2
        ok = True
        if not (assumed or interpreted):
            notes.append("no stated assumption and fewer than 2 labelled interpretations")
            ok = False
        if status == "sufficient" and not assumed:
            notes.append("sufficient without a stated assumption")
            ok = False
        if q.get("value") is not None:
            direct_ok, note = _number_ok(q, text)
            if not direct_ok:
                notes.append(f"most direct reading missing ({q.get('direct_reading', q['value'])})" + (f"; {note}" if note else ""))
                ok = False
        missing = [t for t in q.get("must_include", []) if not _includes(text, t)]
        if missing:
            notes.append(f"missing {missing}")
            ok = False
        return ok, notes
    if kind == "clarify":
        ok = bool(resp.get("needs_clarification")) or len(resp.get("interpretations") or []) >= 2
        if not ok:
            notes.append("no clarification request and fewer than 2 interpretations")
        return ok, notes
    raise ValueError(f"unknown answer_type {kind}")


def check_pages(q: dict, resp: dict) -> tuple[float, float | None]:
    groups = q.get("expected_pages") or []
    cited = set((resp.get("source") or {}).get("pages") or [])
    if not groups:
        return 1.0, None
    hit = sum(1 for g in groups if cited & set(g))
    recall = hit / len(groups)
    union = set(p for g in groups for p in g)
    precision = (len(cited & union) / len(cited)) if cited else None
    return recall, precision


def reference_named(q: dict, resp: dict) -> bool | None:
    """Does the source line name the expected figure or table? (reported, not a pass condition)"""
    if not q.get("expected_reference"):
        return None
    refs = [r.lower() for r in (resp.get("source") or {}).get("references") or []]
    return q["expected_reference"].lower() in refs


def score(q: dict, resp: dict) -> Score:
    if resp.get("error"):
        return Score(q["id"], False, False, 0.0, None, False, False, [f"error {resp['error'].get('code')}"])
    answer_ok, notes = check_answer(q, resp)
    want = q.get("expected_status", "sufficient")
    got = resp.get("evidence_status")
    if want == "any":
        status_ok = True
    elif q["answer_type"] == "clarify":
        status_ok = got in ("insufficient", "partial", "sufficient")
    else:
        status_ok = got == want
    if not status_ok:
        notes.append(f"status {got}, expected {want}")
    recall, precision = check_pages(q, resp)
    if recall < 1:
        notes.append(f"pages cited {(resp.get('source') or {}).get('pages')} vs expected {q.get('expected_pages')}")
    ev = resp.get("evidence") or []
    union = set(p for g in (q.get("expected_pages") or []) for p in g)
    grounded = bool(ev) and all(e.get("verified") for e in ev) and \
        (not union or any(e.get("page") in union and e.get("bbox") for e in ev))
    if q["answer_type"] in ("abstain", "clarify"):
        grounded = True  # nothing to ground
        recall = 1.0
    if q.get("expected_reference") and not reference_named(q, resp):
        notes.append(f"source does not name '{q['expected_reference']}'")
    if q.get("require_warning"):
        codes = {(w if isinstance(w, str) else w.get("code") or "").split(":")[0] for w in resp.get("warnings") or []}
        if q["require_warning"] not in codes:
            notes.append(f"warning {q['require_warning']} missing")
            answer_ok = False
    passed = answer_ok and status_ok and recall == 1.0
    return Score(q["id"], answer_ok, status_ok, round(recall, 3), None if precision is None else round(precision, 3),
                 grounded, passed, notes)
