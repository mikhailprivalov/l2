import re

from utils.string import make_short_name_form

_MONTHS = (
    "",
    "январь",
    "февраль",
    "март",
    "апрель",
    "май",
    "июнь",
    "июль",
    "август",
    "сентябрь",
    "октябрь",
    "ноябрь",
    "декабрь",
)


def _clean(text):
    return re.sub(r"\s+", " ", text or "").strip()


def _slug(text):
    text = _clean(text).lower().replace("%", "процент")
    text = re.sub(r"[^0-9a-zа-яё]+", "_", text)
    return text.strip("_")


def field_print_key(group_title, field_title):
    group = _clean(group_title)
    field = _clean(field_title).lower()
    if not group or not field:
        return ""
    indicator = re.match(r"^(\d+)\.(\d+)", group)
    if indicator:
        if field.startswith("значение"):
            slug = "значение"
        elif field.startswith("балл"):
            slug = "балл"
        else:
            slug = _slug(field)
        return f"{slug}_{indicator.group(1)}_{indicator.group(2)}"
    block = re.match(r"^блок\s+(\d+)", group, re.IGNORECASE)
    if block:
        if "сумм" in field:
            slug = "сумма"
        elif field.startswith("вес"):
            slug = "вес"
        else:
            slug = _slug(field)
        return f"{slug}_блок_{block.group(1)}"
    if group.lower().startswith("итог"):
        if "%" in field or "проц" in field:
            return "итог_процент"
        if "балл" in field:
            return "итог_баллы"
        return f"итог_{_slug(field)}"
    return ""


def curator_print_key(group_title):
    group = _clean(group_title)
    indicator = re.match(r"^(\d+)\.(\d+)", group)
    if not indicator:
        return ""
    return f"куратор_{indicator.group(1)}_{indicator.group(2)}"


def doctor_short_fio(family, name, patronymic):
    family = (family or "").strip()
    if not family:
        return ""
    return make_short_name_form(family, (name or "").strip(), (patronymic or "").strip(), True, False)


def merge_curator_names(parent_names, own_names):
    merged = dict(parent_names or {})
    merged.update({key: value for key, value in (own_names or {}).items() if value})
    return merged


def curator_context(names_by_key):
    context = {}
    for key, fio in (names_by_key or {}).items():
        text = str(fio or "").strip()
        if not text or not key:
            continue
        context[str(key)] = text
    return context


def curator_names_for_print(is_journal_copy, parent_names):
    if not is_journal_copy:
        return {}
    return curator_context(parent_names)


def signature_stamp_lines(owner, signed_at, thumbprint, valid_from, valid_to):
    lines = ["ДОКУМЕНТ ПОДПИСАН ЭЛЕКТРОННОЙ ПОДПИСЬЮ"]
    owner = str(owner or "").strip()
    if owner:
        lines.append(owner)
    signed_at = str(signed_at or "").strip()
    if signed_at:
        lines.append(signed_at)
    thumbprint = str(thumbprint or "").strip()
    if thumbprint:
        lines.append(f"Сертификат: {thumbprint}")
    valid_from = str(valid_from or "").strip()
    valid_to = str(valid_to or "").strip()
    if valid_from or valid_to:
        lines.append(f"Действителен с {valid_from} по {valid_to}")
    return lines


def gost_signature_stamp_lines(owner, thumbprint, valid_from, valid_to):
    lines = ["ДОКУМЕНТ ПОДПИСАН ЭЛЕКТРОННОЙ ПОДПИСЬЮ"]
    thumbprint = str(thumbprint or "").strip()
    if thumbprint:
        lines.append(f"Сертификат: {thumbprint}")
    owner = str(owner or "").strip()
    if owner:
        lines.append(f"Владелец: {owner}")
    valid_from = str(valid_from or "").strip()
    valid_to = str(valid_to or "").strip()
    if valid_from or valid_to:
        lines.append(f"Действителен с {valid_from} по {valid_to}")
    return lines


def _year(row):
    year = getattr(row, "period_param_year", None)
    if year in (None, ""):
        return ""
    return str(int(year))


def _with_year(prefix, year):
    if year:
        return f"{prefix} {year} года"
    return prefix


def monitoring_period_text(row):
    if not row:
        return ""
    kind = getattr(row, "type_period", None) or ""
    year = _year(row)
    if kind == "PERIOD_QURTER":
        quarter = getattr(row, "period_param_quarter", None)
        if quarter:
            return _with_year(f"{int(quarter)} квартал", year)
    if kind == "PERIOD_HALFYEAR":
        half = getattr(row, "period_param_halfyear", None)
        if half:
            return _with_year(f"{int(half)} полугодие", year)
    if kind == "PERIOD_MONTH":
        month = getattr(row, "period_param_month", None)
        if month and year and 1 <= int(month) <= 12:
            return f"{_MONTHS[int(month)]} {year} года"
    if kind == "PERIOD_YEAR" and year:
        return f"{year} год"
    start = getattr(row, "period_param_week_date_start", None)
    end = getattr(row, "period_param_week_date_end", None)
    if kind == "PERIOD_WEEK" and start and end:
        return f"{start.strftime('%d.%m.%Y')}–{end.strftime('%d.%m.%Y')}"
    period_date = getattr(row, "period_date", None)
    if period_date:
        return period_date.strftime("%d.%m.%Y")
    return year
