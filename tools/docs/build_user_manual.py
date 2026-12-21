"""Build the App's downloadable user manual (PDF) from the manual's .docx - post269.

The manual's SOURCE is the Word document in the Workspace (``code-gen-agent-
documentation.docx`` in Soham's home folder; docs/RESTART.md "Docs out"). The App
serves only a PDF, as the unified console's STTM agent does: the header's "User manual"
button downloads ``ui/frontend/public/codegen-agent-user-manual.pdf`` (vite copies
public/ into dist/). Rebuild it whenever the .docx changes, then ``npm run build``:

    uv venv /tmp/t/manvenv --python 3.12
    uv pip install --python /tmp/t/manvenv/bin/python python-docx reportlab
    /tmp/t/manvenv/bin/python tools/docs/build_user_manual.py <manual.docx>

python-docx / reportlab are NOT project dependencies (the App never builds the PDF).
The text is copied as the .docx states it - headings, paragraphs, bullet / numbered
lists and tables, in document order; nothing is added. Byte-stable: reportlab's
``invariant`` mode (no creation date, a fixed document ID), so an unchanged .docx gives
an unchanged PDF. DejaVu Sans is embedded when installed (the manual's arrows and box
characters are not in Helvetica); else Helvetica, those characters as ASCII.
"""

from __future__ import annotations

import argparse
from pathlib import Path
from xml.sax.saxutils import escape

REPO = Path(__file__).resolve().parents[2]
OUT = REPO / "ui" / "frontend" / "public" / "codegen-agent-user-manual.pdf"
FONTS = Path("/usr/share/fonts/truetype/dejavu")
ASCII = {"─": "-", "►": ">", "→": "->", "—": "-", "–": "-", "·": "-"}


def _blocks(doc):
    """Paragraphs and tables in document order."""
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    for child in doc.element.body.iterchildren():
        tag = child.tag.rsplit("}", 1)[-1]
        if tag == "p":
            yield Paragraph(child, doc)
        elif tag == "tbl":
            yield Table(child, doc)


def build(source: Path, out: Path) -> bytes:
    import docx
    from reportlab import rl_config
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import inch
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import (
        ListFlowable,
        ListItem,
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )

    rl_config.invariant = 1
    if (FONTS / "DejaVuSans.ttf").is_file():
        pdfmetrics.registerFont(TTFont("Body", str(FONTS / "DejaVuSans.ttf")))
        pdfmetrics.registerFont(TTFont("Body-Bold", str(FONTS / "DejaVuSans-Bold.ttf")))
        pdfmetrics.registerFont(TTFont("Mono", str(FONTS / "DejaVuSansMono.ttf")))
        body, bold, mono, table = "Body", "Body-Bold", "Mono", {}
    else:
        body, bold, mono, table = "Helvetica", "Helvetica-Bold", "Courier", ASCII

    def text(value: str) -> str:
        for a, b in table.items():
            value = value.replace(a, b)
        return escape(value).replace("\n", "<br/>")

    base = getSampleStyleSheet()
    st = {
        "Title": ParagraphStyle("t", parent=base["Title"], fontName=bold, fontSize=20,
                                textColor=colors.HexColor("#003da5")),
        "Heading 1": ParagraphStyle("h1", parent=base["Heading1"], fontName=bold,
                                    fontSize=15, textColor=colors.HexColor("#003da5"),
                                    spaceBefore=12),
        "Heading 2": ParagraphStyle("h2", parent=base["Heading2"], fontName=bold,
                                    fontSize=12, spaceBefore=8),
        "Normal": ParagraphStyle("n", parent=base["BodyText"], fontName=body, fontSize=10,
                                 leading=13.5),
        "Mono": ParagraphStyle("m", parent=base["BodyText"], fontName=mono, fontSize=7.5,
                               leading=10),
        "Cell": ParagraphStyle("c", parent=base["BodyText"], fontName=body, fontSize=8.5,
                               leading=11),
        "Head": ParagraphStyle("hc", parent=base["BodyText"], fontName=bold, fontSize=8.5,
                               leading=11, textColor=colors.white),
    }
    story: list = []
    pending: list[tuple[str, str]] = []      # a run of list paragraphs: (kind, text)

    def flush() -> None:
        if not pending:
            return
        kind = pending[0][0]
        items = [ListItem(Paragraph(text(t), st["Normal"]), leftIndent=14)
                 for _k, t in pending]
        story.append(ListFlowable(items, bulletType="1" if kind == "number" else "bullet",
                                  start=None if kind == "number" else "•",
                                  leftIndent=14, bulletFontName=body, bulletFontSize=9))
        story.append(Spacer(1, 4))
        pending.clear()

    width = letter[0] - 1.6 * inch
    for block in _blocks(docx.Document(str(source))):
        if hasattr(block, "rows"):
            flush()
            rows = [[Paragraph(text(c.text), st["Head" if r == 0 else "Cell"])
                     for c in row.cells] for r, row in enumerate(block.rows)]
            n = max(len(r) for r in rows)
            widths = [width / n] * n if n != 2 else [width * 0.3, width * 0.7]
            if n == 3:
                widths = [width * 0.2, width * 0.65, width * 0.15]
            tbl = Table(rows, colWidths=widths, repeatRows=1)
            tbl.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#003da5")),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#c9d4ea")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white,
                                                      colors.HexColor("#f3f6fb")]),
            ]))
            story += [tbl, Spacer(1, 8)]
            continue
        value = block.text
        if not value.strip():
            continue
        style = block.style.name if block.style is not None else "Normal"
        if style.startswith("List Bullet"):
            if pending and pending[0][0] != "bullet":
                flush()
            pending.append(("bullet", value))
            continue
        if style.startswith("List Number"):
            if pending and pending[0][0] != "number":
                flush()
            pending.append(("number", value))
            continue
        flush()
        if "──" in value or "►" in value:
            story.append(Paragraph(text(value).replace(" ", "&nbsp;"), st["Mono"]))
        else:
            story.append(Paragraph(text(value), st.get(style, st["Normal"])))
    flush()

    out.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(str(out), pagesize=letter, leftMargin=0.8 * inch,
                            rightMargin=0.8 * inch, topMargin=0.8 * inch,
                            bottomMargin=0.8 * inch,
                            title="CodeGen Data Engineer Agent: User Manual",
                            author="", subject="", creator="", producer="")
    doc.build(story)
    return out.read_bytes()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("docx", type=Path)
    ap.add_argument("--out", type=Path, default=OUT)
    args = ap.parse_args()
    data = build(args.docx, args.out)
    print(f"{args.out.relative_to(REPO) if args.out.is_relative_to(REPO) else args.out}: "
          f"{len(data)} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
