"""Fetch the real public evaluation PDF (PLAN.md §I.1): He et al., "Deep Residual Learning for Image Recognition",
arXiv:1512.03385 (~0.8 MB). It is not committed; the R* questions are skipped until it is present.

    python -m eval.fetch_docs
"""

from __future__ import annotations

import sys
from pathlib import Path

import httpx

URL = "https://arxiv.org/pdf/1512.03385v1"
TARGET = Path(__file__).parent / "docs" / "resnet.pdf"


def main() -> int:
    if TARGET.exists():
        print(f"already present: {TARGET}")
        return 0
    r = httpx.get(URL, follow_redirects=True, timeout=60, headers={"User-Agent": "docintel-eval/1.0"})
    r.raise_for_status()
    if not r.content.startswith(b"%PDF"):
        print("download is not a PDF", file=sys.stderr)
        return 1
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    TARGET.write_bytes(r.content)
    print(f"saved {TARGET} ({len(r.content) / 1e6:.2f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
