"""Hybrid retrieval (§E.2): BM25 + dense, RRF fusion, optional rerank, label/page hits, page selection & expansion."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from app.config import get_settings
from app.retrieval import index as idx_mod
from app.retrieval.embed import embed_query
from app.retrieval.tokenize import content_terms
from app.storage import repo

RRF_K = 60


@dataclass
class Retrieval:
    ranked: list[tuple[str, float]]                  # chunk_id, fused score
    chunks: dict[str, dict]
    pages: list[int]                                 # selected pages, in priority order
    page_reasons: dict[int, list[str]] = field(default_factory=dict)
    max_dense_cos: float = 0.0
    bm25_top: float = 0.0
    term_coverage: float = 0.0
    direct_hits: list[str] = field(default_factory=list)


def _rrf(lists: list[list[tuple[str, float]]]) -> dict[str, float]:
    scores: dict[str, float] = {}
    for lst in lists:
        for rank, (cid, _s) in enumerate(lst):
            scores[cid] = scores.get(cid, 0.0) + 1.0 / (RRF_K + rank + 1)
    return scores


def retrieve(doc_id: str, question: str, sub_queries: list[str] | None = None, page_refs: list[int] | None = None,
             label_refs: list[str] | None = None, max_pages: int | None = None) -> Retrieval:
    s = get_settings()
    index = idx_mod.load_index(doc_id)
    chunks = {c["chunk_id"]: c for c in repo.get_chunks(doc_id)}
    queries = [question] + [q for q in (sub_queries or []) if q and q.strip() and q.strip() != question]
    per_query_scores: list[dict[str, float]] = []
    max_cos, bm_top = 0.0, 0.0
    for q in queries:
        dense = idx_mod.dense_search(index, embed_query(q), 30)
        lex = idx_mod.bm25_search(index, q, 30)
        if dense:
            max_cos = max(max_cos, dense[0][1])
        if lex:
            bm_top = max(bm_top, lex[0][1])
        per_query_scores.append(_rrf([dense, lex]))
    fused: dict[str, float] = {}
    for sc in per_query_scores:
        for cid, v in sc.items():
            fused[cid] = fused.get(cid, 0.0) + v
    ranked = sorted(fused.items(), key=lambda kv: -kv[1])

    if s.enable_reranker and ranked:
        ranked = _rerank(question, ranked[:30], chunks) + ranked[30:]

    # direct hits: labels ("Figure 3") and explicit pages
    direct: list[str] = []
    for lab in label_refs or []:
        for cid, ch in chunks.items():
            if ch.get("label") and ch["label"].lower() == lab.lower():
                direct.append(cid)
    page_reasons: dict[int, list[str]] = {}
    page_order: list[int] = []

    def add_page(p: int, reason: str) -> None:
        if p not in page_reasons:
            page_reasons[p] = []
            page_order.append(p)
        if reason not in page_reasons[p]:
            page_reasons[p].append(reason)

    for p in page_refs or []:
        add_page(p, "explicit_page_ref")
    for cid in direct:
        for p in chunks[cid]["pages"]:
            add_page(p, "label_ref")
    # make sure every sub-query contributes its best page
    for sc in per_query_scores[1:]:
        best = max(sc.items(), key=lambda kv: kv[1], default=None)
        if best:
            for p in chunks[best[0]]["pages"][:1]:
                add_page(p, "sub_query")
    for cid, _v in ranked:
        for p in chunks[cid]["pages"]:
            add_page(p, "retrieval")

    cap = max_pages or s.max_context_pages
    selected = page_order[:cap]
    terms = set(content_terms(question))
    top_text = " ".join(chunks[c]["embed_text"] for c, _ in ranked[:8]).lower()
    coverage = (sum(1 for t in terms if t in top_text) / len(terms)) if terms else 0.0
    return Retrieval(ranked=ranked, chunks=chunks, pages=selected, page_reasons={p: page_reasons[p] for p in selected},
                     max_dense_cos=round(max_cos, 4), bm25_top=round(bm_top, 4), term_coverage=round(coverage, 3),
                     direct_hits=direct)


def _rerank(question: str, ranked: list[tuple[str, float]], chunks: dict[str, dict]) -> list[tuple[str, float]]:
    from app.retrieval.embed import get_reranker

    docs = [chunks[c]["embed_text"] for c, _ in ranked]
    scores = list(get_reranker().rerank(question, docs))
    order = sorted(zip(ranked, scores), key=lambda x: -x[1])
    return [(c, float(sc)) for (c, _), sc in order]


_PAGE_REF = re.compile(r"\b(?:page|p\.|pg\.?)\s*(\d{1,4})\b|\bpp\.\s*(\d{1,4})\s*[-–]\s*(\d{1,4})", re.I)
_LABEL_REF = re.compile(r"\b(Figure|Fig\.?|Table|Chart|Exhibit|Diagram)\s*(\d+[A-Za-z]?)", re.I)


def parse_refs(question: str, page_labels: dict[str, int]) -> tuple[list[int], list[str]]:
    pages: list[int] = []
    for m in _PAGE_REF.finditer(question):
        if m.group(1):
            v = m.group(1)
            pages.append(page_labels.get(v, int(v)))
        else:
            a, b = int(m.group(2)), int(m.group(3))
            pages.extend(range(a, min(b, a + 6) + 1))
    labels = []
    for m in _LABEL_REF.finditer(question):
        kind = m.group(1).lower()
        kind = "Figure" if kind.startswith("fig") else kind.capitalize()
        labels.append(f"{kind} {m.group(2)}")
    return pages, labels
