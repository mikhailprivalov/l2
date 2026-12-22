import datetime
import os
import re

from openpyxl import load_workbook

from directions.models import Issledovaniya
from directory.models import Researches
from laboratory.utils import localtime, replace_tz

TEMPLATE_PATH = os.path.join(os.path.dirname(__file__), "bak_services_template.xlsx")
CATEGORY_MARK = "бактериолог"
COUNT_CELLS = {
    "total": "B7",
    "adults": "C7",
    "children": "D7",
    "age_0_14": "E7",
    "under_1": "F7",
    "age_1_2": "G7",
    "age_3_6": "H7",
    "age_7_14": "K7",
    "teens": "M7",
}


def bacteriology_researches():
    return Researches.objects.filter(hide=False, category__title__icontains=CATEGORY_MARK).order_by("title", "id")


def bak_research_options():
    return [{"id": research.pk, "label": research_label(research)} for research in bacteriology_researches()]


def research_label(research):
    code = (research.code or "").strip()
    title = (research.title or "").strip()
    if code and title:
        return f"{code} {title}"
    return title or code or str(research.pk)


def parse_research_ids(raw):
    ids = []
    for part in str(raw or "").split(","):
        part = part.strip()
        if part.isdigit():
            ids.append(int(part))
    return ids


def completed_years(birthday, on_date):
    if not birthday or not on_date:
        return None
    years = on_date.year - birthday.year
    if (on_date.month, on_date.day) < (birthday.month, birthday.day):
        years -= 1
    return years


def empty_counts():
    return {key: 0 for key in COUNT_CELLS}


def add_age(counts, years):
    counts["total"] += 1
    if years is None:
        return
    if years >= 18:
        counts["adults"] += 1
        return
    if 0 <= years <= 17:
        counts["children"] += 1
    if 0 <= years <= 14:
        counts["age_0_14"] += 1
    if years == 0:
        counts["under_1"] += 1
    elif years in (1, 2):
        counts["age_1_2"] += 1
    elif 3 <= years <= 6:
        counts["age_3_6"] += 1
    elif 7 <= years <= 14:
        counts["age_7_14"] += 1
    elif 15 <= years <= 17:
        counts["teens"] += 1


def confirmation_date(value):
    if not value:
        return None
    return localtime(value).date()


def counts_for_research(research_id, start_date, end_date):
    counts = empty_counts()
    rows = (
        Issledovaniya.objects.filter(
            research_id=research_id,
            cancel=False,
            napravleniye__cancel=False,
            time_confirmation__gte=start_date,
            time_confirmation__lte=end_date,
        )
        .select_related("napravleniye__client__individual")
        .order_by("id")
    )
    for iss in rows:
        individual = None
        if iss.napravleniye_id and iss.napravleniye.client_id:
            individual = iss.napravleniye.client.individual
        birthday = individual.birthday if individual else None
        add_age(counts, completed_years(birthday, confirmation_date(iss.time_confirmation)))
    return counts


def sheet_title(research, used):
    base = re.sub(r'[:\\/?*\[\]]', " ", research_label(research)).strip() or str(research.pk)
    base = base[:31]
    title = base
    index = 2
    while title in used:
        suffix = f" {index}"
        title = f"{base[: 31 - len(suffix)]}{suffix}"
        index += 1
    used.add(title)
    return title


def fill_sheet(ws, research, counts):
    ws["F2"] = research_label(research)
    ws["A7"] = research.title or research_label(research)
    for key, cell in COUNT_CELLS.items():
        ws[cell] = counts[key]


def selected_researches(research_ids):
    allowed = {research.pk: research for research in bacteriology_researches().filter(pk__in=research_ids)}
    return [allowed[pk] for pk in research_ids if pk in allowed]


def bak_services_xls(request_data, response, tr):
    date_start = request_data.get("date-start") or ""
    date_end = request_data.get("date-end") or ""
    research_ids = parse_research_ids(request_data.get("research"))
    researches = selected_researches(research_ids)
    start_date = end_date = None
    if date_start and date_end:
        start_raw = datetime.datetime.strptime(date_start, "%d.%m.%Y")
        end_raw = datetime.datetime.strptime(date_end, "%d.%m.%Y")
        start_date = replace_tz(datetime.datetime.combine(start_raw, datetime.time.min))
        end_date = replace_tz(datetime.datetime.combine(end_raw, datetime.time.max))

    wb = load_workbook(TEMPLATE_PATH)
    if not researches:
        ws = wb.active
        ws.title = "Бак. услуги"
        ws["F2"] = "Бак. услуги"
        ws["A7"] = ""
        for cell in COUNT_CELLS.values():
            ws[cell] = 0
    else:
        base = wb.active
        sheets = [base]
        for _research in researches[1:]:
            sheets.append(wb.copy_worksheet(base))
        used = set()
        for ws, research in zip(sheets, researches):
            ws.title = sheet_title(research, used)
            counts = empty_counts()
            if start_date and end_date:
                counts = counts_for_research(research.pk, start_date, end_date)
            fill_sheet(ws, research, counts)

    response["Content-Disposition"] = str.translate('attachment; filename="Бак_услуги.xlsx"', tr)
    wb.save(response)
    return response
