"""Small generic PDFs for unit tests (not the evaluation documents)."""

from __future__ import annotations

import pymupdf

LEFT_COL = ("The northern warehouse expanded its loading capacity during spring. Engineers replaced the old conveyor "
            "with a modular system that ends")
RIGHT_COL = ("in a single sorting hall, which reduced handling time considerably. Staff training followed in summer "
             "and the facility reached full output by autumn.")


def two_column_pdf() -> bytes:
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((60, 40), "Quarterly Operations Bulletin", fontsize=9)          # running header
    page.insert_text((60, 100), "Operations Review", fontsize=20)                     # heading
    page.insert_textbox(pymupdf.Rect(60, 130, 285, 400), LEFT_COL * 2, fontsize=11)
    page.insert_textbox(pymupdf.Rect(310, 130, 535, 400), RIGHT_COL * 2, fontsize=11)
    page.draw_rect(pymupdf.Rect(60, 450, 535, 560), color=(0, 0, 0), fill=(0.9, 0.9, 0.9))
    page.insert_textbox(pymupdf.Rect(70, 460, 525, 550), "Key notes: inventory accuracy improved; two suppliers added.",
                        fontsize=11)
    page.insert_text((290, 815), "1", fontsize=9)                                      # page number footer
    page2 = doc.new_page(width=595, height=842)
    page2.insert_text((60, 40), "Quarterly Operations Bulletin", fontsize=9)
    page2.insert_textbox(pymupdf.Rect(60, 100, 535, 400),
                         "Second page text about logistics partners and delivery schedules. " * 6, fontsize=11)
    page2.insert_text((290, 815), "2", fontsize=9)
    data = doc.tobytes()
    doc.close()
    return data


def scanned_pdf() -> bytes:
    """One digital page + one image-only page (rendered text)."""
    src = pymupdf.open()
    p = src.new_page(width=595, height=842)
    p.insert_textbox(pymupdf.Rect(60, 80, 535, 400),
                     "Notes on accounts. Interest income for the year was 4,250 units. Depreciation rose by 12 percent.",
                     fontsize=16)
    pix = p.get_pixmap(dpi=150)
    doc = pymupdf.open()
    d = doc.new_page(width=595, height=842)
    d.insert_textbox(pymupdf.Rect(60, 80, 535, 400), "This first page has a normal text layer. " * 5, fontsize=11)
    s = doc.new_page(width=595, height=842)
    s.insert_image(s.rect, pixmap=pix)
    data = doc.tobytes()
    doc.close()
    src.close()
    return data
