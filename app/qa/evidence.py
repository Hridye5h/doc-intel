"""Map model evidence items to page regions (§E.9)."""

from __future__ import annotations

from rapidfuzz import fuzz

from app.storage import repo


def _union(boxes: list[list[float]]) -> list[float]:
    return [round(min(b[0] for b in boxes), 2), round(min(b[1] for b in boxes), 2),
            round(max(b[2] for b in boxes), 2), round(max(b[3] for b in boxes), 2)]


def locate_quote(element: dict, quote: str) -> tuple[list[float], str] | None:
    """Find the lines of an element that contain the quote; return (bbox, bbox_source)."""
    lines = (element.get("content") or {}).get("lines") or []
    q = " ".join(quote.split()).lower()
    if not lines or not q:
        return None
    hits = []
    for ln in lines:
        t = " ".join(ln["text"].split()).lower()
        if not t:
            continue
        if t in q or q in t or fuzz.partial_ratio(t, q) >= 90 and len(t) >= 6:
            hits.append(ln["bbox"])
    if not hits:
        return None
    src = "ocr" if element.get("source") == "ocr" else "pdf_text"
    return _union(hits), src


def cell_bbox(element: dict, row: int, col: int) -> list[float] | None:
    hit = cell_at(element, row, col)
    return hit.get("bbox") if hit else None


def cell_at(element: dict, row: int, col: int) -> dict | None:
    content = element.get("content") or {}
    for c in content.get("cells") or []:
        if c["r"] <= row < c["r"] + c.get("rowspan", 1) and c["c"] <= col < c["c"] + c.get("colspan", 1):
            return c
    return None


def map_evidence(items: list[dict], elements: dict[str, dict], doc_id: str) -> list[dict]:
    pages = {p["page"]: p for p in repo.get_pages(doc_id)}
    out = []
    for it in items:
        el = elements.get(it["element_id"])
        ev = {
            "evidence_type": it.get("evidence_type"),
            "element_id": it["element_id"],
            "page": it.get("page"),
            "page_label": None,
            "label": None,
            "text": it.get("visual_detail") or it.get("quote") or "",
            "quote": it.get("quote") or "",
            "table_cell": it.get("table_cell"),
            "supports": it.get("supports"),
            "bbox": None, "bbox_norm": None, "bbox_units": "pt", "bbox_source": None, "page_size_pt": None,
            "verified": bool(it.get("verified", False)),
            "verification_notes": it.get("verification_notes", []),
        }
        if el is not None:
            ev["page"] = el["page"] if it.get("page") not in [r["page"] for r in el.get("regions", [])] else it.get("page")
            ev["label"] = el.get("label")
            bbox, src = None, None
            if it.get("table_cell") and el["element_type"] == "table":
                cell = cell_at(el, it["table_cell"]["row"], it["table_cell"]["col"])
                bbox = cell.get("bbox") if cell else None
                src = "pdf_table" if bbox else None
                if bbox and cell.get("page"):
                    ev["page"] = cell["page"]
                elif bbox:
                    for reg in el.get("regions", []):
                        rb = reg["bbox"]
                        if rb[1] - 1 <= bbox[1] <= rb[3] + 1:
                            ev["page"] = reg["page"]
            if bbox is None and it.get("quote"):
                found = locate_quote(el, it["quote"])
                if found:
                    bbox, src = found
            if bbox is None:
                region = next((r for r in el.get("regions", []) if r["page"] == ev["page"]), None)
                bbox = region["bbox"] if region else el["bbox"]
                src = el.get("bbox_source") or "page"
            ev["bbox"], ev["bbox_source"] = bbox, src
        prow = pages.get(ev["page"])
        if prow:
            ev["page_label"] = prow.get("page_label")
            ev["page_size_pt"] = [prow["width_pt"], prow["height_pt"]]
            if ev["bbox"]:
                w, h = prow["width_pt"], prow["height_pt"]
                b = ev["bbox"]
                ev["bbox_norm"] = [round(b[0] / w, 4), round(b[1] / h, 4), round(b[2] / w, 4), round(b[3] / h, 4)]
        out.append(ev)
    return out
