import calendar
from datetime import date, datetime

import simplejson as json
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse

from journals.models import XrayJournalEntry, XrayJournalEntryHistory
from laboratory.decorators import group_required

XRAY_GROUP = "Журнал рентгензаписи"


def _parse_month_year(data):
    try:
        year = int(data.get("year"))
        month = int(data.get("month"))
    except (TypeError, ValueError):
        return None, None, "Некорректный месяц или год"
    if month < 1 or month > 12 or year < 1900 or year > 2100:
        return None, None, "Некорректный месяц или год"
    return year, month, None


def _parse_date(value):
    if not isinstance(value, str) or not value.strip():
        return None, "Некорректная дата"
    text = value.strip()
    for fmt in ("%d.%m.%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(text, fmt).date(), None
        except ValueError:
            continue
    return None, "Некорректная дата"


def _format_date(value):
    return value.strftime("%d.%m.%Y") if value else ""


def _doctor(request):
    return getattr(request.user, "doctorprofile", None)


def _snapshot(item):
    if not item:
        return {"col2": "", "col3": ""}
    return {"col2": item.col2 or "", "col3": item.col3 or ""}


def _write_history(entry, entry_date, action, before, after, doctor):
    if action == "update":
        fields = {key: {"before": before.get(key), "after": after.get(key)} for key in after if before.get(key) != after.get(key)}
        if not fields:
            return
    else:
        fields = after if action == "create" else before
    now = datetime.now()
    XrayJournalEntryHistory.objects.create(
        entry=entry,
        entry_date=entry_date,
        who=doctor,
        changed_at=now,
        changes={
            "action": action,
            "changedAt": now.strftime("%d.%m.%Y %H:%M:%S"),
            "whoId": doctor.pk if doctor else None,
            "whoFio": doctor.get_full_fio() if doctor and hasattr(doctor, "get_full_fio") else "",
            "fields": fields,
        },
    )


@login_required
@group_required(XRAY_GROUP)
def xray_list(request):
    data = json.loads(request.body or "{}")
    year, month, error = _parse_month_year(data)
    if error:
        return JsonResponse({"ok": False, "message": error})

    last_day = calendar.monthrange(year, month)[1]
    start = date(year, month, 1)
    end = date(year, month, last_day)
    saved = {item.entry_date: item for item in XrayJournalEntry.objects.filter(entry_date__gte=start, entry_date__lte=end)}

    rows = []
    for day in range(1, last_day + 1):
        current = date(year, month, day)
        item = saved.get(current)
        rows.append(
            {
                "date": _format_date(current),
                "col2": item.col2 if item else "",
                "col3": item.col3 if item else "",
            }
        )
    return JsonResponse({"ok": True, "rows": rows})


@login_required
@group_required(XRAY_GROUP)
def xray_save(request):
    data = json.loads(request.body or "{}")
    entry_date, error = _parse_date(data.get("date"))
    if error:
        return JsonResponse({"ok": False, "message": error})

    col2 = "" if data.get("col2") is None else str(data.get("col2"))
    col3 = "" if data.get("col3") is None else str(data.get("col3"))
    doctor = _doctor(request)
    item = XrayJournalEntry.objects.filter(entry_date=entry_date).first()
    before = _snapshot(item)

    if not col2.strip() and not col3.strip():
        if item:
            _write_history(item, entry_date, "clear", before, {"col2": "", "col3": ""}, doctor)
            item.delete()
        return JsonResponse({"ok": True, "row": {"date": _format_date(entry_date), "col2": "", "col3": ""}})

    created = item is None
    if created:
        item = XrayJournalEntry(entry_date=entry_date)
    item.col2 = col2
    item.col3 = col3
    item.save()
    after = _snapshot(item)
    _write_history(item, entry_date, "create" if created else "update", before, after, doctor)
    return JsonResponse({"ok": True, "row": {"date": _format_date(item.entry_date), "col2": item.col2, "col3": item.col3}})
