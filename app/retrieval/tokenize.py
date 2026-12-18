"""BM25 tokenizer that keeps numbers, decimals and codes intact (12.5, 2,450, Q2, FY23)."""

from __future__ import annotations

import re

_TOKEN = re.compile(r"[a-z]+[0-9]+[a-z0-9]*|[0-9]+(?:[.,][0-9]+)*%?|[a-z]+", re.I)
STOP = {
    "the", "a", "an", "of", "in", "on", "for", "to", "and", "or", "is", "are", "was", "were", "be", "by", "with",
    "as", "at", "from", "that", "this", "it", "its", "what", "which", "who", "whom", "how", "when", "where", "why",
    "did", "does", "do", "has", "have", "had", "there", "their", "they", "than", "then", "into", "about", "per",
    "much", "many", "any", "all", "can", "could", "would", "should", "will", "according", "document", "report",
}


def _norm_number(tok: str) -> str:
    if re.fullmatch(r"[0-9]+(?:,[0-9]+)+(?:\.[0-9]+)?%?", tok):
        tok = tok.replace(",", "")
    return tok


def _stem(tok: str) -> str:
    if len(tok) > 4 and not tok[-1].isdigit():
        for suf in ("ies", "es", "s"):
            if tok.endswith(suf) and not tok.endswith("ss"):
                return tok[: -len(suf)] + ("y" if suf == "ies" else "")
    return tok


def tokenize(text: str) -> list[str]:
    out = []
    for m in _TOKEN.finditer(text.lower()):
        tok = _norm_number(m.group(0))
        if tok in STOP:
            continue
        out.append(_stem(tok))
    return out


def content_terms(text: str) -> list[str]:
    return [t for t in tokenize(text) if len(t) > 1]
