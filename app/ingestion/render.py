"""Page rendering, and resizing images so Claude never resizes them (§C.1)."""

from __future__ import annotations

import io
import math
from pathlib import Path

import numpy as np
import pymupdf
from PIL import Image

MAX_EDGE_PX = 2576     # Claude 5.5 high-resolution tier
MAX_IMAGE_TOKENS = 4784


def image_tokens(w: int, h: int) -> int:
    return math.ceil(w / 28) * math.ceil(h / 28)


def fits_limits(w: int, h: int) -> bool:
    return max(w, h) <= MAX_EDGE_PX and image_tokens(w, h) <= MAX_IMAGE_TOKENS


def target_size(w: int, h: int, long_edge: int) -> tuple[int, int]:
    """Largest aspect-preserving size with long edge <= long_edge that also fits the API limits."""
    scale = min(1.0, long_edge / max(w, h))
    nw, nh = max(1, int(w * scale)), max(1, int(h * scale))
    while not fits_limits(nw, nh):
        scale *= 0.97
        nw, nh = max(1, int(w * scale)), max(1, int(h * scale))
    return nw, nh


def render_page(page: pymupdf.Page, dpi: int, out: Path | None = None) -> tuple[bytes, int, int]:
    pix = page.get_pixmap(dpi=dpi)
    png = pix.tobytes("png")
    if out is not None:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(png)
    return png, pix.width, pix.height


def image_for_claude(png_path: Path, long_edge: int) -> tuple[bytes, int, int]:
    """Return PNG bytes resized to fit `long_edge` and the API limits, plus the sent size."""
    with Image.open(png_path) as im:
        im = im.convert("RGB")
        w, h = im.size
        nw, nh = target_size(w, h, long_edge)
        if (nw, nh) != (w, h):
            im = im.resize((nw, nh), Image.LANCZOS)
        buf = io.BytesIO()
        im.save(buf, format="PNG", optimize=True)
        return buf.getvalue(), nw, nh


def crop_region(png_path: Path, bbox_pt: list[float], page_w_pt: float, page_h_pt: float, out: Path, pad_pt: float = 8) -> None:
    with Image.open(png_path) as im:
        sx, sy = im.width / page_w_pt, im.height / page_h_pt
        x0, y0, x1, y1 = bbox_pt
        box = (max(0, int((x0 - pad_pt) * sx)), max(0, int((y0 - pad_pt) * sy)),
               min(im.width, int((x1 + pad_pt) * sx)), min(im.height, int((y1 + pad_pt) * sy)))
        if box[2] - box[0] < 4 or box[3] - box[1] < 4:
            return
        out.parent.mkdir(parents=True, exist_ok=True)
        im.crop(box).save(out, format="PNG")


def pixel_std(png: bytes) -> float:
    with Image.open(io.BytesIO(png)) as im:
        arr = np.asarray(im.convert("L"), dtype=np.float32)
    return float(arr.std())
