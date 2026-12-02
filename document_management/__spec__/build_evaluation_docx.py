import logging
import re
import sys
from pathlib import Path

import psycopg2
from docx import Document
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Mm, Pt, Twips

logger = logging.getLogger(__name__)

OUT = Path("/Users/sergej/Documents/МИАЦ/2026/Шаблон оценочная ПЦ (1).docx")
RESEARCH_ID = 1044
MM_TO_DXA = 1440 / 25.4


def dxa(mm):
    return int(round(mm * MM_TO_DXA))


def marker(name):
    if not name:
        return ""
    return "{{" + name + "}}"


def set_run_font(run, size, bold):
    run.bold = bold
    run.font.size = Pt(size)
    run.font.name = "Times New Roman"
    r_pr = run._element.get_or_add_rPr()
    fonts = r_pr.find(qn("w:rFonts"))
    if fonts is None:
        fonts = OxmlElement("w:rFonts")
        r_pr.append(fonts)
    for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        fonts.set(qn(attr), "Times New Roman")


def shade(cell, color):
    tc_pr = cell._tc.get_or_add_tcPr()
    fill = OxmlElement("w:shd")
    fill.set(qn("w:val"), "clear")
    fill.set(qn("w:fill"), color)
    tc_pr.append(fill)


def cell_margins(cell):
    tc_pr = cell._tc.get_or_add_tcPr()
    margins = OxmlElement("w:tcMar")
    for edge in ("top", "left", "bottom", "right"):
        node = OxmlElement(f"w:{edge}")
        node.set(qn("w:w"), "40")
        node.set(qn("w:type"), "dxa")
        margins.append(node)
    tc_pr.append(margins)


def write_cell(cell, text, size=8, bold=False, align="left", fill=None):
    cell.text = "" if text is None else str(text)
    cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
    paragraph = cell.paragraphs[0]
    paragraph.alignment = {"left": WD_ALIGN_PARAGRAPH.LEFT, "center": WD_ALIGN_PARAGRAPH.CENTER, "right": WD_ALIGN_PARAGRAPH.RIGHT}[align]
    paragraph.paragraph_format.space_before = Pt(0)
    paragraph.paragraph_format.space_after = Pt(0)
    paragraph.paragraph_format.line_spacing = 1.0
    for run in paragraph.runs:
        set_run_font(run, size, bold)
    cell_margins(cell)
    if fill:
        shade(cell, fill)


def keep_row(row, header=False):
    tr_pr = row._tr.get_or_add_trPr()
    tr_pr.append(OxmlElement("w:cantSplit"))
    if header:
        marker = OxmlElement("w:tblHeader")
        marker.set(qn("w:val"), "true")
        tr_pr.append(marker)


def set_widths(table, widths):
    table.autofit = False
    table.allow_autofit = False
    total = sum(widths)
    tbl = table._tbl
    tbl_pr = tbl.tblPr
    tbl_w = tbl_pr.find(qn("w:tblW"))
    if tbl_w is None:
        tbl_w = OxmlElement("w:tblW")
        tbl_pr.append(tbl_w)
    tbl_w.set(qn("w:w"), str(total))
    tbl_w.set(qn("w:type"), "dxa")
    layout = tbl_pr.find(qn("w:tblLayout"))
    if layout is None:
        layout = OxmlElement("w:tblLayout")
        tbl_pr.append(layout)
    layout.set(qn("w:type"), "fixed")
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        node = OxmlElement(f"w:{edge}")
        node.set(qn("w:val"), "single")
        node.set(qn("w:sz"), "4")
        node.set(qn("w:space"), "0")
        node.set(qn("w:color"), "000000")
        borders.append(node)
    tbl_pr.append(borders)
    grid = tbl.find(qn("w:tblGrid"))
    if grid is None:
        grid = OxmlElement("w:tblGrid")
        tbl_pr.addnext(grid)
    for child in list(grid):
        grid.remove(child)
    for width in widths:
        col = OxmlElement("w:gridCol")
        col.set(qn("w:w"), str(width))
        grid.append(col)
    seen = set()
    for row in table.rows:
        for index, cell in enumerate(row.cells):
            if cell._tc in seen:
                continue
            seen.add(cell._tc)
            span = 1
            tc_pr = cell._tc.get_or_add_tcPr()
            grid_span = tc_pr.find(qn("w:gridSpan"))
            if grid_span is not None:
                span = int(grid_span.get(qn("w:val")) or 1)
            width = sum(widths[index : index + span])
            cell.width = Twips(width)
            tc_w = tc_pr.find(qn("w:tcW"))
            if tc_w is None:
                tc_w = OxmlElement("w:tcW")
                tc_pr.append(tc_w)
            tc_w.set(qn("w:w"), str(width))
            tc_w.set(qn("w:type"), "dxa")


def add_paragraph(document, text, size, bold, align):
    paragraph = document.add_paragraph()
    paragraph.alignment = align
    paragraph.paragraph_format.space_before = Pt(0)
    paragraph.paragraph_format.space_after = Pt(2)
    paragraph.paragraph_format.line_spacing = 1.0
    run = paragraph.add_run(text)
    set_run_font(run, size, bold)
    return paragraph


def load_groups():
    connection = psycopg2.connect(host="127.0.0.1", dbname="mia", user="postgres", password="123456")
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT g.id, g."order", g.title, f.id, f."order", f.title
                FROM directory_paraclinicinputgroups g
                JOIN directory_paraclinicinputfield f ON f.group_id = g.id
                WHERE g.research_id = %s
                ORDER BY g."order", f."order", f.id
                """,
                (RESEARCH_ID,),
            )
            rows = cursor.fetchall()
    finally:
        connection.close()
    groups = []
    current = None
    for group_id, group_order, group_title, field_id, field_order, field_title in rows:
        title = re.sub(r"\s+", " ", group_title or "").strip()
        if current is None or current["id"] != group_id:
            current = {"id": group_id, "order": group_order, "title": title, "fields": []}
            groups.append(current)
        current["fields"].append({"id": field_id, "order": field_order, "title": (field_title or "").strip()})
    return groups


def classify(groups):
    blocks = {}
    indicators = []
    total = None
    for group in groups:
        title = group["title"]
        fields = sorted(group["fields"], key=lambda item: (item["order"], item["id"]))
        block_match = re.match(r"^БЛОК\s+(\d+)\b", title, re.IGNORECASE)
        indicator_match = re.match(r"^(\d+)\.(\d+)\.?\s*(.*)$", title)
        if title.lower().startswith("итог"):
            total = fields
            continue
        if block_match:
            blocks[int(block_match.group(1))] = {"title": title, "fields": fields}
            continue
        if indicator_match:
            indicators.append(
                {
                    "block": int(indicator_match.group(1)),
                    "number": f"{indicator_match.group(1)}.{indicator_match.group(2)}.",
                    "name": indicator_match.group(3).strip(),
                    "group": title,
                    "fields": fields,
                }
            )
    return blocks, indicators, total


def main():
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from document_management.print_fields import curator_print_key, field_print_key

    blocks, indicators, total = classify(load_groups())
    document = Document()
    section = document.sections[0]
    section.page_width = Mm(210)
    section.page_height = Mm(297)
    section.left_margin = Mm(12)
    section.right_margin = Mm(12)
    section.top_margin = Mm(12)
    section.bottom_margin = Mm(12)
    normal = document.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(10)

    add_paragraph(document, "{{org}}", 12, True, WD_ALIGN_PARAGRAPH.CENTER)
    add_paragraph(document, "ПЕРИОД: {{period}}", 10, False, WD_ALIGN_PARAGRAPH.RIGHT)
    add_paragraph(document, "{{form_title}}", 11, True, WD_ALIGN_PARAGRAPH.CENTER)

    detail_widths = [dxa(12), dxa(84), dxa(34), dxa(22), dxa(34)]
    block_numbers = sorted(set(blocks) | {item["block"] for item in indicators})
    detail_rows = 1
    for number in block_numbers:
        detail_rows += 1
        detail_rows += sum(1 for item in indicators if item["block"] == number)
    detail = document.add_table(rows=detail_rows, cols=5)
    detail.alignment = 1
    headers = ["№ п/п", "Показатель", "Достигнутый показатель", "Оценка (баллы)", "ФИО Куратора"]
    for index, text in enumerate(headers):
        write_cell(detail.rows[0].cells[index], text, size=8, bold=True, align="center", fill="D9D9D9")
    keep_row(detail.rows[0], header=True)
    cursor = 1
    for number in block_numbers:
        block = blocks.get(number)
        title = block["title"] if block else f"БЛОК {number}"
        row = detail.rows[cursor]
        write_cell(row.cells[0], title, size=8, bold=True, align="left", fill="F2F2F2")
        row.cells[0].merge(row.cells[4])
        keep_row(row)
        cursor += 1
        for item in indicators:
            if item["block"] != number:
                continue
            value_key = field_print_key(item["group"], item["fields"][0]["title"])
            score_key = field_print_key(item["group"], item["fields"][1]["title"]) if len(item["fields"]) > 1 else ""
            curator_key = curator_print_key(item["group"])
            values = [
                (item["number"], "center", False),
                (item["name"], "left", False),
                (marker(value_key), "center", False),
                (marker(score_key), "center", False),
                (marker(curator_key), "center", False),
            ]
            data_row = detail.rows[cursor]
            for index, (text, align, bold) in enumerate(values):
                write_cell(data_row.cells[index], text, size=8, bold=bold, align=align)
            keep_row(data_row)
            cursor += 1
    set_widths(detail, detail_widths)

    document.add_paragraph()
    summary_count = len(blocks) + 2
    summary = document.add_table(rows=summary_count, cols=4)
    summary_widths = [dxa(12), dxa(102), dxa(36), dxa(36)]
    summary_headers = ["№ п/п", "Наименование блока показателей", "Значение по блоку", "Фактический вес блока"]
    for index, text in enumerate(summary_headers):
        write_cell(summary.rows[0].cells[index], text, size=8, bold=True, align="center", fill="D9D9D9")
    keep_row(summary.rows[0], header=True)
    for offset, number in enumerate(sorted(blocks)):
        block = blocks[number]
        fields = block["fields"]
        score_key = field_print_key(block["title"], fields[0]["title"]) if fields else ""
        weight_key = field_print_key(block["title"], fields[1]["title"]) if len(fields) > 1 else ""
        row = summary.rows[offset + 1]
        write_cell(row.cells[0], str(number), size=8, align="center")
        write_cell(row.cells[1], block["title"], size=8, align="left")
        write_cell(row.cells[2], marker(score_key), size=8, align="center")
        write_cell(row.cells[3], marker(weight_key), size=8, align="center")
        keep_row(row)
    points_key = field_print_key("Итог", total[0]["title"]) if total else ""
    percent_key = field_print_key("Итог", total[1]["title"]) if total and len(total) > 1 else ""
    total_row = summary.rows[summary_count - 1]
    write_cell(total_row.cells[0], "ИТОГ", size=8, bold=True, align="center", fill="D9D9D9")
    total_row.cells[0].merge(total_row.cells[1])
    write_cell(total_row.cells[2], marker(points_key), size=8, bold=True, align="center", fill="D9D9D9")
    write_cell(total_row.cells[3], marker(percent_key), size=8, bold=True, align="center", fill="D9D9D9")
    keep_row(total_row)
    set_widths(summary, summary_widths)
    document.save(OUT)
    logger.info(
        "%s blocks=%s indicators=%s total=%s",
        OUT,
        sorted(blocks),
        len(indicators),
        [(item["id"], item["title"]) for item in (total or [])],
    )


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    main()
