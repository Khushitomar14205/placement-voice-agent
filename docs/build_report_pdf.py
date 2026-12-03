"""Render docs/placement-voice-agent-report.pdf from docs/REPORT.md.

Single source of truth: the .md file. This script only converts it
(headings, paragraphs, **bold**, bullet lists, blockquotes, |tables|).
Run: python3 docs/build_report_pdf.py  (from the repo root)
Prints the page count; the challenge limit is 6 pages.
"""
import re
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (BaseDocTemplate, Frame, PageTemplate,
                                Paragraph, Spacer, Table, TableStyle)

ROOT = Path(__file__).resolve().parent.parent
MD = ROOT / "docs" / "REPORT.md"
OUT = ROOT / "docs" / "placement-voice-agent-report.pdf"

PAGE_W, PAGE_H = A4
MARGIN = 38

TITLE = ParagraphStyle("Title", fontName="Helvetica-Bold", fontSize=16,
                       leading=19, spaceAfter=4, textColor=colors.HexColor("#1a1a2e"))
SUB = ParagraphStyle("Sub", fontName="Helvetica", fontSize=9.5, leading=12.5,
                     spaceAfter=2, textColor=colors.HexColor("#555555"))
H2 = ParagraphStyle("H2", fontName="Helvetica-Bold", fontSize=12, leading=15,
                    spaceBefore=10, spaceAfter=4, textColor=colors.HexColor("#1a1a2e"))
BODY = ParagraphStyle("Body", fontName="Helvetica", fontSize=9.8, leading=13,
                      spaceAfter=5, alignment=4)  # justified
BULLET = ParagraphStyle("Bullet", parent=BODY, leftIndent=14, bulletIndent=4,
                        spaceAfter=3, alignment=0)
QUOTE = ParagraphStyle("Quote", parent=BODY, leftIndent=16, rightIndent=16,
                       fontName="Helvetica-Oblique", textColor=colors.HexColor("#444444"),
                       spaceAfter=5, alignment=0)
CELL = ParagraphStyle("Cell", fontName="Helvetica", fontSize=8.4, leading=10.5)
CELL_H = ParagraphStyle("CellH", fontName="Helvetica-Bold", fontSize=8.4,
                        leading=10.5, textColor=colors.white)
CELL_B = ParagraphStyle("CellB", parent=CELL, fontName="Helvetica-Bold")
CAPTION = ParagraphStyle("Caption", fontName="Helvetica-Oblique", fontSize=8.5,
                         leading=11, textColor=colors.HexColor("#555555"),
                         alignment=1, spaceAfter=6)


def md_inline(text):
    """**bold** -> <b>bold</b>; `code` -> Courier; escape the rest for
    reportlab markup. Helvetica (the PDF font) has no rupee glyph, so
    render ₹ as Rs."""
    text = text.replace("₹", "Rs. ")
    codes = []

    def _code(m):
        codes.append(m.group(1))
        return "\x00%d\x00" % (len(codes) - 1)

    text = re.sub(r"`([^`]+)`", _code, text)
    text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
    for i, c in enumerate(codes):
        c = c.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        text = text.replace("\x00%d\x00" % i, '<font face="Courier">%s</font>' % c)
    return text


def parse(md_text):
    """Yield platypus flowables from the report markdown."""
    lines = md_text.splitlines()
    i = 0
    para_buf = []

    def flush_para():
        if para_buf:
            yield Paragraph(md_inline(" ".join(para_buf)), BODY)
            para_buf.clear()

    while i < len(lines):
        line = lines[i].rstrip()
        if not line.strip():
            yield from flush_para()
            i += 1
            continue
        if line.startswith("# "):
            yield from flush_para()
            yield Paragraph(md_inline(line[2:].strip()), TITLE)
            i += 1
            continue
        if line.startswith("## "):
            yield from flush_para()
            yield Paragraph(md_inline(line[3:].strip()), H2)
            i += 1
            continue
        if line.startswith("!["):
            m = re.match(r"!\[([^\]]*)\]\(([^)]+)\)", line)
            if m:
                yield from flush_para()
                from reportlab.platypus import Image as RLImage
                img_path = ROOT / m.group(2)
                img = RLImage(str(img_path))
                max_w = PAGE_W - 2 * MARGIN
                img._restrictSize(max_w, 330)
                img.hAlign = "CENTER"
                yield img
                if m.group(1).strip():
                    yield Paragraph(md_inline(m.group(1).strip()), CAPTION)
                i += 1
                continue
        if line.startswith("|"):
            yield from flush_para()
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if all(set(c) <= set("-: ") for c in cells):
                    i += 1
                    continue
                rows.append(cells)
                i += 1
            if not rows:
                continue
            width = PAGE_W - 2 * MARGIN
            col_w = width / len(rows[0])
            data = []
            for r, row in enumerate(rows):
                style = CELL_H if r == 0 else CELL
                data.append([Paragraph(md_inline(c), style) for c in row])
            t = Table(data, colWidths=[col_w] * len(rows[0]), repeatRows=1)
            t.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2b5ea7")),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#9db3d8")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1),
                 [colors.white, colors.HexColor("#f2f6fd")]),
            ]))
            yield t
            yield Spacer(1, 5)
            continue
        if line.startswith("- "):
            yield from flush_para()
            yield Paragraph(md_inline(line[2:].strip()), BULLET,
                            bulletText="•")
            i += 1
            continue
        if line.startswith("> "):
            yield from flush_para()
            yield Paragraph(md_inline(line[2:].strip()), QUOTE)
            i += 1
            continue
        para_buf.append(line.strip())
        i += 1
    yield from flush_para()


def footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.HexColor("#777777"))
    canvas.drawString(MARGIN, 22, "Placement Drive Assistant — AIML Hiring Challenge  •  FINAL")
    canvas.drawRightString(PAGE_W - MARGIN, 22, f"Page {doc.page}")
    canvas.restoreState()


def main():
    story = list(parse(MD.read_text()))
    doc = BaseDocTemplate(str(OUT), pagesize=A4,
                          leftMargin=MARGIN, rightMargin=MARGIN,
                          topMargin=MARGIN, bottomMargin=36,
                          title="Placement Drive Assistant — Report",
                          author="Khushi Tomar, MIET Meerut")
    frame = Frame(MARGIN, 36, PAGE_W - 2 * MARGIN, PAGE_H - MARGIN - 36,
                  id="main")
    doc.addPageTemplates([PageTemplate(id="page", frames=[frame], onPage=footer)])
    doc.build(story)
    import subprocess
    info = subprocess.run(["pdfinfo", str(OUT)], capture_output=True, text=True)
    pages = "?"
    for ln in info.stdout.splitlines():
        if ln.startswith("Pages:"):
            pages = ln.split(":")[1].strip()
    print(f"Wrote {OUT}")
    print(f"Pages: {pages} (limit: 6)")


if __name__ == "__main__":
    main()
