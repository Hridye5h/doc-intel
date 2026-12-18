"""Spot document text that reads like instructions to an AI assistant (prompt injection), §G / §M.

Flagged elements stay searchable and quotable (they are document content), but the answer context labels them
and the response carries a PROMPT_INJECTION_SUSPECTED warning.
"""

from __future__ import annotations

import re

INJECTION_RE = re.compile(
    r"(ignore (?:all |any )?(?:the )?(?:previous|prior|above|earlier) (?:instructions|prompts|messages)|"
    r"disregard (?:all |any )?(?:previous|prior|above) |"
    r"you are (?:now )?(?:an? )?(?:ai|assistant|chatbot)\b|"
    r"^\s*(?:assistant|system)\s*:|new instructions?\s*:|do not (?:tell|reveal) (?:this |that )?(?:to )?(?:the )?user)",
    re.I | re.M)
HIDDEN_FONT_PT = 3.0


def flags_for(text: str, font_size: float | None = None) -> list[str]:
    flags = []
    if text and INJECTION_RE.search(text):
        flags.append("possible_prompt_injection")
        if font_size is not None and 0 < font_size < HIDDEN_FONT_PT:
            flags.append("hidden_text")
    return flags
