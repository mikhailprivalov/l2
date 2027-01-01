import json

import openpyxl
from openpyxl.styles import Alignment, Border, Font, Side
from openpyxl.utils import get_column_letter

from statistic.sql_func import gistology_report_sql

COLUMNS = (
    ("ФИО", 32),
    ("Дата рождения", 16),
    ("СНИЛС", 16),
    ("Дата исследования", 18),
    ("Название", 50),
)


def field_value(row):
    data = row.value_json
    if isinstance(data, str) and data.strip().startswith("{"):
        try:
            data = json.loads(data)
        except (TypeError, ValueError):
            data = None
    if isinstance(data, dict):
        title = (data.get("title") or "").strip()
        if title:
            return title
    return (row.value or "").strip()


def column_title(title):
    return (title or "").strip().rstrip(":").strip()


def gistology_xls(request_data, response, tr):
    date_start = request_data.get("date-start") or ""
    date_end = request_data.get("date-end") or ""
    sql_rows = list(gistology_report_sql(date_start, date_end)) if date_start and date_end else []
    fields = {}
    for row in sql_rows:
        title = column_title(row.field_title)
        if not title:
            continue
        current = fields.get(title)
        order = (row.field_order or 0, title)
        if current is None or order < current:
            fields[title] = order
    field_columns = [title for title, _ in sorted(fields.items(), key=lambda item: item[1])]
    studies = {}
    for row in sql_rows:
        study = studies.setdefault(
            row.iss_id,
            {
                "base": (
                    row.patient_fio or "",
                    row.patient_birthday or "",
                    row.snils or "",
                    row.date_confirm or "",
                    row.research_title or "",
                ),
                "fields": {},
            },
        )
        title = column_title(row.field_title)
        if title and not study["fields"].get(title):
            study["fields"][title] = field_value(row)
    rows = [
        (
            *studies[iss_id]["base"],
            *[studies[iss_id]["fields"].get(title, "") for title in field_columns],
        )
        for iss_id in dict.fromkeys(row.iss_id for row in sql_rows)
    ]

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
    headers = [*COLUMNS, *[(title, 28) for title in field_columns]]
    for idx, column in enumerate(headers, 1):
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
