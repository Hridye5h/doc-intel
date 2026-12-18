"""Reading order for multi-column pages, headings, sidebars and header/footer candidates (§D.2 step 5)."""

from __future__ import annotations

import re

import pymupdf

HEADER_ZONE = 0.07
FOOTER_ZONE = 0.93


def _overlap(a0: float, a1: float, b0: float, b1: float) -> float:
    return max(0.0, min(a1, b1) - max(a0, b0))


def boxed_regions(page: pymupdf.Page) -> list[list[float]]:
    """Filled or stroked rectangles that look like sidebars/call-out boxes (2–60% of page area)."""
    from app.ingestion.text_layer import display_rect

    out = []
    area = abs(page.rect)
    try:
        drawings = page.get_drawings()
    except Exception:
        return out
    for d in drawings:
        r = pymupdf.Rect(d.get("rect"))
        if r.is_empty or not (0.02 * area <= abs(r) <= 0.6 * area):
            continue
        if any(item[0] == "re" for item in d.get("items", [])) or d.get("fill") is not None:
            out.append(display_rect(page, r))
    return out


def _inside(inner: list[float], outer: list[float], tol: float = 2.0) -> bool:
    return (inner[0] >= outer[0] - tol and inner[1] >= outer[1] - tol and
            inner[2] <= outer[2] + tol and inner[3] <= outer[3] + tol)


def order_blocks(blocks: list[dict], page_w: float, page_h: float) -> list[dict]:
    """Order blocks: full-width blocks split the page into bands; inside a band, columns left→right, top→bottom."""
    if not blocks:
        return []
    full, partial = [], []
    for b in blocks:
        x0, _, x1, _ = b["bbox"]
        width = x1 - x0
        crosses_center = x0 < page_w * 0.45 and x1 > page_w * 0.55
        (full if (width > 0.6 * page_w or (crosses_center and width > 0.45 * page_w)) else partial).append(b)
    full.sort(key=lambda b: b["bbox"][1])
    # bands are separated by full-width blocks
    cuts = [b["bbox"][1] for b in full]
    bands: list[list[dict]] = [[] for _ in range(len(cuts) + 1)]
    for b in partial:
        cy = (b["bbox"][1] + b["bbox"][3]) / 2
        idx = sum(1 for c in cuts if cy > c)
        bands[idx].append(b)
    ordered: list[dict] = []
    for i, band in enumerate(bands):
        ordered.extend(_order_columns(band))
        if i < len(full):
            ordered.append(full[i])
    return ordered


def _order_columns(band: list[dict]) -> list[dict]:
    if not band:
        return []
    cols: list[dict] = []  # {x0, x1, blocks}
    for b in sorted(band, key=lambda b: b["bbox"][0]):
        x0, _, x1, _ = b["bbox"]
        for c in cols:
            if _overlap(c["x0"], c["x1"], x0, x1) > 0.3 * min(c["x1"] - c["x0"], x1 - x0):
                c["blocks"].append(b)
                c["x0"], c["x1"] = min(c["x0"], x0), max(c["x1"], x1)
                break
        else:
            cols.append({"x0": x0, "x1": x1, "blocks": [b]})
    cols.sort(key=lambda c: c["x0"])
    out = []
    for c in cols:
        out.extend(sorted(c["blocks"], key=lambda b: b["bbox"][1]))
    return out


_NUM_ONLY = re.compile(r"^\s*(page\s*)?[\divxlc]+(\s*(of|/)\s*\d+)?\s*$", re.I)


def classify_blocks(blocks: list[dict], page_w: float, page_h: float, median_size: float,
                    boxes: list[list[float]]) -> None:
    """Set element_type on each block in place."""
    for b in blocks:
        x0, y0, x1, y1 = b["bbox"]
        text = b["text"].strip()
        etype = "paragraph"
        if y1 <= page_h * HEADER_ZONE + 2:
            etype = "header"
        elif y0 >= page_h * FOOTER_ZONE - 2 or (_NUM_ONLY.match(text) and y0 > page_h * 0.85):
            etype = "footer"
        elif any(_inside(b["bbox"], bx) for bx in boxes):
            etype = "sidebar"
        elif len(text) < 120 and b.get("n_lines", 1) <= 2 and (
                (b.get("size", 0) >= 1.2 * median_size) or (b.get("bold") and not text.endswith("."))):
            etype = "heading"
        elif re.match(r"^\s*([•\-–*]|\d+[.)])\s+", text):
            etype = "list"
        b["element_type"] = etype


def header_footer_key(text: str) -> str:
    """Normalise header/footer text for repetition detection (digits and whitespace removed)."""
    return re.sub(r"[\d\s]+", "", text.lower())
