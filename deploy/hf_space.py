"""Deploy this repository to a Hugging Face Space (Docker SDK).

Docker Spaces need a Hugging Face PRO subscription (as of December 2026, creating one on a free
account returns 402 Payment Required). For a free demo, use deploy/serve_public.py instead.

Usage (after `hf auth login` with a token that has write access):

    uv run python deploy/hf_space.py                      # creates or updates <your-username>/doc-intel
    uv run python deploy/hf_space.py --space you/my-name  # a different Space name

What it does:
  1. Checks that you are signed in to Hugging Face (it never prints your token).
  2. Creates the Space if it does not exist yet (public, Docker SDK).
  3. Uploads the files that git tracks, with a README that starts with the Space's
     configuration block (sdk: docker, app_port: 8000).

What it does NOT do: set secrets. Add them yourself in the Space's
Settings -> "Variables and secrets":
  GEMINI_API_KEY  your Google AI Studio key
  API_KEY         an access code of your choice; the web page and the API require it
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

FRONT_MATTER = """---
title: Multimodal Document Intelligence Engine
emoji: 📄
colorFrom: green
colorTo: blue
sdk: docker
app_port: 8000
pinned: false
short_description: Ask questions about PDFs; answers cite pages and evidence
---

"""


def tracked_files() -> list[str]:
    out = subprocess.run(["git", "ls-files"], cwd=ROOT, check=True, capture_output=True, text=True).stdout
    return [line for line in out.splitlines() if line.strip()]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--space", help="Space id as <user>/<name> (default: <your-username>/doc-intel)")
    args = parser.parse_args()

    from huggingface_hub import HfApi

    api = HfApi()
    try:
        user = api.whoami()["name"]
    except Exception:  # noqa: BLE001 - any auth failure means the same thing here
        print("Not signed in to Hugging Face. Run `hf auth login` (with a write token) and try again.")
        return 1
    space = args.space or f"{user}/doc-intel"

    url = api.create_repo(space, repo_type="space", space_sdk="docker", visibility="public", exist_ok=True)
    print(f"Space: {url}")

    with tempfile.TemporaryDirectory(prefix="hf_space_") as tmp:
        staging = Path(tmp)
        for rel in tracked_files():
            src = ROOT / rel
            if not src.is_file():
                continue
            dst = staging / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
        readme = staging / "README.md"
        readme.write_text(FRONT_MATTER + readme.read_text(encoding="utf-8"), encoding="utf-8")
        commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True,
                                text=True).stdout.strip()
        api.upload_folder(repo_id=space, repo_type="space", folder_path=staging,
                          commit_message=f"Deploy {commit or 'working tree'}")

    print(f"Uploaded. The Space builds the Docker image now (first build takes several minutes): "
          f"https://huggingface.co/spaces/{space}")
    print("If you haven't yet, add the secrets GEMINI_API_KEY and API_KEY in the Space's Settings.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
