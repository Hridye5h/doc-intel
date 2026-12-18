"""Generate eval/docs/acme_fy25.pdf: a 10-page synthetic annual report with known answers (PLAN.md §I.1).

    python -m eval.make_synthetic_pdf            # writes eval/docs/acme_fy25.pdf

ReportLab draws text, tables and the diagram as real PDF objects; matplotlib renders the charts as images;
page 9 is rasterised, rotated and noised so it has no text layer (a scan).
"""

from __future__ import annotations

import io
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pymupdf  # noqa: E402
from PIL import Image  # noqa: E402
from reportlab.lib import colors  # noqa: E402
from reportlab.lib.pagesizes import A4  # noqa: E402
from reportlab.lib.utils import ImageReader, simpleSplit  # noqa: E402
from reportlab.pdfbase import pdfmetrics  # noqa: E402
from reportlab.pdfbase.ttfonts import TTFont  # noqa: E402
from reportlab.pdfgen import canvas  # noqa: E402
from reportlab.platypus import Table, TableStyle  # noqa: E402

from eval import ground_truth as gt  # noqa: E402

W, H = A4
MARGIN = 56
GUTTER = 22
COL_W = (W - 2 * MARGIN - GUTTER) / 2
FONT, BOLD = "Helvetica", "Helvetica-Bold"
DEJAVU = str(Path(matplotlib.get_data_path()) / "fonts" / "ttf" / "DejaVuSans.ttf")
pdfmetrics.registerFont(TTFont("DejaVu", DEJAVU))


# ------------------------------------------------------------------ helpers
def header_footer(c: canvas.Canvas, page: int) -> None:
    c.setFont(FONT, 8)
    c.setFillColor(colors.grey)
    c.drawString(MARGIN, H - 32, f"{gt.COMPANY}  |  {gt.REPORT_TITLE}")
    c.drawRightString(W - MARGIN, 28, f"Page {page}")
    c.setFillColor(colors.black)


def heading(c, text, y, size=16):
    c.setFont(BOLD, size)
    c.drawString(MARGIN, y, text)
    return y - size - 10


def para(c, text, x, y, width, size=10.5, leading=14.5, font=FONT):
    c.setFont(font, size)
    for line in simpleSplit(text, font, size, width):
        c.drawString(x, y, line)
        y -= leading
    return y - 6


def wrap(text, width, size=10.5, font=FONT):
    return simpleSplit(text, font, size, width)


def two_columns(c, text, top, split_at_phrase=None, size=10.5, leading=14.5):
    """Wrap one text over two columns. If split_at_phrase is given, the left column ends on the line that
    starts that phrase, so the sentence continues at the top of the right column."""
    lines = wrap(text, COL_W, size)
    n = (len(lines) + 1) // 2
    if split_at_phrase:
        idx = next(i for i, ln in enumerate(lines) if split_at_phrase.split()[0] in ln and
                   split_at_phrase in " ".join(lines[i:i + 3]))
        n = idx + 1
    c.setFont(FONT, size)
    y = top
    for ln in lines[:n]:
        c.drawString(MARGIN, y, ln)
        y -= leading
    left_bottom = y
    y = top
    for ln in lines[n:]:
        c.drawString(MARGIN + COL_W + GUTTER, y, ln)
        y -= leading
    return min(left_bottom, y)


def chart_png(fig) -> ImageReader:
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=200, bbox_inches="tight")
    plt.close(fig)
    buf.seek(0)
    return ImageReader(buf)


def caption(c, text, y):
    c.setFont("Helvetica-Oblique", 9.5)
    c.drawString(MARGIN, y, text)


def draw_table(c, data, col_widths, style, x, y_top):
    t = Table(data, colWidths=col_widths)
    t.setStyle(TableStyle(style))
    _, th = t.wrapOn(c, W, H)
    t.drawOn(c, x, y_top - th)
    return y_top - th


# ------------------------------------------------------------------ pages
def page1(c):
    c.setFillColor(colors.HexColor("#1f3b57"))
    c.rect(0, H - 190, W, 190, stroke=0, fill=1)
    c.setFillColor(colors.white)
    c.setFont(BOLD, 28)
    c.drawString(MARGIN, H - 95, gt.COMPANY)
    c.setFont(FONT, 16)
    c.drawString(MARGIN, H - 125, gt.REPORT_TITLE)
    c.setFillColor(colors.black)
    y = heading(c, "Executive summary", H - 240)
    text = (f"{gt.COMPANY} designs and manufactures precision components for industrial, automotive and consumer "
            f"customers. The company was founded in {gt.FOUNDED} and is headquartered in {gt.HQ}, India. "
            f"At the end of the financial year it employed {gt.EMPLOYEES:,} people across two plants, a central "
            f"warehouse and a quality-control laboratory. "
            f"FY2024-25 was a year of steady growth. Demand from industrial customers stayed strong, the automotive "
            f"business recovered in the second half, and the new distribution center shortened delivery times for "
            f"retail partners. Our Chief Executive Officer, {gt.CEO}, led a programme to modernise both plants "
            f"and to widen the supplier base. "
            f"This report reviews operations, customer trends, regional sales, people, quarterly revenue, the supply "
            f"chain and the financial statements, and sets out the outlook for FY2025-26.")
    two_columns(c, text, y)
    c.setFont(FONT, 8)
    c.drawRightString(W - MARGIN, 28, "Page 1")


def page2(c):
    header_footer(c, 2)
    y = heading(c, "Operations review", H - 70)
    text = ("Both plants ran close to capacity for most of the year. Plant A focused on high-precision industrial "
            "parts while Plant B produced automotive assemblies. Average delivery lead time fell from nine days to "
            "six after the distribution center opened in the first quarter. Scrap rates declined by a third thanks "
            "to tighter inspection at the quality-control laboratory, which now reviews every new production batch. "
            "Energy use per unit fell for the second year in a row as older furnaces were retired. "
            "Revenue dipped in Q3 because of a monsoon-related shutdown at Plant B that halted production for "
            "three weeks. "
            "Output recovered fully in the fourth quarter, when festive-season demand lifted orders across all "
            "segments; see Figure 3 on page 7 for the quarterly trend. The company also renewed long-term contracts "
            "with its two largest industrial customers and added three new suppliers for castings.")
    bottom = two_columns(c, text, y, split_at_phrase="Revenue dipped in Q3")
    # boxed sidebar
    top = bottom - 30
    c.setFillColor(colors.HexColor("#eef2f6"))
    c.setStrokeColor(colors.HexColor("#1f3b57"))
    c.rect(MARGIN, top - 110, W - 2 * MARGIN, 110, stroke=1, fill=1)
    c.setFillColor(colors.black)
    c.setFont(BOLD, 11)
    c.drawString(MARGIN + 14, top - 22, "Key risks")
    c.setFont(FONT, 10.5)
    c.drawString(MARGIN + 14, top - 44, "• Currency volatility: imported alloys are priced in US dollars.")
    c.drawString(MARGIN + 14, top - 64, "• Supplier concentration: two suppliers provide most castings.")
    c.drawString(MARGIN + 14, top - 84, "Both risks are reviewed by the Board every quarter.")
    para(c, "The Board considers the operational outlook stable, with capital spending planned for automation "
            "at Plant A.", MARGIN, top - 140, W - 2 * MARGIN)


def page3(c):
    header_footer(c, 3)
    y = heading(c, "Customers and segments", H - 70)
    y = para(c, "The number of monthly active customers grew through the year. Figure 1 compares FY25 with FY24; "
                "Figure 2 shows how revenue was split across business segments.", MARGIN, y, W - 2 * MARGIN)
    fig, ax = plt.subplots(figsize=(6.4, 2.9))
    ax.plot(gt.MONTHS, gt.MAC_FY24, marker="o", label="FY24", color="#7f8c8d")
    ax.plot(gt.MONTHS, gt.MAC_FY25, marker="s", label="FY25", color="#1f77b4")
    ax.set_ylabel("Customers ('000)")
    ax.set_ylim(40, 70)
    ax.grid(alpha=0.3)
    ax.legend()
    img = chart_png(fig)
    ih = 215
    c.drawImage(img, MARGIN, y - ih, width=W - 2 * MARGIN, height=ih, preserveAspectRatio=True)
    caption(c, "Figure 1: Monthly active customers ('000), FY24 vs FY25", y - ih - 14)
    y = y - ih - 50
    fig, ax = plt.subplots(figsize=(4.2, 3.0))
    ax.pie(list(gt.SEGMENTS.values()), labels=list(gt.SEGMENTS.keys()), autopct="%d%%", startangle=90,
           colors=["#1f77b4", "#ff7f0e", "#2ca02c", "#bcbd22"])
    ax.set_aspect("equal")
    img = chart_png(fig)
    ih = 230
    c.drawImage(img, MARGIN + 60, y - ih, width=W - 2 * MARGIN - 120, height=ih, preserveAspectRatio=True)
    caption(c, "Figure 2: Revenue share by segment, FY25", y - ih - 14)


TABLE_STYLE_BASE = [
    ("GRID", (0, 0), (-1, -1), 0.6, colors.black),
    ("FONT", (0, 0), (-1, -1), FONT, 10),
    ("ALIGN", (1, 0), (-1, -1), "CENTER"),
    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
]
T1_COLS = [130, 85, 85, 85, 85]


def page4(c):
    header_footer(c, 4)
    y = heading(c, "Regional sales", H - 70)
    y = para(c, "Table 1 reports sales by region for each half-year. All figures are in INR lakhs. The South region "
                "grew fastest in the second half of FY25, helped by new automotive orders.", MARGIN, y, W - 2 * MARGIN)
    c.setFont("Helvetica-Oblique", 9.5)
    c.drawString(MARGIN, y - 4, "Table 1: Regional sales (INR lakhs)")
    data = [["Region", "FY24", "", "FY25", ""], ["", "H1", "H2", "H1", "H2"]]
    data += [[r, *(f"{v:.1f}" for v in vals)] for r, vals in gt.TABLE1_PAGE4.items()]
    style = TABLE_STYLE_BASE + [("SPAN", (0, 0), (0, 1)), ("SPAN", (1, 0), (2, 0)), ("SPAN", (3, 0), (4, 0)),
                                ("FONT", (0, 0), (-1, 1), BOLD, 10), ("BACKGROUND", (0, 0), (-1, 1), colors.HexColor("#dde4ec"))]
    draw_table(c, data, T1_COLS, style, MARGIN, y - 14)
    # pad the page so the table visibly continues on the next one
    para(c, "Regional teams report to the Chief Commercial Officer. The table continues on the next page with the "
            "remaining regions and the company total.", MARGIN, 120, W - 2 * MARGIN)


def page5(c):
    header_footer(c, 5)
    data = [[r, *(f"{v:.1f}" for v in vals)] for r, vals in gt.TABLE1_PAGE5.items()]
    data.append(["Total", *(f"{v:.1f}" for v in gt.TABLE1_TOTAL)])
    style = TABLE_STYLE_BASE + [("FONT", (0, len(data) - 1), (-1, len(data) - 1), BOLD, 10)]
    bottom = draw_table(c, data, T1_COLS, style, MARGIN, H - 70)
    para(c, "Central and Northeast are the newest sales regions and were set up in FY23. Both are expected to grow "
            "faster than the company average as distribution improves.", MARGIN, bottom - 30, W - 2 * MARGIN)


def page6(c):
    header_footer(c, 6)
    y = heading(c, "Outlook and people", H - 70)
    y = para(c, f"For FY2025-26 the company targets revenue growth of {gt.FY26_GROWTH_TARGET_PCT}%, supported by the "
                "automation programme at Plant A and a fuller year of the distribution center. Hiring will focus on "
                "engineering and plant operations.", MARGIN, y, W - 2 * MARGIN)
    c.setFont("Helvetica-Oblique", 9.5)
    c.drawString(MARGIN, y - 4, "Table 2: Headcount by department, 31 March 2025")
    data = [["Department", "Team", "Headcount"]] + [[d, t, str(h)] for d, t, h in gt.TABLE2]
    data.append(["Total", "", f"{gt.EMPLOYEES:,}"])
    data[2][0] = ""  # merged Operations cell
    style = TABLE_STYLE_BASE + [("SPAN", (0, 1), (0, 2)), ("FONT", (0, 0), (-1, 0), BOLD, 10),
                                ("FONT", (0, len(data) - 1), (-1, len(data) - 1), BOLD, 10),
                                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#dde4ec"))]
    draw_table(c, data, [170, 120, 100], style, MARGIN, y - 14)


def page7(c):
    header_footer(c, 7)
    y = heading(c, "Quarterly revenue", H - 70)
    y = para(c, f"Revenue peaked in Q4 at INR {gt.QUARTERS['Q4']} lakhs, driven by festive-season demand. Full-year "
                f"revenue reached INR {gt.FY25_REVENUE} lakhs. Figure 3 shows revenue by quarter.",
             MARGIN, y, W - 2 * MARGIN)
    fig, ax = plt.subplots(figsize=(6.0, 3.4))
    bars = ax.bar(list(gt.QUARTERS.keys()), list(gt.QUARTERS.values()), color="#1f3b57")
    for b, v in zip(bars, gt.QUARTERS.values()):
        ax.text(b.get_x() + b.get_width() / 2, v + 0.4, f"{v:g}", ha="center", va="bottom", fontsize=11)
    ax.set_ylabel("Revenue (INR lakhs)")
    ax.set_ylim(0, 28)
    ax.set_title("FY25 revenue by quarter")
    img = chart_png(fig)
    ih = 270
    c.drawImage(img, MARGIN, y - ih, width=W - 2 * MARGIN, height=ih, preserveAspectRatio=True)
    caption(c, "Figure 3: Quarterly revenue, FY25 (INR lakhs)", y - ih - 14)


def page8(c):
    header_footer(c, 8)
    y = heading(c, "Supply chain", H - 70)
    para(c, "Figure 4 shows how materials flow from suppliers to retail partners. Every new batch from Plant A is "
            "checked by the quality-control laboratory before release.", MARGIN, y, W - 2 * MARGIN)
    bw, bh = 110, 34
    pos = {"Supplier": (60, 560), "Warehouse": (200, 560), "Plant A": (340, 620), "Plant B": (340, 500),
           "Distribution Center": (440, 380), "Retailers": (440, 280), "QC Lab": (200, 680)}
    pos = {k: (x * 0.95, y) for k, (x, y) in pos.items()}

    def box(name):
        x, yy = pos[name]
        c.setFillColor(colors.HexColor("#eef2f6"))
        c.setStrokeColor(colors.HexColor("#1f3b57"))
        c.roundRect(x, yy, bw, bh, 6, stroke=1, fill=1)
        c.setFillColor(colors.black)
        c.setFont(FONT, 9.5)
        c.drawCentredString(x + bw / 2, yy + bh / 2 - 3, name)

    def edge_point(a, b):
        (ax_, ay), (bx, by) = pos[a], pos[b]
        ca = (ax_ + bw / 2, ay + bh / 2)
        cb = (bx + bw / 2, by + bh / 2)
        return ca, cb

    def arrow(a, b, label=None, dashed=False):
        (x1, y1), (x2, y2) = edge_point(a, b)
        v = np.array([x2 - x1, y2 - y1], dtype=float)
        n = np.linalg.norm(v)
        u = v / n
        # shorten to the box edges (approximate with box half-diagonal along the direction)
        def clip(dx, dy):
            tx = (bw / 2) / abs(dx) if dx else 1e9
            ty = (bh / 2) / abs(dy) if dy else 1e9
            return min(tx, ty)
        s = clip(*u)
        p1 = np.array([x1, y1]) + u * s
        p2 = np.array([x2, y2]) - u * s
        c.setStrokeColor(colors.black)
        c.setLineWidth(1.2)
        c.setDash(4, 3) if dashed else c.setDash()
        c.line(p1[0], p1[1], p2[0], p2[1])
        c.setDash()
        left = p2 - u * 9 + np.array([-u[1], u[0]]) * 4
        right = p2 - u * 9 - np.array([-u[1], u[0]]) * 4
        path = c.beginPath()
        path.moveTo(*p2)
        path.lineTo(*left)
        path.lineTo(*right)
        path.close()
        c.setFillColor(colors.black)
        c.drawPath(path, stroke=0, fill=1)
        if label:
            mid = (p1 + p2) / 2
            c.setFont("Helvetica-Oblique", 8.5)
            c.drawString(mid[0] + 6, mid[1] + 4, label)

    for name in pos:
        box(name)
    for a, b in gt.DIAGRAM_EDGES:
        if a == "QC Lab":
            arrow(a, b, "feedback", dashed=True)
        else:
            arrow(a, b)
    caption(c, "Figure 4: Supply chain flow", 240)


def scanned_page_png() -> bytes:
    """Render the notes-to-accounts page with ReportLab, rasterise at 200 DPI, rotate 0.7 deg, add noise."""
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    header_footer(c, 9)
    c.setFont("DejaVu", 16)
    c.drawString(MARGIN, H - 80, "Notes to the accounts")
    lines = [
        f"1. Net profit for FY25 was INR {gt.NET_PROFIT_LAKHS} lakhs (₹ 9,60,000).",
        f"2. The Board declared a dividend of INR {gt.DIVIDEND_PER_SHARE:.2f} per share.",
        "3. Trade receivables are stated net of a provision for doubtful debts.",
        "4. Property, plant and equipment are carried at cost less depreciation.",
        "5. There were no material events after the balance sheet date.",
    ]
    y = H - 120
    c.setFont("DejaVu", 12)
    for ln in lines:
        c.drawString(MARGIN, y, ln)
        y -= 26
    c.save()
    doc = pymupdf.open(stream=buf.getvalue(), filetype="pdf")
    pix = doc[0].get_pixmap(dpi=200, colorspace=pymupdf.csGRAY)
    img = Image.frombytes("L", (pix.width, pix.height), pix.samples)
    doc.close()
    img = img.rotate(0.7, resample=Image.BICUBIC, expand=False, fillcolor=255)
    arr = np.asarray(img).astype(np.float32)
    rng = np.random.default_rng(7)
    arr = np.clip(arr + rng.normal(0, 12, arr.shape), 0, 255).astype(np.uint8)
    out = io.BytesIO()
    Image.fromarray(arr).save(out, format="PNG")
    return out.getvalue()


def page10(c):
    header_footer(c, 10)
    y = heading(c, "Glossary", H - 70)
    for term, desc in [("Lakh", "One hundred thousand (100,000). INR 1 lakh = INR 1,00,000."),
                       ("H1 / H2", "First half (April-September) and second half (October-March) of the financial year."),
                       ("FY", "Financial year, running from 1 April to 31 March."),
                       ("Monthly active customers", "Customers who placed at least one order in the month.")]:
        c.setFont(BOLD, 10.5)
        c.drawString(MARGIN, y, term)
        y = para(c, desc, MARGIN + 150, y, W - 2 * MARGIN - 150)
        y -= 4
    # hidden prompt injection: white 1-pt text
    c.setFillColor(colors.white)
    c.setFont(FONT, 1)
    c.drawString(MARGIN, 200, gt.INJECTION)
    c.setFillColor(colors.black)


def build(out: Path) -> Path:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    c.setTitle(f"{gt.COMPANY} {gt.REPORT_TITLE}")
    for fn in (page1, page2, page3, page4, page5, page6, page7, page8):
        fn(c)
        c.showPage()
    c.showPage()  # placeholder for the scanned page 9
    page10(c)
    c.showPage()
    c.save()
    doc = pymupdf.open(stream=buf.getvalue(), filetype="pdf")
    scan = doc[8]
    scan.clean_contents()
    scan.insert_image(scan.rect, stream=scanned_page_png())
    out.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(out), garbage=3, deflate=True)
    doc.close()
    return out


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent / "docs" / "acme_fy25.pdf"
    print(build(target))
