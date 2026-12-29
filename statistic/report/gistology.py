import datetime
import json
import re

import openpyxl
from openpyxl.styles import Alignment, Border, Font, Side
from openpyxl.utils import get_column_letter

from statistic.sql_func import gistology_report_sql

NSI_FIELD_TYPES = {28, 32, 33, 34}
TABLE_FIELD_TYPE = 27
COLUMNS = (
    ("ФИО", 32),
    ("Дата рождения", 16),
    ("СНИЛС", 16),
    ("Дата исследования", 18),
    ("Название", 50),
    ("Объекты", 12),
    ("Окраски", 40),
    ("Категория сложности", 24),
)


def parse_json(value):
    if isinstance(value, (dict, list)):
        return value
    text = (value or "").strip() if isinstance(value, str) or value is None else str(value).strip()
    if not text:
        return None
    try:
        return json.loads(text)
    except (TypeError, ValueError):
        return None


def cell_text(value):
    parsed = parse_json(value)
    if isinstance(parsed, dict):
        return (parsed.get("title") or parsed.get("fio") or parsed.get("code") or "").strip()
    if isinstance(parsed, list):
        return ", ".join(cell_text(item) for item in parsed if cell_text(item))
    return str(value or "").strip()


def stain_name(value):
    text = cell_text(value)
    return re.sub(r"^\d+\s*[-–]\s*", "", text).strip()


def table_stains(value):
    data = parse_json(value)
    if not isinstance(data, dict):
        return cell_text(value)
    names = []
    for row in data.get("rows") or []:
        if not row:
            continue
        name = stain_name(row[0])
        if name:
            names.append(name)
    return ", ".join(names)


def field_text(value, value_json, field_type):
    if field_type == TABLE_FIELD_TYPE:
        return table_stains(value)
    if field_type in NSI_FIELD_TYPES:
        data = parse_json(value_json) or parse_json(value)
        if isinstance(data, dict):
            return (data.get("title") or data.get("code") or "").strip()
    return (value or "").strip()


def gistology_rows(date_start, date_end):
    start_raw = datetime.datetime.strptime(date_start, "%d.%m.%Y")
    end_raw = datetime.datetime.strptime(date_end, "%d.%m.%Y")
    start_date = datetime.datetime.combine(start_raw, datetime.time.min)
    end_date = datetime.datetime.combine(end_raw, datetime.time.max)
    rows = []
    for row in gistology_report_sql(start_date, end_date):
        rows.append(
            (
                row.patient_fio or "",
                row.patient_birthday or "",
                row.snils or "",
                row.date_confirm or "",
                row.research_title or "",
                field_text(row.objects_value, row.objects_json, row.objects_type),
                field_text(row.stains_value, row.stains_json, row.stains_type),
                field_text(row.complexity_value, row.complexity_json, row.complexity_type),
            )
        )
    return rows


def gistology_xls(request_data, response, tr):
    date_start = request_data.get("date-start") or ""
    date_end = request_data.get("date-end") or ""
    rows = []
    if date_start and date_end:
        rows = gistology_rows(date_start, date_end)

    wb = openpyxl.Workbook()
    wb.remove(wb["Sheet"])
    ws = wb.create_sheet("Гистология")
    thin = Side(style="thin", color="000000")
    border = Border(left=thin, top=thin, right=thin, bottom=thin)
    header_font = Font(bold=True, size=12)
    header_alignment = Alignment(wrap_text=True, horizontal="center", vertical="center")
    cell_alignment = Alignment(wrap_text=True, vertical="center")

    ws.cell(row=1, column=1).value = "Гистология"
    ws.cell(row=1, column=1).font = Font(bold=True, size=14)
    if date_start and date_end:
        ws.cell(row=2, column=1).value = f"{date_start} — {date_end}"

    header_row = 4
    for idx, column in enumerate(COLUMNS, 1):
        cell = ws.cell(row=header_row, column=idx)
        cell.value = column[0]
        cell.font = header_font
        cell.alignment = header_alignment
        cell.border = border
        ws.column_dimensions[get_column_letter(idx)].width = column[1]

    for offset, row in enumerate(rows, 1):
        for idx, value in enumerate(row, 1):
            cell = ws.cell(row=header_row + offset, column=idx)
            cell.value = value
            cell.alignment = cell_alignment
            cell.border = border

    response["Content-Disposition"] = str.translate('attachment; filename="Гистология.xlsx"', tr)
    wb.save(response)
    return response
