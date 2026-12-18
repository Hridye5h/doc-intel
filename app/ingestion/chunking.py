"""Chunking (§D.6): elements → retrieval chunks with metadata."""

from __future__ import annotations

import re

TARGET_TOKENS = 350
MAX_TOKENS = 600
NON_INDEXED = {"header", "footer", "table_cell", "ocr_line", "caption_part"}


def approx_tokens(text: str) -> int:
    return int(len(re.findall(r"\S+", text)) * 1.3) + 1


def build_text_chunks(doc_id: str, elements: list[dict]) -> list[dict]:
    """Group consecutive text elements (reading order, same page and section) into ~350-token chunks."""
    chunks: list[dict] = []
    cur: list[dict] = []
    cur_tokens = 0
    cur_key = None

    def flush():
        nonlocal cur, cur_tokens
        if not cur:
            return
        section = cur[0].get("section_path") or []
        prefix = (" > ".join(section) + ": ") if section else ""
        body = "\n".join(e["text"] for e in cur)
        pages = sorted({e["page"] for e in cur})
        chunks.append({
            "chunk_id": f"c_{doc_id[2:10]}_{len(chunks):05d}",
            "doc_id": doc_id,
            "chunk_type": "text",
            "pages": pages,
            "element_ids": [e["element_id"] for e in cur],
            "label": None,
            "embed_text": prefix + body,
            "token_count": approx_tokens(prefix + body),
        })
        cur, cur_tokens = [], 0

    for e in elements:
        if e["element_type"] not in ("paragraph", "list", "heading", "sidebar", "ocr_block"):
            continue
        key = (e["page"], tuple(e.get("section_path") or []), e["element_type"] == "sidebar")
        t = approx_tokens(e["text"])
        if e["element_type"] == "heading":
            flush()
            cur_key = key
        if cur and (key != cur_key or cur_tokens + t > TARGET_TOKENS):
            flush()
        if t > MAX_TOKENS:  # split a very long block by sentences
            flush()
            for piece in _split_long(e["text"]):
                chunks.append({
                    "chunk_id": f"c_{doc_id[2:10]}_{len(chunks):05d}", "doc_id": doc_id, "chunk_type": "text",
                    "pages": [e["page"]], "element_ids": [e["element_id"]], "label": None,
                    "embed_text": (" > ".join(e.get("section_path") or []) + ": " if e.get("section_path") else "") + piece,
                    "token_count": approx_tokens(piece)})
            cur_key = None
            continue
        cur.append(e)
        cur_tokens += t
        cur_key = key
    flush()
    return chunks


def _split_long(text: str) -> list[str]:
    sentences = re.split(r"(?<=[.!?])\s+", text)
    pieces, buf = [], ""
    for s in sentences:
        if approx_tokens(buf + " " + s) > TARGET_TOKENS and buf:
            pieces.append(buf.strip())
            buf = buf.split(". ")[-1] + " " + s  # one-sentence overlap
        else:
            buf += " " + s
    if buf.strip():
        pieces.append(buf.strip())
    return pieces


def renumber(chunks: list[dict], doc_id: str) -> list[dict]:
    for i, ch in enumerate(chunks):
        ch["chunk_id"] = f"c_{doc_id[2:10]}_{i:05d}"
    return chunks
