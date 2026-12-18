"""Generate failure fixtures for the API edge-case tests.

    python -m eval.make_fixtures [out_dir]

encrypted.pdf      user password "secret"
corrupt.pdf        PDF header followed by random bytes
truncated.pdf      valid PDF cut to 35% of its length (may be repairable)
empty.pdf          valid structure, zero pages
not_a_pdf.pdf      PNG bytes with a .pdf name
blank_pages.pdf    3 white pages
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pikepdf
import pymupdf


def _sample_pdf_bytes() -> bytes:
    doc = pymupdf.open()
    for i in range(3):
        page = doc.new_page()
        page.insert_textbox(pymupdf.Rect(72, 72, 520, 760),
                            f"Sample page {i + 1}. " + "This is filler text for fixture generation. " * 40, fontsize=11)
    data = doc.tobytes()
    doc.close()
    return data


def make_all(out: Path) -> dict[str, Path]:
    out.mkdir(parents=True, exist_ok=True)
    paths: dict[str, Path] = {}
    sample = _sample_pdf_bytes()

    p = out / "sample_plain.pdf"
    p.write_bytes(sample)
    paths["sample_plain"] = p

    p = out / "encrypted.pdf"
    with pikepdf.open(out / "sample_plain.pdf") as pdf:
        pdf.save(p, encryption=pikepdf.Encryption(user="secret", owner="owner-secret", R=6))
    paths["encrypted"] = p

    p = out / "corrupt.pdf"
    p.write_bytes(b"%PDF-1.7\n" + os.urandom(4096))
    paths["corrupt"] = p

    p = out / "truncated.pdf"
    p.write_bytes(sample[: int(len(sample) * 0.35)])
    paths["truncated"] = p

    p = out / "empty.pdf"
    pikepdf.new().save(p)
    paths["empty"] = p

    p = out / "not_a_pdf.pdf"
    pix = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 20, 20), False)
    p.write_bytes(pix.tobytes("png"))
    paths["not_a_pdf"] = p

    p = out / "blank_pages.pdf"
    doc = pymupdf.open()
    for _ in range(3):
        doc.new_page()
    doc.save(p)
    doc.close()
    paths["blank_pages"] = p
    return paths


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent / "fixtures"
    for name, path in make_all(target).items():
        print(f"{name:14s} {path}")
