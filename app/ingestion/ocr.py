"""RapidOCR (ONNX, CPU) wrapper returning line boxes in PDF points (§D.2 step 4)."""

from __future__ import annotations

import threading

import numpy as np
import pymupdf
from PIL import Image
import io

_lock = threading.Lock()
_engine = None


def _get_engine():
    global _engine
    if _engine is None:
        from rapidocr_onnxruntime import RapidOCR

        _engine = RapidOCR()
    return _engine


def ocr_page(page: pymupdf.Page, dpi: int = 300) -> tuple[list[dict], float]:
    """Return (lines, mean_confidence). Each line: {bbox: [x0,y0,x1,y1] in pt, text, confidence}."""
    pix = page.get_pixmap(dpi=dpi)
    img = np.asarray(Image.open(io.BytesIO(pix.tobytes("png"))).convert("RGB"))
    with _lock:  # the ONNX sessions are shared; keep calls serial
        result, _elapsed = _get_engine()(img)
    if not result:
        return [], 0.0
    scale = 72.0 / dpi
    lines = []
    for box, text, score in result:
        xs = [p[0] for p in box]
        ys = [p[1] for p in box]
        text = (text or "").strip()
        if not text:
            continue
        lines.append({"bbox": [round(min(xs) * scale, 2), round(min(ys) * scale, 2),
                               round(max(xs) * scale, 2), round(max(ys) * scale, 2)],
                      "text": text, "confidence": float(score)})
    lines.sort(key=lambda l: (round(l["bbox"][1] / 4), l["bbox"][0]))
    mean_conf = float(np.mean([l["confidence"] for l in lines])) if lines else 0.0
    return lines, mean_conf


def group_ocr_lines(lines: list[dict]) -> list[dict]:
    """Group OCR lines into paragraph-like blocks by vertical proximity and left alignment."""
    blocks: list[dict] = []
    for ln in sorted(lines, key=lambda l: (l["bbox"][1], l["bbox"][0])):
        h = ln["bbox"][3] - ln["bbox"][1]
        placed = False
        for b in reversed(blocks[-3:]):
            bx0, by0, bx1, by1 = b["bbox"]
            gap = ln["bbox"][1] - by1
            overlap_x = min(bx1, ln["bbox"][2]) - max(bx0, ln["bbox"][0])
            if -h * 0.5 <= gap <= h * 1.2 and overlap_x > 0:
                b["lines"].append(ln)
                b["bbox"] = [min(bx0, ln["bbox"][0]), min(by0, ln["bbox"][1]), max(bx1, ln["bbox"][2]), max(by1, ln["bbox"][3])]
                placed = True
                break
        if not placed:
            blocks.append({"bbox": list(ln["bbox"]), "lines": [ln]})
    for b in blocks:
        b["lines"].sort(key=lambda l: (round(l["bbox"][1] / 4), l["bbox"][0]))
        b["text"] = " ".join(l["text"] for l in b["lines"])
        b["confidence"] = float(np.mean([l["confidence"] for l in b["lines"]]))
    return blocks
