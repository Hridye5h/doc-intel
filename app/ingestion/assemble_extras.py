"""Structured elements and chunks from tables, figure regions and page enrichment (§D.2 steps 6–9, §D.3–D.6)."""

from __future__ import annotations

import re

from PIL import Image

from app.ingestion import figures
from app.ingestion.chunking import approx_tokens
from app.storage import files

UNITS_RE = re.compile(r"\((?:in\s+|all figures in\s+)?((?:INR|USD|Rs\.?|₹|\$|EUR|€)?\s*(?:lakhs?|crores?|thousands?|millions?|billions?|bn|mn|'000|%))\)", re.I)
UNITS_SENTENCE_RE = re.compile(r"(?:figures|amounts|values) (?:are )?in ((?:INR|USD|Rs\.?|₹|\$)?\s*(?:lakhs?|crores?|thousands?|millions?|billions?))", re.I)
CHART_KINDS = {"bar_chart", "line_chart", "pie_chart", "scatter", "area_chart"}
TOP_FRAC, BOTTOM_FRAC = 0.30, 0.70


def _units(*texts: str | None) -> str | None:
    for t in texts:
        if not t:
            continue
        m = UNITS_RE.search(t) or UNITS_SENTENCE_RE.search(t)
        if m:
            return " ".join(m.group(1).split())
    return None


def _iou(a, b) -> float:
    return figures.iou(a, b)


def _kind_to_type(kind: str | None) -> str:
    if kind in CHART_KINDS:
        return "chart"
    if kind == "diagram":
        return "diagram"
    return "figure"


def _crop(doc_id: str, pw, element_id: str, bbox: list[float]) -> None:
    try:
        with Image.open(files.page_png(doc_id, pw.page)) as im:
            sx, sy = im.width / pw.width, im.height / pw.height
            pad = 8
            box = (max(0, int((bbox[0] - pad) * sx)), max(0, int((bbox[1] - pad) * sy)),
                   min(im.width, int((bbox[2] + pad) * sx)), min(im.height, int((bbox[3] + pad) * sy)))
            if box[2] > box[0] and box[3] > box[1]:
                out = files.figure_png(doc_id, element_id)
                out.parent.mkdir(parents=True, exist_ok=True)
                im.crop(box).save(out)
    except Exception:
        pass


def _table_text(grid: list[list[str]]) -> str:
    return "\n".join(" | ".join(c or "" for c in row) for row in grid)


def _base(doc_id, pw, eid, etype, heading_stack, bbox, bbox_source, source="derived") -> dict:
    return {"element_id": eid, "doc_id": doc_id, "page": pw.page, "page_label": pw.label, "element_type": etype,
            "label": None, "title": None, "section_path": [h[1] for h in heading_stack], "bbox": bbox,
            "regions": [{"page": pw.page, "bbox": bbox}], "text": "", "content": {}, "units": None, "source": source,
            "bbox_source": bbox_source, "confidence": 1.0, "table_group_id": None, "parent_id": None}


def _block_above(pw, bbox, max_gap=60.0) -> str | None:
    best = None
    for b in pw.blocks:
        bx = b["bbox"]
        if bx[3] <= bbox[1] + 2 and bbox[1] - bx[3] <= max_gap and min(bx[2], bbox[2]) > max(bx[0], bbox[0]):
            if best is None or bx[3] > best["bbox"][3]:
                best = b
    return best["text"] if best else None


def page_elements(doc_id: str, pw, new_id, heading_stack) -> list[dict]:
    out: list[dict] = []
    enrichment = pw.enrichment or {}
    visuals = enrichment.get("visual_elements") or []
    by_region = {v["region_id"]: v for v in visuals if v.get("region_id")}
    vlm_tables = [v for v in visuals if v.get("kind") == "table"]

    # tables found in the text layer
    for t in pw.extras.get("tables") or []:
        eid = new_id()
        el = _base(doc_id, pw, eid, "table", heading_stack, t["bbox"], "pdf_table", source="text_layer")
        cap = figures.find_caption(t["bbox"], pw.blocks, figures.TABLE_CAPTION_RE)
        above = _block_above(pw, t["bbox"])
        if cap:
            el["label"], el["title"] = cap["label"], cap["title"]
        header_text = " ".join(t["column_paths"] or [])
        el["units"] = _units(cap["text"] if cap else None, above, header_text)
        cells = [dict(c, page=pw.page) for c in t["cells"]]
        cont_prev = any(v.get("continues_previous_page") for v in vlm_tables)
        cont_next = any(v.get("continues_next_page") for v in vlm_tables)
        el["content"] = {"n_rows": t["n_rows"], "n_cols": t["n_cols"], "header_rows": t["header_rows"],
                         "cells": cells, "grid": t["grid"], "column_paths": t["column_paths"], "units": el["units"],
                         "x_bounds": t["x_bounds"], "row_pages": [pw.page] * t["n_rows"],
                         "vlm_continues_previous": cont_prev, "vlm_continues_next": cont_next}
        el["text"] = _table_text(t["grid"])
        out.append(el)

    # figure / chart / diagram regions
    used_visuals = set()
    for r in pw.extras.get("regions") or []:
        v = by_region.get(r["region_id"])
        if v:
            used_visuals.add(id(v))
        out.append(_figure_element(doc_id, pw, new_id(), heading_stack, r["bbox"], r["source"].replace("pdf_", "pdf_"),
                                   r.get("caption"), v))

    # visuals the model found that no detected region covers
    from app.llm.client import get_llm

    for v in visuals:
        if id(v) in used_visuals or v.get("region_id") or not v.get("box") or v.get("kind") == "logo":
            continue
        try:
            bbox = get_llm().box_to_pt(v["box"], pw.png_w, pw.png_h, pw.width, pw.height)
        except Exception:
            continue
        if bbox[2] - bbox[0] < 10 or bbox[3] - bbox[1] < 10:
            continue
        if v.get("kind") == "table":
            if pw.extras.get("tables") or not (v.get("data") or {}).get("rows"):
                continue  # already extracted from the text layer, or nothing to add
            out.append(_vlm_table(doc_id, pw, new_id(), heading_stack, bbox, v))
            continue
        out.append(_figure_element(doc_id, pw, new_id(), heading_stack, bbox, "vlm_estimate", None, v))

    # transcription of scanned pages when OCR is weak
    tx = enrichment.get("reading_order_text")
    if tx and pw.kind == "scanned":
        ocr_chars = sum(len(b["text"]) for b in pw.blocks)
        if pw.ocr_quality == "low" or ocr_chars < 0.5 * len(tx):
            el = _base(doc_id, pw, new_id(), "paragraph", heading_stack, [0, 0, pw.width, pw.height], "page", "vlm")
            el["text"] = tx.strip()
            el["confidence"] = 0.8
            out.append(el)

    if enrichment.get("page_summary"):
        el = _base(doc_id, pw, new_id(), "page_summary", heading_stack, [0, 0, pw.width, pw.height], "page", "vlm")
        el["text"] = enrichment["page_summary"]
        el["content"] = {"page_type": enrichment.get("page_type")}
        out.append(el)
    return out


def _figure_element(doc_id, pw, eid, heading_stack, bbox, bbox_source, caption, v) -> dict:
    kind = (v or {}).get("kind")
    el = _base(doc_id, pw, eid, _kind_to_type(kind), heading_stack, bbox, bbox_source,
               source="vlm" if v else "derived")
    if caption:
        el["label"], el["title"] = caption["label"], caption["title"]
    if v:
        el["label"] = el["label"] or v.get("label")
        el["title"] = el["title"] or v.get("title")
        axes = v.get("axes") or {}
        el["units"] = _units(el["title"], *(axes.values() if isinstance(axes, dict) else []))
        el["content"] = {"kind": kind, "description": v.get("description"), "axes": axes or None,
                         "legend": v.get("legend") or [], "data": v.get("data"), "diagram": v.get("diagram")}
    if bbox_source == "vlm_estimate":
        el["confidence"] = 0.6
    el["text"] = figure_text(el)
    _crop(doc_id, pw, eid, bbox)
    return el


def _vlm_table(doc_id, pw, eid, heading_stack, bbox, v) -> dict:
    data = v["data"]
    grid = [list(map(str, data.get("columns") or []))] + [[str(x) for x in row] for row in data["rows"]]
    el = _base(doc_id, pw, eid, "table", heading_stack, bbox, "vlm_estimate", source="vlm")
    el["label"], el["title"] = v.get("label"), v.get("title")
    el["units"] = _units(v.get("title"), " ".join(grid[0]))
    el["content"] = {"n_rows": len(grid), "n_cols": max(len(r) for r in grid), "header_rows": 1, "cells": [],
                     "grid": grid, "column_paths": grid[0], "units": el["units"], "row_pages": [pw.page] * len(grid),
                     "from_image": True}
    el["text"] = _table_text(grid)
    el["confidence"] = 0.6
    return el


def figure_text(el: dict) -> str:
    c = el.get("content") or {}
    kind = (c.get("kind") or el["element_type"]).replace("_", " ")
    head = " — ".join(x for x in (el.get("label"), el.get("title")) if x) or "Untitled figure"
    parts = [f"{head} ({kind})."]
    axes = c.get("axes") or {}
    if isinstance(axes, dict):
        for k, val in axes.items():
            parts.append(f"{k.upper()}: {val}.")
    if c.get("legend"):
        parts.append("Legend: " + ", ".join(c["legend"]) + ".")
    data = c.get("data") or {}
    if data.get("rows"):
        rows = "; ".join(" ".join(str(x) for x in r) for r in data["rows"][:40])
        parts.append(f"Data: {rows} ({data.get('values_are', 'estimated')}).")
    g = c.get("diagram") or {}
    if g.get("nodes"):
        parts.append("Nodes: " + ", ".join(g["nodes"]) + ".")
    if g.get("edges"):
        parts.append("Edges: " + "; ".join(f"{e['source']}→{e['target']}" + (f" ({e['label']})" if e.get("label") else "")
                                           for e in g["edges"]) + ".")
    if c.get("description"):
        parts.append("Summary: " + c["description"])
    return " ".join(parts)


# ------------------------------------------------------------------ document passes
def document_passes(doc_id: str, pages: list, elements: list[dict]) -> None:
    stitch_tables(pages, elements)


def _aligned(a: list[float], b: list[float], tol: float = 10.0) -> bool:
    if not a or not b or len(a) != len(b):
        return False
    return all(abs(x - y) <= tol for x, y in zip(a, b))


def stitch_tables(pages: list, elements: list[dict]) -> None:
    """Join a table that ends one page with a headerless table that starts the next (§D.3)."""
    heights = {pw.page: pw.height for pw in pages}
    tables_by_page: dict[int, list[dict]] = {}
    for e in elements:
        if e["element_type"] == "table" and e["bbox_source"] == "pdf_table":
            tables_by_page.setdefault(e["page"], []).append(e)
    removed: set[str] = set()
    group = 0
    last_on: dict[int, dict] = {}
    for p in sorted(tables_by_page):
        last_on[p] = max(tables_by_page[p], key=lambda e: e["bbox"][3])
    for p in sorted(tables_by_page):
        t1 = last_on.get(p - 1)
        if t1 is None or t1["element_id"] in removed:
            continue
        # t1 may already be a logical table whose last part is on page p-1
        t2 = min(tables_by_page[p], key=lambda e: e["bbox"][1])
        c1, c2 = t1["content"], t2["content"]
        h1, h2 = heights.get(p - 1, 842), heights.get(p, 842)
        last_part_bbox = t1["regions"][-1]["bbox"]
        ends_low = last_part_bbox[3] >= BOTTOM_FRAC * h1
        headerless = c2.get("header_rows", 0) == 0
        starts_high = t2["bbox"][1] <= TOP_FRAC * h2
        same_cols = c1.get("n_cols") == c2.get("n_cols")
        aligned = _aligned(c1.get("x_bounds"), c2.get("x_bounds"))
        vlm = c1.get("vlm_continues_next") or c2.get("vlm_continues_previous")
        if not (starts_high and same_cols and (ends_low or headerless) and (aligned or vlm)):
            continue
        group += 1
        gid = t1.get("table_group_id") or f"tg_{group}"
        offset = c1["n_rows"]
        drop_first = (c2.get("header_rows", 0) > 0 and c1.get("header_rows", 0) > 0
                      and c2["grid"][: c2["header_rows"]] == c1["grid"][: c1["header_rows"]])
        skip = c2["header_rows"] if drop_first else 0
        new_cells = [dict(c, r=c["r"] - skip + offset) for c in c2["cells"] if c["r"] >= skip]
        c1["cells"] = c1["cells"] + new_cells
        c1["grid"] = c1["grid"] + c2["grid"][skip:]
        c1["row_pages"] = c1["row_pages"] + c2["row_pages"][skip:]
        c1["n_rows"] = len(c1["grid"])
        c1["parts"] = c1.get("parts", 1) + 1
        c1["units"] = c1.get("units") or c2.get("units")
        t1["units"] = c1["units"]
        t1["regions"] = t1["regions"] + t2["regions"]
        t1["table_group_id"] = gid
        t1["text"] = _table_text(c1["grid"])
        removed.add(t2["element_id"])
        if t2 is last_on.get(p) or len(tables_by_page[p]) == 1:
            last_on[p] = t1
    if removed:
        elements[:] = [e for e in elements if e["element_id"] not in removed]


# ------------------------------------------------------------------ chunks
def _chunk(doc_id, ctype, pages, eids, label, text) -> dict:
    return {"chunk_id": "", "doc_id": doc_id, "chunk_type": ctype, "pages": sorted(set(pages)), "element_ids": eids,
            "label": label, "embed_text": text, "token_count": approx_tokens(text)}


def extra_chunks(doc_id: str, elements: list[dict], pages: list) -> list[dict]:
    chunks: list[dict] = []
    for e in elements:
        et = e["element_type"]
        epages = sorted({r["page"] for r in e.get("regions") or [{"page": e["page"]}]})
        if et == "table":
            c = e["content"]
            cols = c.get("column_paths") or (c["grid"][0] if c.get("grid") else [])
            hr = c.get("header_rows", 0)
            head = " — ".join(x for x in (e.get("label") or "Table", e.get("title")) if x)
            units = f" ({e['units']})" if e.get("units") else ""
            md = [" | ".join(cols)] + [" | ".join(r) for r in c["grid"][hr:]]
            body = "\n".join(md)
            for i in range(0, len(md), 40):
                part = "\n".join(([md[0]] if i else []) + md[i:i + 40])
                chunks.append(_chunk(doc_id, "table", epages, [e["element_id"]], e.get("label"), f"{head}{units}\n{part}"))
            for r_i, row in enumerate(c["grid"][hr:], start=hr):
                if not any(row):
                    continue
                rp = (c.get("row_pages") or [e["page"]] * len(c["grid"]))[r_i]
                cells = " | ".join(f"{cols[i] if i < len(cols) else f'col{i}'}: {v}" for i, v in enumerate(row) if v)
                text = f"{e.get('label') or 'Table'}{units} — {cells} (page {rp})"
                chunks.append(_chunk(doc_id, "table_row", [rp], [e["element_id"]], e.get("label"), text))
            del body
        elif et in ("figure", "chart", "diagram"):
            chunks.append(_chunk(doc_id, "figure", epages, [e["element_id"]], e.get("label"), e["text"]))
        elif et == "page_summary":
            chunks.append(_chunk(doc_id, "page_summary", [e["page"]], [e["element_id"]], None,
                                 f"Page {e['page']}: {e['text']}"))
    return chunks
