import datetime
import json
import re

import openpyxl
from django.db.models import Prefetch
from openpyxl.styles import Alignment, Border, Font, Side
from openpyxl.utils import get_column_letter

from clients.models import CardDocUsage, Document
from directions.models import Issledovaniya, ParaclinicResult
from laboratory.utils import replace_tz, strfdatetime

AUTOPSY_TITLE = "вскрытие"
OBJECTS_TITLE = "количество объектов"
PIPELINE_MARK = "проводку взято"
STAIN_MARK = "окраск"
COMPLEXITY_MARK = "категория сложности"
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


def normalize_title(value):
    return re.sub(r"\s+", " ", (value or "").strip().lower())


def parse_json(value):
    if isinstance(value, (dict, list)):
        return value
    text = (value or "").strip()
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


def result_text(result):
    field_type = result.get_field_type()
    if field_type == TABLE_FIELD_TYPE:
        return table_stains(result.value)
    if field_type in NSI_FIELD_TYPES:
        data = parse_json(result.value_json) or parse_json(result.value)
        if isinstance(data, dict):
            return (data.get("title") or data.get("code") or "").strip()
    return (result.value or "").strip()


def field_title(result):
    if result.field_id and result.field:
        return result.field.title or ""
    return ""


def pick_field_value(results, matcher):
    empty = ""
    for result in results:
        if not matcher(normalize_title(field_title(result))):
            continue
        value = result_text(result)
        if value:
            return value
        empty = value
    return empty


def objects_value(results):
    pipeline = pick_field_value(results, lambda title: PIPELINE_MARK in title)
    if pipeline:
        return pipeline
    return pick_field_value(results, lambda title: OBJECTS_TITLE in title)


def stains_value(results):
    return pick_field_value(results, lambda title: STAIN_MARK in title)


def complexity_value(results):
    return pick_field_value(results, lambda title: COMPLEXITY_MARK in title)


def clean_snils(value):
    return (value or "").replace("-", "").replace(" ", "")


def snils_by_cards(cards):
    card_ids = [card.pk for card in cards if card]
    individual_ids = [card.individual_id for card in cards if card and card.individual_id]
    by_card = {}
    if card_ids:
        usages = CardDocUsage.objects.filter(
            card_id__in=card_ids,
            document__document_type__title="СНИЛС",
            document__is_active=True,
        ).select_related("document")
        for usage in usages:
            by_card[usage.card_id] = clean_snils(usage.document.number)
    by_individual = {}
    missing_individuals = [individual_id for individual_id in individual_ids if individual_id]
    if missing_individuals:
        documents = Document.objects.filter(
            individual_id__in=missing_individuals,
            document_type__title="СНИЛС",
            is_active=True,
        ).order_by("individual_id", "-id")
        for document in documents:
            by_individual.setdefault(document.individual_id, clean_snils(document.number))
    result = {}
    for card in cards:
        if not card:
            continue
        result[card.pk] = by_card.get(card.pk) or by_individual.get(card.individual_id) or ""
    return result


def patient_fio(card):
    if card and card.individual:
        return card.individual.fio()
    return ""


def patient_birthday(card):
    if card and card.individual and card.individual.birthday:
        return card.individual.bd()
    return ""


def gistology_rows(date_start, date_end):
    start_raw = datetime.datetime.strptime(date_start, "%d.%m.%Y")
    end_raw = datetime.datetime.strptime(date_end, "%d.%m.%Y")
    start_date = replace_tz(datetime.datetime.combine(start_raw, datetime.time.min))
    end_date = replace_tz(datetime.datetime.combine(end_raw, datetime.time.max))
    studies = (
        Issledovaniya.objects.filter(
            research__is_gistology=True,
            cancel=False,
            napravleniye__cancel=False,
            time_confirmation__gte=start_date,
            time_confirmation__lte=end_date,
        )
        .exclude(research__title__iexact=AUTOPSY_TITLE)
        .select_related("research", "napravleniye__client__individual")
        .prefetch_related(Prefetch("paraclinicresult_set", queryset=ParaclinicResult.objects.select_related("field")))
        .order_by("time_confirmation", "id")
    )
    cards = []
    prepared = []
    for study in studies:
        card = study.napravleniye.client if study.napravleniye_id else None
        if card:
            cards.append(card)
        prepared.append((study, card, list(study.paraclinicresult_set.all())))
    snils_map = snils_by_cards(cards)
    rows = []
    for study, card, results in prepared:
        rows.append(
            (
                patient_fio(card),
                patient_birthday(card),
                snils_map.get(card.pk, "") if card else "",
                strfdatetime(study.time_confirmation, "%d.%m.%Y"),
                study.research.title if study.research_id else "",
                objects_value(results),
                stains_value(results),
                complexity_value(results),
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
