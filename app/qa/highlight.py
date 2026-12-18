"""Draw a query's evidence boxes on a page image (GET .../pages/{n}/image?highlight={query_id})."""

from __future__ import annotations

import io

from PIL import Image, ImageDraw

from app.errors import AppError
from app.storage import files, repo


def draw_evidence(doc_id: str, page: int, query_id: str) -> bytes:
    q = repo.get_query(query_id)
    if not q or q["doc_id"] != doc_id:
        raise AppError("QUERY_NOT_FOUND", f"No query {query_id} for this document.", 404)
    prow = repo.get_page(doc_id, page)
    with Image.open(files.page_png(doc_id, page)) as im:
        im = im.convert("RGB")
        draw = ImageDraw.Draw(im, "RGBA")
        sx, sy = im.width / prow["width_pt"], im.height / prow["height_pt"]
        for i, ev in enumerate(q["response"].get("evidence", [])):
            if ev.get("page") != page or not ev.get("bbox"):
                continue
            x0, y0, x1, y1 = ev["bbox"]
            color = (220, 40, 40, 255) if ev.get("verified") else (240, 160, 0, 255)
            draw.rectangle([x0 * sx - 3, y0 * sy - 3, x1 * sx + 3, y1 * sy + 3], outline=color, width=4,
                           fill=color[:3] + (40,))
            draw.text((x0 * sx, max(0, y0 * sy - 16)), f"E{i + 1}", fill=color)
        buf = io.BytesIO()
        im.save(buf, format="PNG")
        return buf.getvalue()
