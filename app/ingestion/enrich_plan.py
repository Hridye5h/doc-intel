"""Estimate how many enrichment calls ingesting a PDF will make (used to plan runs within the daily allowance).

It runs the same CPU-side checks as ingestion (text layer, tables, figure regions) without rendering or OCR. It
is an upper bound: pages already in the enrichment cache cost nothing.
"""

from __future__ import annotations

from types import SimpleNamespace

import pymupdf

from app.ingestion import figures, layout, tables, text_layer
from app.ingestion.enrich import needs_enrichment


def estimate_enrichment_calls(pdf_bytes: bytes) -> int:
    doc = pymupdf.open(stream=pdf_bytes, filetype="pdf")
    n = 0
    try:
        for page in doc:
            tl = text_layer.extract_text_layer(page)
            kind = text_layer.classify_page(tl)
            if kind == "scanned":
                n += 1
                continue
            pw = SimpleNamespace(kind=kind, blocks=[{"bbox": b.bbox, "text": b.text} for b in tl.blocks],
                                 boxes=layout.boxed_regions(page), extras={})
            pw.extras["tables"] = tables.extract_tables(page, page.number + 1)
            regions = figures.detect_regions(page, pw)
            n += needs_enrichment(kind, len(regions), len(pw.extras["tables"]))
    finally:
        doc.close()
    return n
