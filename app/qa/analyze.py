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
    return {"question_types": types or ["text"], "sub_queries": [question], "needs_calculation": calc,
            "expected_answer_type": "number" if calc else "text", "entities": [], "periods": [],
            "possibly_ambiguous": False, "source": "regex"}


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
