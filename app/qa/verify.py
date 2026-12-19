"""Deterministic grounding verification (§E.6) and the bounded repair policy."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from rapidfuzz import fuzz

from app.models.llm import ModelAnswer
from app.qa import numbers
from app.qa.calculator import CalcError, evaluate_calculation


@dataclass
class ItemCheck:
    index: int
    ok: bool
    notes: list[str] = field(default_factory=list)


@dataclass
class Outcome:
    items: list[ItemCheck]
    failures: dict[str, list[str]] = field(default_factory=dict)
    calc_result: dict | None = None
    ungrounded_numbers: list[str] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return not self.failures

    def fail(self, check: str, note: str) -> None:
        self.failures.setdefault(check, []).append(note)

    def failed_checks(self) -> list[str]:
        return sorted(self.failures)

    def summary(self) -> dict:
        return {"passed": self.passed, "failures": self.failures,
                "items": [{"index": i.index, "ok": i.ok, "notes": i.notes} for i in self.items],
                "calc": self.calc_result, "ungrounded_numbers": self.ungrounded_numbers}

    def feedback(self) -> str:
        lines = [f"- {check}: {note}" for check, notes in self.failures.items() for note in notes]
        return ("Your previous answer failed these grounding checks. Fix them: cite element IDs that are listed, copy quotes "
                "exactly, and only state numbers that appear in cited evidence or come from `calculation`.\n" + "\n".join(lines))

    def verified_indices(self) -> set[int]:
        return {i.index for i in self.items if i.ok}


_DASHES = dict.fromkeys(map(ord, "‐‑‒–—―−﹣－"), "-")
_TIMES = dict.fromkeys(map(ord, "×✕✖⨯"), "x")
_QUOTES = {ord("’"): "'", ord("‘"): "'", ord("“"): '"', ord("”"): '"'}


def _norm(s: str) -> str:
    """Normalise text before fuzzy quote matching: × and x, Unicode dashes and minus signs, quotes, line breaks
    and repeated whitespace; drop control and private-use characters (PDF bracket glyphs in table cells)."""
    s = (s or "").translate(_DASHES).translate(_TIMES).translate(_QUOTES)
    s = "".join(" " if ch in "\r\n\t\f\v\xa0" else ch for ch in s
                if not (ord(ch) < 32 and ch not in "\r\n\t\f\v") and not 0xE000 <= ord(ch) <= 0xF8FF)
    return " ".join(s.split()).lower()


def _element_text(el: dict) -> str:
    parts = [el.get("text") or "", el.get("label") or "", el.get("title") or ""]
    content = el.get("content") or {}
    for row in content.get("grid") or []:
        parts.append(" | ".join(c or "" for c in row))
    data = content.get("data") or {}
    for row in data.get("rows") or []:
        parts.append(" ".join(str(x) for x in row))
    g = content.get("diagram") or {}
    parts.extend(g.get("nodes", []))
    for e in g.get("edges", []):
        parts.append(f"{e.get('source')} {e.get('target')} {e.get('label') or ''}")
    for ln in content.get("lines") or []:
        parts.append(ln.get("text", ""))
    return "\n".join(parts)


def verify(ans: ModelAnswer, elements: dict[str, dict], doc_id: str) -> Outcome:
    out = Outcome(items=[])
    evidence_texts: list[str] = []
    cited_values: list[float] = []   # numbers in verified quotes and visual details (for derived values)
    for i, ev in enumerate(ans.evidence):
        chk = ItemCheck(index=i, ok=True)
        el = elements.get(ev.element_id)
        if el is None:
            chk.ok = False
            chk.notes.append("element_not_in_context")
            out.fail("element_exists", f"evidence {i}: element {ev.element_id} was not in the context")
            out.items.append(chk)
            continue
        full = _element_text(el)
        is_ocr = el.get("source") in ("ocr", "vlm")
        if ev.quote.strip():
            score = fuzz.partial_ratio(_norm(ev.quote), _norm(full)) if len(ev.quote) < len(full) * 2 + 20 else 0
            if score < (80 if is_ocr else 90):
                chk.ok = False
                chk.notes.append(f"quote_not_found({score:.0f})")
                out.fail("quote_grounding", f"evidence {i}: quote not found in {ev.element_id}")
        elif ev.evidence_type in ("chart_value", "figure_region", "diagram_relation"):
            if el["element_type"] not in ("figure", "chart", "diagram", "table") and not ev.visual_detail:
                chk.ok = False
                chk.notes.append("visual_evidence_without_visual_element")
                out.fail("visual_evidence", f"evidence {i}: visual evidence must cite a figure/chart/diagram element")
        elif not ev.visual_detail:
            chk.ok = False
            chk.notes.append("empty_evidence")
            out.fail("quote_grounding", f"evidence {i}: empty quote and no visual detail")
        if ev.table_cell is not None and el["element_type"] == "table":
            grid = (el.get("content") or {}).get("grid") or []
            r, c = ev.table_cell.row, ev.table_cell.col
            if not (0 <= r < len(grid) and 0 <= c < len(grid[r])):
                chk.ok = False
                chk.notes.append("cell_out_of_range")
                out.fail("table_cell", f"evidence {i}: cell ({r},{c}) does not exist in {ev.element_id}")
            elif ev.quote.strip():
                cell = grid[r][c] or ""
                if numbers.extract_numbers(ev.quote) and not numbers.numbers_overlap(ev.quote, cell):
                    chk.notes.append("cell_text_mismatch")
        out.items.append(chk)
        if chk.ok:
            evidence_texts.append(" ".join([ev.quote or "", ev.visual_detail or ""]))
            cited_values.extend(n.value for n in numbers.extract_numbers(
                " ".join([ev.quote or "", ev.visual_detail or ""]), skip_refs=False))
            if not ev.quote.strip():
                evidence_texts.append(full)  # visual reads are checked against extracted data if present

    # calculation
    allowed_numbers = list(evidence_texts)
    if ans.calculation is not None:
        try:
            res = evaluate_calculation(ans.calculation, ans.evidence, elements, out.verified_indices())
            out.calc_result = res
            allowed_numbers.append(str(res["result"]))
            allowed_numbers.append(res["result_display"])
            cited_values.extend(op["value"] for op in res.get("operands", []) if op.get("grounded"))
            for note in res.get("unverified_operands", []):
                out.fail("calc_operand", note)
        except CalcError as exc:
            out.fail("calculation", str(exc))

    # every amount in the answer must be grounded: in cited evidence, the calculator's result, or reproducible
    # from cited values (a total the model added up). Names and labels (Class-10, 12-month, FY25) are not amounts.
    if ans.answer and ans.evidence_status != "insufficient":
        corpus = "\n".join(allowed_numbers)
        for num in numbers.extract_amounts(ans.answer):
            if numbers.number_in_text(num, corpus, calc=out.calc_result) or numbers.derivable(num, cited_values):
                continue
            out.ungrounded_numbers.append(num.raw)
        if out.ungrounded_numbers:
            out.fail("numbers_grounded", f"numbers not found in evidence or calculation: {', '.join(out.ungrounded_numbers)}")

    if ans.evidence_status != "insufficient" and not any(i.ok for i in out.items):
        out.fail("has_evidence", "no verified evidence item supports the answer")
    return out


def next_action(outcome: Outcome, ans: ModelAnswer, pages: list[int], doc: dict, trace: dict, verification: dict, s):
    """Bounded policy: 1 repair, 1 extra-pages round, then optional escalation; returns None to stop."""
    rounds = trace["rounds"]
    did = [r.get("action") for r in rounds]
    want_pages = [p for p in (ans.additional_pages_needed or []) if p not in pages and 1 <= p <= (doc.get("page_count") or 0)]
    if (s.enable_extra_pages_round and ans.evidence_status != "sufficient" and want_pages and "more_pages" not in did and len(pages) < s.max_context_pages_total):
        rounds[-1]["action"] = "more_pages"
        return "more_pages", want_pages
    if not outcome.passed and "repair" not in did:
        rounds[-1]["action"] = "repair"
        return "repair", outcome.feedback()
    if not outcome.passed and s.escalate_on_failure and "escalate" not in did and not verification.get("escalated"):
        rounds[-1]["action"] = "escalate"
        return "escalate", None
    return None


_ = re  # keep import for future patterns
