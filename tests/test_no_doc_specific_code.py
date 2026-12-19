"""Generalisation guard: the application must contain no document-specific code.

Nothing under app/ or config/ may mention the evaluation documents, their names, people,
places or distinctive figures. Tests and eval/ are allowed to (they hold the ground truth).
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCANNED_DIRS = [ROOT / "app", ROOT / "config"]
SUFFIXES = {".py", ".md", ".yaml", ".yml", ".sql", ".json", ".txt", ".html"}

FORBIDDEN = [
    r"\bacme\b", r"meera", r"\bpune\b", r"klarixa", r"resnet", r"residual learning", r"\bimagenet\b", r"cifar",
    r"qc lab", r"plant a\b", r"plant b\b", r"distribution center", r"northeast",
    r"\b82\.5\b", r"\b19\.5\b", r"\b24\.75\b", r"\b92\.4\b", r"\b74\.1\b", r"\b3\.57\b", r"\b9\.6\b",
    r"acme_fy25",
]


def test_no_document_specific_terms_in_app():
    hits = []
    for base in SCANNED_DIRS:
        if not base.exists():
            continue
        for path in base.rglob("*"):
            if path.suffix.lower() not in SUFFIXES or "__pycache__" in path.parts:
                continue
            text = path.read_text(encoding="utf-8", errors="ignore").lower()
            for pat in FORBIDDEN:
                for m in re.finditer(pat, text):
                    line = text.count("\n", 0, m.start()) + 1
                    hits.append(f"{path.relative_to(ROOT)}:{line}: {pat}")
    assert not hits, "Document-specific content found:\n" + "\n".join(hits)
