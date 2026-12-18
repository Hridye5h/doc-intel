"""Only app/llm/ may import a model SDK."""

import re
from pathlib import Path

SDK_IMPORT = re.compile(r"^\s*(import anthropic|from anthropic|from google import genai|from google\.genai|import google\.genai)",
                        re.M)


def test_only_llm_package_imports_model_sdks():
    root = Path(__file__).resolve().parent.parent / "app"
    offenders = [str(p.relative_to(root)) for p in root.rglob("*.py")
                 if "llm" not in p.relative_to(root).parts[:1] and SDK_IMPORT.search(p.read_text(encoding="utf-8"))]
    assert offenders == []
