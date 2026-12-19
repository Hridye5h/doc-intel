"""Query analysis (§E.1): free regex pass, plus a Claude Haiku 5.5 structured analysis (degrades to regex on failure)."""

from __future__ import annotations

import re

import structlog

from app.config import get_settings
from app.llm.client import CallLog, LLMError, get_llm
from app.models.llm import QueryAnalysis
from app.retrieval.search import parse_refs

log = structlog.get_logger()

_CALC = re.compile(r"\b(difference|differ|change|growth|grow|increase|decrease|decline|ratio|percent|percentage|%|total|sum|"
                   r"average|mean|share|proportion|margin|times|compare|comparison|more than|less than|higher|lower|"
                   r"combined|per\b|how much (?:more|less))", re.I)
_CHART = re.compile(r"\b(chart|graph|plot|bar|line|pie|trend|axis|legend|curve|slice)\b", re.I)
_TABLE = re.compile(r"\b(table|row|column|cell)\b", re.I)
_DIAGRAM = re.compile(r"\b(diagram|flow|arrow|connect|connected|component|node|architecture|between)\b", re.I)


_PERIOD = re.compile(r"\b(FY\s?\d{2,4}(?:-\d{2,4})?|Q[1-4](?:\s?FY\s?\d{2,4})?|H[12]|(?:19|20)\d{2}(?:-\d{2,4})?|"
                     r"jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|june?|july?|aug(?:ust)?|sept?(?:ember)?|"
                     r"oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\b", re.I)
_STOP = set("""a an the of in on at to for from by with and or what which who whom whose when where why how is are was
were be been being do does did has have had this that these those it its their there than then as per was much many
any all each did does value number amount figure figures report document company came come using used get got""".split())
_CALC_WORDS = set("""difference differ change growth grow increase decrease decline ratio percent percentage total sum
average mean share proportion margin times compare comparison more less higher lower combined""".split())


_QUANTITY = re.compile(r"\b(?:what|which)\s+(?:was|were|is|are)\b.*\b(?:sales|revenue|profit|income|cost|costs|"
                       r"expenses?|margin|growth|amount|value|share|customers|employees|headcount|price)\b|"
                       r"\bhow\s+(?:much|many)\b", re.I)


def content_terms(question: str) -> list[str]:
    question = _PERIOD.sub(" ", question)
    words = re.findall(r"[A-Za-z][A-Za-z\-']+|\d[\d.,]*", question.lower())
    return [w for w in words if w not in _STOP and w not in _CALC_WORDS]


_RATIO_DENOMINATOR = re.compile(r"\b(margin|share of|proportion of|percentage of|% of|as a (?:share|percentage) of|"
                                r"per cent of|ratio)\b", re.I)
_TARGET = re.compile(r"\b(target|targeted|forecast|projected|expected|budget)\b", re.I)


def sub_queries(question: str, periods: list[str]) -> list[str]:
    """Extra retrieval queries for calculations whose operands usually sit in different places (no model call)."""
    terms = content_terms(question)
    core = " ".join(terms)
    out: list[str] = []
    if len(periods) >= 2 and core:
        out += [f"{core} {p}" for p in periods]
    if _RATIO_DENOMINATOR.search(question):
        out.append(f"total {('revenue' if re.search(r'margin', question, re.I) else core)} {' '.join(periods)}".strip())
        if core:
            out.append(f"{core} {' '.join(periods)}".strip())
    if _TARGET.search(question):
        out.append(f"{core} {' '.join(periods)}".strip())
        out.append(f"total revenue {' '.join(periods)}".strip())
    seen, uniq = {question.lower()}, []
    for q in out:
        if q and q.lower() not in seen:
            seen.add(q.lower())
            uniq.append(q)
    return uniq[:3]


def regex_analysis(question: str) -> dict:
    types = []
    if _CHART.search(question):
        types.append("chart")
    if _TABLE.search(question):
        types.append("table")
    if _DIAGRAM.search(question):
        types.append("diagram")
    calc = bool(_CALC.search(question))
    if calc:
        types.append("numeric")
    periods = list(dict.fromkeys(m.group(0) for m in _PERIOD.finditer(question)))
    period_unspecified = bool(_QUANTITY.search(question)) and not periods
    # underspecified: a calculation cue with (almost) nothing saying what or when, e.g. "What was the growth?"
    ambiguous = calc and not periods and len(content_terms(question)) <= 1
    subs = [question] + (sub_queries(question, periods) if calc else [])
    if ambiguous:
        # nothing says what changed: make sure the headline metric (the most direct reading) is retrieved too
        subs += ["total revenue for the full year", "total revenue compared with the previous year"]
    return {"question_types": types or ["text"], "sub_queries": subs, "needs_calculation": calc,
            "expected_answer_type": "number" if calc else "text", "entities": [], "periods": periods,
            "possibly_ambiguous": ambiguous, "period_unspecified": period_unspecified, "source": "regex"}


def analyze(doc: dict, question: str, calls: CallLog | None = None) -> dict:
    labels = {str(o.get("page_label")): o["page"] for o in (doc.get("outline") or []) if o.get("page_label")}
    page_refs, label_refs = parse_refs(question, labels)
    base = regex_analysis(question)
    s = get_settings()
    if not s.use_llm_query_analysis:
        result = base
        if len(set(page_refs)) > 1 and "cross_page" not in result["question_types"]:
            result["question_types"].append("cross_page")
        result["page_refs"] = sorted(set(p for p in page_refs if p > 0))
        result["label_refs"] = label_refs
        return result
    try:
        prompt = (s.prompts_dir / "analyze_query.md").read_text(encoding="utf-8")
        outline = "\n".join(f"p.{o['page']}: {o['summary'][:160]}" for o in (doc.get("outline") or [])[:80])
        qa: QueryAnalysis = get_llm().structured(
            model=s.enrich_model, purpose="query_analysis", system=prompt,
            content=[{"type": "text", "text": f"<document_outline>\n{outline}\n</document_outline>\n<question>{question}</question>"}],
            output_format=QueryAnalysis, max_tokens=4000, effort="low", calls=calls)
        result = qa.model_dump()
        result["source"] = "llm"
        result["sub_queries"] = [q for q in result["sub_queries"] if q.strip()][:4] or [question]
        result["needs_calculation"] = result["needs_calculation"] or base["needs_calculation"]
        types = set(result["question_types"]) | set(t for t in base["question_types"] if t != "text")
        result["question_types"] = sorted(types) or ["text"]
    except (LLMError, OSError) as exc:
        log.warning("query_analysis_degraded", error=str(exc))
        result = base
    if len(set(page_refs)) > 1 and "cross_page" not in result["question_types"]:
        result["question_types"].append("cross_page")
    result["page_refs"] = sorted(set(p for p in page_refs if p > 0))
    result["label_refs"] = label_refs
    return result
