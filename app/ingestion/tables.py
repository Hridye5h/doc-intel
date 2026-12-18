"""Digital tables (§D.2 step 6, §D.3): PyMuPDF find_tables → grid with spans, header rows and column paths."""

from __future__ import annotations

import re

import pymupdf

from app.ingestion.text_layer import display_rect

_NUMERIC = re.compile(r"^[\s(₹$€£%+\-−–]*(?:rs\.?|inr|usd)?\s*[\d.,]+\s*(?:%|lakhs?|crores?|cr|mn|bn|k|x)?[\s)]*$", re.I)


def _is_num(s: str | None) -> bool:
    return bool(s) and bool(_NUMERIC.match(s.strip()))


def _clean(s: str | None) -> str | None:
    if s is None:
        return None
    s = " ".join(str(s).split())
    return s


def header_row_count(grid: list[list[str | None]]) -> int:
    """Leading rows that are non-numeric while the body below them is mostly numeric (or that contain spans)."""
    if len(grid) < 2:
        return 0
    body_numeric = []
    for row in grid:
        vals = [v for v in row[1:] if v]
        body_numeric.append(bool(vals) and sum(_is_num(v) for v in vals) / len(vals) >= 0.6)
    n = 0
    for i, row in enumerate(grid[:3]):
        vals = [v for v in row if v]
        if not vals:
            n = i + 1
            continue
        if any(_is_num(v) for v in row[1:] if v):
            break
        if not any(body_numeric[i + 1:]):  # nothing numeric below: only the first row is a header
            n = max(n, 1) if i == 0 else n
            break
        n = i + 1
    return n


def build_cells(grid: list[list[str | None]], header_rows: int, cell_boxes: list[list[list[float] | None]]):
    """Resolve None (merged) positions into spans. Header rows span horizontally, body cells vertically."""
    n_rows, n_cols = len(grid), max((len(r) for r in grid), default=0)
    owner: dict[tuple[int, int], tuple[int, int]] = {}
    for r in range(n_rows):
        for c in range(n_cols):
            v = grid[r][c] if c < len(grid[r]) else None
            if v is not None:
                owner[(r, c)] = (r, c)
                continue
            left = owner.get((r, c - 1)) if c > 0 else None
            up = owner.get((r - 1, c)) if r > 0 else None
            if r < header_rows and left and left[0] == r:
                owner[(r, c)] = left
            elif up and (c == 0 or r >= header_rows or not left):
                owner[(r, c)] = up
            elif v is None and left:
                owner[(r, c)] = left
            else:
                owner[(r, c)] = (r, c)
    spans: dict[tuple[int, int], list[int]] = {}
    for (r, c), (orow, ocol) in owner.items():
        s = spans.setdefault((orow, ocol), [orow, ocol, orow, ocol])
        s[2], s[3] = max(s[2], r), max(s[3], c)
    cells, filled = [], [[None] * n_cols for _ in range(n_rows)]
    for (orow, ocol), (_, _, r1, c1) in sorted(spans.items()):
        text = grid[orow][ocol] if ocol < len(grid[orow]) else None
        boxes = [cell_boxes[r][c] for r in range(orow, r1 + 1) for c in range(ocol, c1 + 1)
                 if r < len(cell_boxes) and c < len(cell_boxes[r]) and cell_boxes[r][c]]
        bbox = ([round(min(b[0] for b in boxes), 2), round(min(b[1] for b in boxes), 2),
                 round(max(b[2] for b in boxes), 2), round(max(b[3] for b in boxes), 2)] if boxes else None)
        cells.append({"r": orow, "c": ocol, "rowspan": r1 - orow + 1, "colspan": c1 - ocol + 1,
                      "text": text or "", "bbox": bbox})
        for r in range(orow, r1 + 1):
            for c in range(ocol, c1 + 1):
                filled[r][c] = text or ""
    return cells, filled


def column_paths(filled: list[list[str]], header_rows: int) -> list[str] | None:
    if header_rows == 0:
        return None
    paths = []
    for c in range(len(filled[0])):
        parts: list[str] = []
        for r in range(header_rows):
            t = filled[r][c]
            if t and (not parts or parts[-1] != t):
                parts.append(t)
        paths.append(" / ".join(parts) or f"col{c}")
    return paths


def extract_tables(page: pymupdf.Page, page_no: int) -> list[dict]:
    try:
        found = page.find_tables()
    except Exception:
        return []
    out = []
    for t_i, tab in enumerate(found.tables):
        raw = tab.extract()
        if not raw or tab.col_count < 2 or len(raw) < 2:
            continue
        grid = [[_clean(v) for v in row] for row in raw]
        if sum(1 for row in grid for v in row if v) < 4:
            continue
        cell_boxes = []
        for row in tab.rows:
            cell_boxes.append([display_rect(page, pymupdf.Rect(cb)) if cb else None for cb in row.cells])
        hr = header_row_count(grid)
        cells, filled = build_cells(grid, hr, cell_boxes)
        bbox = display_rect(page, pymupdf.Rect(tab.bbox))
        xs = sorted({round(b[0], 1) for row in cell_boxes for b in row if b} |
                    {round(b[2], 1) for row in cell_boxes for b in row if b})
        out.append({
            "table_index": t_i, "page": page_no, "bbox": [round(v, 2) for v in bbox],
            "n_rows": len(grid), "n_cols": tab.col_count, "header_rows": hr,
            "cells": cells, "grid": filled, "column_paths": column_paths(filled, hr), "x_bounds": xs,
        })
    return out
