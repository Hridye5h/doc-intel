"""Number and unit normalisation: Western and Indian digit grouping, currency, %, accounting negatives, scale words."""

from __future__ import annotations

import re
from dataclasses import dataclass

SCALES = {
    "thousand": 1e3, "thousands": 1e3, "k": 1e3, "'000": 1e3, "000s": 1e3,
    "lakh": 1e5, "lakhs": 1e5, "lac": 1e5, "lacs": 1e5,
    "million": 1e6, "millions": 1e6, "mn": 1e6, "m": 1e6,
    "crore": 1e7, "crores": 1e7, "cr": 1e7,
    "billion": 1e9, "billions": 1e9, "bn": 1e9, "b": 1e9,
}

_NUM = re.compile(
    r"(?<![A-Za-z0-9.])"                       # not part of a word/code like Q4, FY25, v1.2
    r"(?P<neg>\()?"
    r"(?P<sign>[-−–])?"
    r"(?:(?:₹|Rs\.?|INR|USD|US\$|\$|€|£)\s*)?"
    r"(?P<num>\d{1,3}(?:,\d{2,3})+(?:\.\d+)?|\d+(?:\.\d+)?|\.\d+)"
    r"(?P<close>\))?"
    r"\s*(?P<pct>%|per\s*cent|percent)?"
    r"(?:\s*(?P<scale>thousands?|lakhs?|lacs?|crores?|cr|millions?|mn|billions?|bn|k)\b)?",
    re.I,
)
_REF_BEFORE = re.compile(r"(figure|fig\.?|table|page|p\.|pp\.|section|chapter|note|exhibit|chart|diagram|appendix)\s*$", re.I)


@dataclass(frozen=True)
class Num:
    raw: str
    value: float
    is_percent: bool
    scale: float

    @property
    def canonical(self) -> float:
        return self.value * self.scale

    @property
    def decimals(self) -> int:
        digits = re.sub(r"[^\d.]", "", self.raw.split("%")[0])
        return len(digits.split(".")[1]) if "." in digits else 0


def parse_number_token(num: str) -> float:
    return float(num.replace(",", ""))


def extract_numbers(text: str, skip_refs: bool = True) -> list[Num]:
    out: list[Num] = []
    if not text:
        return out
    for m in _NUM.finditer(text):
        before = text[max(0, m.start() - 12):m.start()]
        if skip_refs and _REF_BEFORE.search(before):
            continue
        try:
            v = parse_number_token(m.group("num"))
        except ValueError:
            continue
        if (m.group("neg") and m.group("close")) or m.group("sign"):
            v = -v
        scale = SCALES.get((m.group("scale") or "").lower(), 1.0)
        out.append(Num(raw=m.group(0).strip(), value=v, is_percent=bool(m.group("pct")), scale=scale))
    return out


def _close(a: float, b: float, decimals: int) -> bool:
    if a == b:
        return True
    tol = max(0.5 * 10 ** (-decimals), abs(b) * 1e-9)
    return abs(a - b) <= tol + 1e-12


def number_in_text(num: Num, corpus: str, calc: dict | None = None) -> bool:
    """True if `num` (from an answer) is grounded in the corpus numbers or the calculator result (rounding-aware)."""
    candidates = extract_numbers(corpus, skip_refs=False)
    if calc and calc.get("result") is not None:
        candidates.append(Num(raw=str(calc["result"]), value=float(calc["result"]), is_percent=False, scale=1.0))
    d = num.decimals
    for c in candidates:
        if _close(round(c.value, d), num.value, d) or _close(c.value, num.value, d):
            return True
        if num.scale != 1.0 or c.scale != 1.0:
            if abs(c.canonical - num.canonical) <= max(1e-6, abs(num.canonical) * 0.005):
                return True
        if abs(abs(c.value) - abs(num.value)) < 1e-9:  # sign written differently ("fell by 1.5" vs "-1.5")
            return True
    # small integers (counts like "two", ranks, "1 of 3") are not worth failing on
    return abs(num.value) < 10 and float(num.value).is_integer() and not num.is_percent


def numbers_overlap(a: str, b: str) -> bool:
    nb = extract_numbers(b, skip_refs=False)
    for x in extract_numbers(a, skip_refs=False):
        if any(abs(x.value - y.value) < 1e-9 for y in nb):
            return True
    return False


def format_number(v: float, decimals: int) -> str:
    if decimals <= 0:
        return f"{round(v):,}"
    return f"{v:,.{decimals}f}"
