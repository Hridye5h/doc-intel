"""Figure / chart / diagram candidate regions (§D.2 step 7): embedded images and clusters of vector drawings."""

from __future__ import annotations

import re

import pymupdf

from app.ingestion.text_layer import display_rect

CAPTION_RE = re.compile(r"^\s*(Figure|Fig\.?|Chart|Exhibit|Diagram|Graph)\s*([0-9]+[A-Za-z]?)\s*([:.\-–—|]?)\s*(.*)", re.I | re.S)
TABLE_CAPTION_RE = re.compile(r"^\s*(Table)\s*([0-9]+[A-Za-z]?)\s*([:.\-–—|]?)\s*(.*)", re.I | re.S)
MAX_UNSEPARATED_CAPTION_WORDS = 12   # "Figure 4 shows how ..." is a sentence that mentions a figure, not its caption
MIN_IMAGE_FRAC = 0.05
MIN_DRAWING_FRAC = 0.03
MIN_DRAWING_PATHS = 3
CAPTION_GAP = 40.0


def _area(b) -> float:
    return max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])


def iou(a, b) -> float:
    w = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    h = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = w * h
    union = _area(a) + _area(b) - inter
    return inter / union if union > 0 else 0.0


def _overlap_frac(inner, outer) -> float:
    w = max(0.0, min(inner[2], outer[2]) - max(inner[0], outer[0]))
    h = max(0.0, min(inner[3], outer[3]) - max(inner[1], outer[1]))
    return (w * h) / max(1e-6, _area(inner))


def _same_box(a, b, tol=3.0) -> bool:
    return all(abs(x - y) <= tol for x, y in zip(a, b))


def detect_regions(page: pymupdf.Page, pw) -> list[dict]:
    page_area = abs(page.rect)
    tables = [t["bbox"] for t in pw.extras.get("tables", [])]
    regions: list[dict] = []
    # embedded images
    try:
        infos = page.get_image_info(xrefs=True)
    except Exception:
        infos = []
    for info in infos:
        b = display_rect(page, pymupdf.Rect(info["bbox"]) & page.rect)
        frac = _area(b) / page_area
        if frac < MIN_IMAGE_FRAC:
            continue
        if pw.kind == "scanned" and frac > 0.85:
            continue  # the scan itself
        regions.append({"bbox": b, "source": "pdf_image"})
    # vector drawings
    try:
        drawings = page.get_drawings()
        clusters = page.cluster_drawings(drawings=drawings, x_tolerance=10, y_tolerance=10) if drawings else []
    except Exception:
        drawings, clusters = [], []
    for cl in clusters:
        b = display_rect(page, cl)
        if _area(b) / page_area < MIN_DRAWING_FRAC:
            continue
        if any(_overlap_frac(b, t) > 0.5 or _overlap_frac(t, b) > 0.8 for t in tables):
            continue
        if any(_same_box(b, box) for box in pw.boxes):
            continue  # a sidebar / call-out box, handled as layout
        n_paths = sum(1 for d in drawings if _overlap_frac(display_rect(page, d["rect"]), b) > 0.9)
        if n_paths < MIN_DRAWING_PATHS:
            continue
        if any(iou(b, r["bbox"]) > 0.5 for r in regions):
            continue
        regions.append({"bbox": b, "source": "pdf_drawing"})
    regions.sort(key=lambda r: (r["bbox"][1], r["bbox"][0]))
    for r in regions:
        r["caption"] = find_caption(r["bbox"], pw.blocks, CAPTION_RE)
    regions = _merge_by_caption(regions)
    for i, r in enumerate(regions, 1):
        r["region_id"] = f"R{i}"
    return regions


def _merge_by_caption(regions: list[dict]) -> list[dict]:
    """Pieces of one figure (e.g. side-by-side panels) share a caption: merge them into one region."""
    out: list[dict] = []
    for r in regions:
        lab = (r.get("caption") or {}).get("label")
        prev = next((o for o in out if lab and (o.get("caption") or {}).get("label") == lab), None)
        if prev is None:
            out.append(r)
            continue
        a, b = prev["bbox"], r["bbox"]
        prev["bbox"] = [min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3])]
    return out


def find_caption(bbox, blocks: list[dict], pattern: re.Pattern) -> dict | None:
    """Nearest text block within CAPTION_GAP points above or below the region that starts like a caption."""
    best = None
    for b in blocks:
        m = pattern.match(b["text"])
        if not m:
            continue
        if not m.group(3) and len(b["text"].split()) > MAX_UNSEPARATED_CAPTION_WORDS:
            continue
        bx = b["bbox"]
        horiz = min(bx[2], bbox[2]) - max(bx[0], bbox[0]) > 0
        if not horiz:
            continue
        gap = bx[1] - bbox[3] if bx[1] >= bbox[3] - 2 else (bbox[1] - bx[3] if bx[3] <= bbox[1] + 2 else None)
        if gap is None or gap > CAPTION_GAP:
            continue
        if best is None or gap < best[0]:
            kind = m.group(1).lower()
            kind = "Figure" if kind.startswith("fig") else kind.capitalize()
            best = (gap, {"label": f"{kind} {m.group(2)}", "title": " ".join(m.group(4).split()) or None,
                          "bbox": bx, "text": b["text"]})
    return best[1] if best else None
