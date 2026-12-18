"""A fake LLM for unit tests: returns scripted structured outputs, no network."""

from __future__ import annotations

from typing import Callable

from app.llm.client import CallRecord


class FakeLLM:
    def __init__(self, responder: Callable[[str, type, list[dict]], object]):
        self.responder = responder
        self.calls: list[dict] = []

    box_instruction = "Give `box` as [ymin, xmin, ymax, xmax] normalised to 0-1000."

    def ping(self):
        return True

    def quota(self):
        return []

    def pt_to_box(self, bbox_pt, image_w, image_h, page_w_pt, page_h_pt):
        x0, y0, x1, y1 = bbox_pt
        return [round(y0 / page_h_pt * 1000), round(x0 / page_w_pt * 1000),
                round(y1 / page_h_pt * 1000), round(x1 / page_w_pt * 1000)]

    def box_to_pt(self, box, image_w, image_h, page_w_pt, page_h_pt):
        ymin, xmin, ymax, xmax = box
        return [xmin / 1000 * page_w_pt, ymin / 1000 * page_h_pt, xmax / 1000 * page_w_pt, ymax / 1000 * page_h_pt]

    def structured(self, *, model, purpose, system, content, output_format, max_tokens, effort, calls=None,
                   cache_system=False, deadline=None):
        self.calls.append({"model": model, "purpose": purpose, "content": content, "format": output_format.__name__})
        out = self.responder(purpose, output_format, content)
        if isinstance(out, Exception):
            raise out
        rec = CallRecord(model=model, purpose=purpose, provider="fake", input_tokens=1000, output_tokens=200,
                         cost_usd=0.004)
        if calls is not None:
            calls.add(rec)
        return out


def element_ids_in(content: list[dict]) -> list[str]:
    import re

    ids = []
    for block in content:
        if block.get("type") == "text":
            ids.extend(re.findall(r"\[(e_[0-9a-f]{4}_\d{3}_\d{3})\]", block["text"]))
    return ids


def text_of(content: list[dict]) -> str:
    return "\n".join(b["text"] for b in content if b.get("type") == "text")
