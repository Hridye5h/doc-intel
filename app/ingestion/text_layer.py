"""Text-layer extraction with fonts and boxes, and per-page scanned classification (§D.2 steps 2–3)."""

from __future__ import annotations

import statistics
from dataclasses import dataclass, field

import pymupdf


def display_rect(page: pymupdf.Page, bbox) -> list[float]:
    """Convert an unrotated-page box to the displayed (rotated) page space used for rendering."""
    r = pymupdf.Rect(bbox)
    if page.rotation:
        r = r * page.rotation_matrix
        r.normalize()
    return [round(r.x0, 2), round(r.y0, 2), round(r.x1, 2), round(r.y1, 2)]


@dataclass
class TextBlock:
    bbox: list[float]
    text: str
    lines: list[dict]
    size: float
    bold: bool
    n_lines: int
    source: str = "text_layer"
    confidence: float = 1.0


@dataclass
class TextLayer:
    blocks: list[TextBlock] = field(default_factory=list)
    chars: int = 0
    garbage_ratio: float = 0.0
    image_coverage: float = 0.0
    median_size: float = 10.0


def _is_garbage(ch: str) -> bool:
    o = ord(ch)
    return ch == "�" or 0xE000 <= o <= 0xF8FF or (o < 32 and ch not in "\n\t\r")


def extract_text_layer(page: pymupdf.Page) -> TextLayer:
    d = page.get_text("dict", flags=pymupdf.TEXTFLAGS_TEXT)
    blocks: list[TextBlock] = []
    sizes: list[float] = []
    all_text = []
    for b in d.get("blocks", []):
        if b.get("type", 0) != 0:
            continue
        lines_out = []
        span_sizes, bold_flags = [], []
        for ln in b.get("lines", []):
            spans = ln.get("spans", [])
            text = "".join(s.get("text", "") for s in spans).strip()
            if not text:
                continue
            for s in spans:
                if s.get("text", "").strip():
                    span_sizes.append(s.get("size", 0))
                    bold_flags.append(bool(s.get("flags", 0) & 16) or "bold" in s.get("font", "").lower())
            lines_out.append({"bbox": display_rect(page, ln["bbox"]), "text": text})
        if not lines_out:
            continue
        text = _join_lines([l["text"] for l in lines_out])
        size = statistics.median(span_sizes) if span_sizes else 0
        sizes.extend(span_sizes)
        all_text.append(text)
        blocks.append(TextBlock(bbox=display_rect(page, b["bbox"]), text=text, lines=lines_out, size=round(size, 2),
                                bold=bool(bold_flags) and all(bold_flags), n_lines=len(lines_out)))
    joined = "".join(all_text)
    chars = len(joined.strip())
    garbage = sum(1 for c in joined if _is_garbage(c))
    page_area = abs(page.rect)
    img_area = 0.0
    try:
        for info in page.get_image_info():
            r = pymupdf.Rect(info["bbox"]) & page.rect
            img_area += abs(r)
    except Exception:
        pass
    return TextLayer(blocks=blocks, chars=chars, garbage_ratio=(garbage / max(1, len(joined))),
                     image_coverage=min(1.0, img_area / page_area if page_area else 0.0),
                     median_size=statistics.median(sizes) if sizes else 10.0)


def _join_lines(lines: list[str]) -> str:
    out = ""
    for ln in lines:
        if not out:
            out = ln
        elif out.endswith("-") and ln[:1].islower():
            out = out[:-1] + ln  # de-hyphenate
        else:
            out += " " + ln
    return out


def classify_page(tl: TextLayer) -> str:
    """'digital' or 'scanned' (empty pages are detected later from pixels)."""
    if tl.chars < 50 or tl.garbage_ratio > 0.3 or (tl.image_coverage > 0.8 and tl.chars < 200):
        return "scanned"
    return "digital"
