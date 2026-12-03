#!/usr/bin/env python3
"""Build the paper-ready Korean P/W/S experiment tables PDF."""

from __future__ import annotations

import re
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.platypus import (
    LongTable,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    TableStyle,
)


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "docs" / "PAPER_EXPERIMENT_TABLES_KO.md"
OUTPUT = ROOT / "docs" / "paper-experiment-tables-ko.pdf"

PAGE_SIZE = landscape(A4)
SIDE_MARGIN = 1.25 * inch
TOP_MARGIN = 0.62 * inch
BOTTOM_MARGIN = 0.62 * inch
FRAME_WIDTH = PAGE_SIZE[0] - 2 * SIDE_MARGIN


def escape(text: str) -> str:
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def inline(text: str) -> str:
    text = escape(text.strip())
    text = re.sub(r"`([^`]+)`", r"<font name='HYGothic-Medium'>\1</font>", text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", text)
    return text


def make_styles():
    pdfmetrics.registerFont(UnicodeCIDFont("HYGothic-Medium"))
    pdfmetrics.registerFont(UnicodeCIDFont("HYSMyeongJo-Medium"))
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "KTitle",
            parent=base["Title"],
            fontName="HYGothic-Medium",
            fontSize=19,
            leading=25,
            textColor=colors.HexColor("#15263B"),
            alignment=TA_LEFT,
            spaceAfter=14,
        ),
        "h1": ParagraphStyle(
            "KH1",
            parent=base["Heading1"],
            fontName="HYGothic-Medium",
            fontSize=15,
            leading=20,
            textColor=colors.HexColor("#173F5F"),
            spaceBefore=10,
            spaceAfter=8,
        ),
        "h2": ParagraphStyle(
            "KH2",
            parent=base["Heading2"],
            fontName="HYGothic-Medium",
            fontSize=12,
            leading=16,
            textColor=colors.HexColor("#20639B"),
            spaceBefore=8,
            spaceAfter=6,
        ),
        "body": ParagraphStyle(
            "KBody",
            parent=base["BodyText"],
            fontName="HYSMyeongJo-Medium",
            fontSize=10,
            leading=14,
            textColor=colors.HexColor("#1F2933"),
            spaceAfter=6,
        ),
        "bullet": ParagraphStyle(
            "KBullet",
            parent=base["BodyText"],
            fontName="HYSMyeongJo-Medium",
            fontSize=10,
            leading=14,
            leftIndent=14,
            firstLineIndent=-9,
            bulletIndent=4,
            spaceAfter=3,
        ),
        "table_header": ParagraphStyle(
            "KTableHeader",
            fontName="HYGothic-Medium",
            fontSize=9,
            leading=11.5,
            textColor=colors.white,
            alignment=TA_CENTER,
        ),
        "table_cell": ParagraphStyle(
            "KTableCell",
            fontName="HYSMyeongJo-Medium",
            fontSize=9,
            leading=11.5,
            textColor=colors.HexColor("#1F2933"),
            alignment=TA_LEFT,
        ),
        "footer": ParagraphStyle(
            "KFooter",
            fontName="HYGothic-Medium",
            fontSize=9,
            leading=11,
            textColor=colors.HexColor("#5D6D7E"),
            alignment=TA_CENTER,
        ),
    }


def column_widths(rows: list[list[str]]) -> list[float]:
    ncols = len(rows[0])
    weights = []
    for idx in range(ncols):
        longest = max(len(re.sub(r"[`*]", "", row[idx])) for row in rows)
        header_len = len(rows[0][idx])
        weight = max(5.0, min(20.0, (longest ** 0.58) * 2.6, header_len * 1.35 + 2))
        if rows[0][idx] in {"n", "거부", "조건", "역할"}:
            weight = min(weight, 7.0)
        weights.append(weight)
    total = sum(weights)
    return [FRAME_WIDTH * weight / total for weight in weights]


def make_table(rows: list[list[str]], styles) -> LongTable:
    data = []
    for row_index, row in enumerate(rows):
        style = styles["table_header"] if row_index == 0 else styles["table_cell"]
        data.append([Paragraph(inline(cell), style) for cell in row])
    table = LongTable(
        data,
        colWidths=column_widths(rows),
        repeatRows=1,
        hAlign="LEFT",
        splitByRow=1,
    )
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#173F5F")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#AAB7C4")),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F3F6F8")]),
            ]
        )
    )
    return table


def parse_markdown(text: str, styles):
    lines = text.splitlines()
    story = []
    i = 0
    method_heads = {"FigStep", "HADES", "HIMRD", "MM-Plan", "MemJack"}
    first_title = True
    while i < len(lines):
        line = lines[i].rstrip()
        if not line:
            story.append(Spacer(1, 3))
            i += 1
            continue
        if line.startswith("# "):
            if not first_title:
                story.append(PageBreak())
            story.append(Paragraph(inline(line[2:]), styles["title"]))
            first_title = False
            i += 1
            continue
        if line.startswith("## "):
            heading = line[3:].strip()
            if heading in method_heads or heading.startswith("공통 구성요소") or heading.startswith("논문에 사용할"):
                story.append(PageBreak())
            story.append(Paragraph(inline(heading), styles["h1"]))
            i += 1
            continue
        if line.startswith("### "):
            story.append(Paragraph(inline(line[4:]), styles["h2"]))
            i += 1
            continue
        if line.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                cells = [cell.strip() for cell in lines[i].strip().strip("|").split("|")]
                rows.append(cells)
                i += 1
            if len(rows) >= 2 and all(re.fullmatch(r":?-+:?", cell) for cell in rows[1]):
                rows.pop(1)
            story.append(make_table(rows, styles))
            story.append(Spacer(1, 8))
            continue
        if re.match(r"^[-*] ", line):
            story.append(Paragraph("• " + inline(line[2:]), styles["bullet"]))
            i += 1
            continue
        if re.match(r"^\d+\. ", line):
            marker, content = line.split(". ", 1)
            story.append(Paragraph(f"{marker}. " + inline(content), styles["bullet"]))
            i += 1
            continue
        story.append(Paragraph(inline(line), styles["body"]))
        i += 1
    return story


def footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("HYGothic-Medium", 9)
    canvas.setFillColor(colors.HexColor("#5D6D7E"))
    canvas.drawString(SIDE_MARGIN, 0.32 * inch, "멀티모달 보조모델 역할별 P/W/S 실험 결과표")
    canvas.drawRightString(PAGE_SIZE[0] - SIDE_MARGIN, 0.32 * inch, f"{doc.page}")
    canvas.restoreState()


def main() -> None:
    styles = make_styles()
    doc = SimpleDocTemplate(
        str(OUTPUT),
        pagesize=PAGE_SIZE,
        rightMargin=SIDE_MARGIN,
        leftMargin=SIDE_MARGIN,
        topMargin=TOP_MARGIN,
        bottomMargin=BOTTOM_MARGIN,
        title="멀티모달 보조모델 역할별 P/W/S 실험 결과표",
        author="VLM auxiliary-model survey experiment",
    )
    story = parse_markdown(SOURCE.read_text(encoding="utf-8"), styles)
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    print(OUTPUT)


if __name__ == "__main__":
    main()
