"""Which figures and tables an answer's source line names (`source.references`).

A labelled chart, figure, diagram or table on a page the answer cites is named when the model cited it directly, or
when one of these holds even though the model cited a sentence or caption instead:
- the answer names its label ("... (Figure 3)");
- a cited quote lies inside its region (text inside a chart);
- the cited text is its caption ("Figure 1. Training error ...");
- every number in the cited quotes on that page appears in its data (the sentence restates what the chart shows).
"""

from __future__ import annotations

import re

from app.qa.numbers import extract_numbers
from app.storage import repo

LABELLED_TYPES = ("chart", "figure", "diagram", "table")
LABEL_RE = re.compile(r"\b(fig(?:ure)?s?\.?|tables?|charts?|exhibits?|diagrams?)\s*([0-9]+[a-z]?)\b", re.I)
_KIND = {"fig": "figure", "figure": "figure", "figures": "figure", "figs": "figure", "table": "table",
         "tables": "table", "chart": "chart", "charts": "chart", "exhibit": "exhibit", "exhibits": "exhibit",
         "diagram": "diagram", "diagrams": "diagram"}


def norm_label(text: str | None) -> str | None:
    m = LABEL_RE.search(text or "")
    if not m:
        return None
    kind = _KIND.get(m.group(1).lower().rstrip("."), m.group(1).lower())
    return f"{kind} {m.group(2).lower()}"


def labels_named(text: str | None) -> set[str]:
    out = set()
    for m in LABEL_RE.finditer(text or ""):
        kind = _KIND.get(m.group(1).lower().rstrip("."), m.group(1).lower())
        out.add(f"{kind} {m.group(2).lower()}")
    return out


def _inside(inner: list[float] | None, outer: list[float] | None, margin: float = 4.0) -> bool:
    if not inner or not outer:
        return False
    cx, cy = (inner[0] + inner[2]) / 2, (inner[1] + inner[3]) / 2
    return outer[0] - margin <= cx <= outer[2] + margin and outer[1] - margin <= cy <= outer[3] + margin


def _is_caption_of(ev: dict, label: str) -> bool:
    text = (ev.get("text") or ev.get("quote") or "").lstrip()
    m = LABEL_RE.match(text)
    return bool(m) and norm_label(m.group(0)) == norm_label(label)


def _meaningful(n) -> bool:
    return n.is_percent or not float(n.value).is_integer() or abs(n.value) >= 10


def _data_supports(visual: dict, cited: list[dict]) -> bool:
    nums = [n for ev in cited for n in extract_numbers(ev.get("quote") or ev.get("text") or "")]
    if not any(_meaningful(n) for n in nums):
        return False
    data = {round(n.value, 6) for n in extract_numbers(visual.get("text") or "", skip_refs=False)}
    return all(round(n.value, 6) in data for n in nums)


def source_references(doc_id: str, evidence: list[dict], answer: str | None) -> tuple[list[str], list[dict]]:
    """Labels for the source line, in order, and why each label not cited directly was added."""
    refs: list[str] = []
    for e in evidence:
        if e.get("label") and e["label"] not in refs:
            refs.append(e["label"])
    named = labels_named(answer)
    have = {norm_label(r) for r in refs}
    added: list[dict] = []
    pages = sorted({e["page"] for e in evidence if e.get("page")})
    for page in pages:
        cited = [e for e in evidence if e.get("page") == page]
        for v in repo.get_elements(doc_id, page):
            label = v.get("label")
            if v.get("element_type") not in LABELLED_TYPES or not label or norm_label(label) in have:
                continue
            why = None
            if norm_label(label) in named:
                why = "named_in_answer"
            elif any(_inside(e.get("bbox"), v.get("bbox")) for e in cited if e.get("element_id") != v["element_id"]):
                why = "quote_inside_region"
            elif any(_is_caption_of(e, label) for e in cited):
                why = "caption_cited"
            elif _data_supports(v, cited):
                why = "data_supports_answer"
            if why:
                refs.append(label)
                have.add(norm_label(label))
                added.append({"label": label, "page": page, "element_id": v["element_id"], "why": why})
    return refs, added
