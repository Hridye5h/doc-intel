"""Number and unit normalisation: Western and Indian digit grouping, currency, %, accounting negatives, scale words."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from itertools import combinations, permutations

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
    num_start: int = field(default=-1, compare=False)   # span of the digits in the source text
    num_end: int = field(default=-1, compare=False)

    @property
    def canonical(self) -> float:
        return self.value * self.scale

    @property
    def decimals(self) -> int:
        digits = re.sub(r"[^\d.]", "", self.raw.split("%")[0])
        return len(digits.split(".")[1]) if "." in digits else 0


def parse_number_token(num: str) -> float:
    return float(num.replace(",", ""))


_JOINED_BEFORE = re.compile(r"[A-Za-z][-‐‑–_]$")          # Class-10, Model-110
_JOINED_AFTER = re.compile(r"[-‐‑–]?[A-Za-z_]")          # 12-month, 3x, 1st, 4_x
_YEAR_RANGE_BEFORE = re.compile(r"(?:19|20)\d\d[-‐‑–/]$")
_CURRENCY = re.compile(r"₹|Rs\.?|INR|USD|\$|€|£", re.I)


_MONTH = (r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|"
          r"Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?|JAN|FEB|MAR|APR|MAY|JUNE?|JULY?|AUG|SEPT?|OCT|NOV|DEC)")
_DATE = re.compile(
    rf"\b\d{{1,2}}(?:st|nd|rd|th)?[\s\-/.]+{_MONTH}\.?(?:,?[\s\-/]+\d{{2,4}})?\b"     # 31 March 2025, 31-Mar-25
    rf"|\b{_MONTH}\.?\s+\d{{1,2}}(?:st|nd|rd|th)?(?:,?\s+\d{{2,4}})?\b"                 # March 31, 2025
    r"|\b\d{1,2}[./\-]\d{1,2}[./\-]\d{2,4}\b"                                     # 31.03.2025, 31/03/2025
    r"|\b\d{4}-\d{2}-\d{2}\b"                                                    # 2025-03-31
    r"|\b(?:FY|CY)\s?\d{2,4}(?:\s?[-‐‑–/]\s?\d{2,4})?\b"                             # FY2024-25, FY24
    r"|\b[HQ][1-4](?:\s?FY\s?\d{2,4})?\b"                                          # H1, Q4 FY25
)


def date_spans(text: str) -> list[tuple[int, int]]:
    """Character spans of dates and periods: their numbers are labels, not amounts."""
    return [m.span() for m in _DATE.finditer(text or "")]


def _is_name_or_label(text: str, m: re.Match) -> bool:
    """A number that names something rather than measuring it: Class-10, Model-110, 12-month, a year."""
    before = text[max(0, m.start("num") - 5):m.start("num")]
    if _JOINED_BEFORE.search(before[-2:]) or _YEAR_RANGE_BEFORE.search(before):   # Class-10; FY2025-26
        return True
    if not m.group("pct") and not m.group("scale") and _JOINED_AFTER.match(text, m.end("num")):
        return True
    num = m.group("num")
    if (re.fullmatch(r"(19|20)\d\d", num) and not m.group("pct") and not m.group("scale")
            and not _CURRENCY.search(m.group(0))):
        return True
    return False


def extract_numbers(text: str, skip_refs: bool = True, skip_names: bool = False) -> list[Num]:
    out: list[Num] = []
    if not text:
        return out
    dates = date_spans(text) if skip_names else []
    for m in _NUM.finditer(text):
        if any(a <= m.start("num") and m.end("num") <= b for a, b in dates):
            continue
        before = text[max(0, m.start() - 12):m.start()]
        if skip_refs and _REF_BEFORE.search(before):
            continue
        if skip_names and _is_name_or_label(text, m):
            continue
        try:
            v = parse_number_token(m.group("num"))
        except ValueError:
            continue
        if (m.group("neg") and m.group("close")) or m.group("sign"):
            v = -v
        scale = SCALES.get((m.group("scale") or "").lower(), 1.0)
        out.append(Num(raw=m.group(0).strip(), value=v, is_percent=bool(m.group("pct")), scale=scale,
                       num_start=m.start("num"), num_end=m.end("num")))
    return out


def extract_amounts(text: str) -> list[Num]:
    """Numbers in an answer that state a quantity: whole tokens, without figure/table/page/note numbers, names
    (Class-10, Model-110, 12-month, conv3_x, FY25, Q4), years or dates (31 March 2025, 31/03/2025, FY2024-25)."""
    return extract_numbers(text, skip_refs=True, skip_names=True)


def _close(a: float, b: float, decimals: int) -> bool:
    if a == b:
        return True
    tol = max(0.5 * 10 ** (-decimals), abs(b) * 1e-9)
    return abs(a - b) <= tol + 1e-12


def number_in_text(num: Num, corpus: str, calc: dict | None = None) -> bool:
    """True if `num` (from an answer) is grounded in the corpus numbers or the calculator result (rounding-aware)."""
    candidates = extract_numbers(corpus, skip_refs=False)
    if calc:
        for k in ("result", "raw_result"):   # the unrounded result too: "11.34%" from 11.336
            if calc.get(k) is not None:
                candidates.append(Num(raw=str(calc[k]), value=float(calc[k]), is_percent=False, scale=1.0))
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


def derivable(num: Num, values: list[float], max_terms: int = 4, max_values: int = 12) -> bool:
    """True if `num` can be reproduced from cited values: a sum of up to `max_terms` of them (or of all), a
    difference, a percentage change or a share. Catches totals and other intermediate steps the model states."""
    vals = list(dict.fromkeys(v for v in values if v is not None))[:max_values]
    d = num.decimals

    def hit(v: float) -> bool:
        return _close(round(v, d), num.value, d) or _close(round(-v, d), num.value, d)

    for k in range(2, min(max_terms, len(vals)) + 1):
        if any(hit(sum(c)) for c in combinations(vals, k)):
            return True
    if len(vals) > max_terms and hit(sum(vals)):
        return True
    for a, b in permutations(vals, 2):
        if hit(a - b) or (b and (hit((a - b) / b * 100) or hit(a / b * 100))):
            return True
    return False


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
