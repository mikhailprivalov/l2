from datetime import datetime, time

import simplejson as json
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse

from clients.models import Card
from journals.models import PatientEncounter, PatientEncounterHistory
from laboratory.decorators import group_required

APPEALS_GROUP = "Журнал обращений"
TEXT_FIELDS = (
    "patient_fio",
    "address",
    "referred_by",
    "department",
    "attachment",
    "ds_referral",
    "ds_final",
    "organization",
    "enp",
    "note",
)
DATE_FIELDS = ("appeal_date", "birth_date")
TIME_FIELDS = ("appeal_time",)
SUGGESTION_FIELDS = (
    ("referredBy", "referred_by"),
    ("department", "department"),
    ("attachment", "attachment"),
    ("dsReferral", "ds_referral"),
    ("dsFinal", "ds_final"),
    ("organization", "organization"),
)


def _parse_date(value):
    if value in (None, ""):
        return None, None
    if not isinstance(value, str):
        return None, "Некорректная дата"
    text = value.strip()
    for fmt in ("%d.%m.%Y", "%Y-%m-%d", "%d.%m.%y"):
        try:
            return datetime.strptime(text, fmt).date(), None
        except ValueError:
            continue
    return None, "Некорректная дата"


def _parse_time(value):
    if value in (None, ""):
        return None, None
    if not isinstance(value, str):
        return None, "Некорректное время"
    text = value.strip()
    for fmt in ("%H:%M", "%H:%M:%S"):
        try:
            return datetime.strptime(text, fmt).time(), None
        except ValueError:
            continue
    return None, "Некорректное время"


def _format_date(value):
    return value.strftime("%d.%m.%Y") if value else ""


def _format_time(value):
    return value.strftime("%H:%M") if value else ""


def _row(item):
    return {
        "id": item.pk,
        "ecpCreated": bool(item.ecp_created),
        "appealDate": _format_date(item.appeal_date),
        "appealTime": _format_time(item.appeal_time),
        "patientFio": item.patient_fio or "",
        "birthDate": _format_date(item.birth_date),
        "address": item.address or "",
        "referredBy": item.referred_by or "",
        "department": item.department or "",
        "attachment": item.attachment or "",
        "dsReferral": item.ds_referral or "",
        "dsFinal": item.ds_final or "",
        "organization": item.organization or "",
        "enp": item.enp or "",
        "note": item.note or "",
    }


def _doctor(request):
    return getattr(request.user, "doctorprofile", None)


def _history_value(item, field):
    value = getattr(item, field)
    if field in DATE_FIELDS:
        return _format_date(value)
    if field in TIME_FIELDS:
        return _format_time(value)
    if field == "ecp_created":
        return bool(value)
    return value or ""


def _snapshot(item):
    fields = ("ecp_created",) + TEXT_FIELDS + DATE_FIELDS + TIME_FIELDS
    return {field: _history_value(item, field) for field in fields}


def _write_history(item, action, before, after, doctor):
    if action == "update":
        fields = {key: {"before": before.get(key), "after": after.get(key)} for key in after if before.get(key) != after.get(key)}
        if not fields:
            return
    else:
        fields = after if action == "create" else before
    now = datetime.now()
    PatientEncounterHistory.objects.create(
        encounter=item,
        changed_at=now,
        changes={
            "action": action,
            "changedAt": now.strftime("%d.%m.%Y %H:%M:%S"),
            "whoId": doctor.pk if doctor else None,
            "fields": fields,
        },
    )


def _combine(date_value, time_value, end=False):
    if not date_value:
        return None
    if time_value:
        return datetime.combine(date_value, time_value)
    if end:
        return datetime.combine(date_value, time(23, 59, 59))
    return datetime.combine(date_value, time(0, 0, 0))


def _apply_fields(item, data):
    if "ecpCreated" in data:
        item.ecp_created = bool(data.get("ecpCreated"))

    field_map = {
        "patientFio": "patient_fio",
        "address": "address",
        "referredBy": "referred_by",
        "department": "department",
        "attachment": "attachment",
        "dsReferral": "ds_referral",
        "dsFinal": "ds_final",
        "organization": "organization",
        "enp": "enp",
        "note": "note",
        "appealDate": "appeal_date",
        "birthDate": "birth_date",
        "appealTime": "appeal_time",
    }
    for src, dest in field_map.items():
        if src not in data:
            continue
        value = data.get(src)
        if dest in TEXT_FIELDS:
            setattr(item, dest, "" if value is None else str(value).strip())
        elif dest in DATE_FIELDS:
            parsed, error = _parse_date(value)
            if error:
                return error
            setattr(item, dest, parsed)
        elif dest in TIME_FIELDS:
            parsed, error = _parse_time(value)
            if error:
                return error
            setattr(item, dest, parsed)
    return None


@login_required
@group_required(APPEALS_GROUP)
def encounter_list(request):
    data = json.loads(request.body or "{}")
    date_from, error = _parse_date(data.get("dateFrom"))
    if error:
        return JsonResponse({"ok": False, "message": error})
    date_to, error = _parse_date(data.get("dateTo"))
    if error:
        return JsonResponse({"ok": False, "message": error})
    time_from, error = _parse_time(data.get("timeFrom"))
    if error:
        return JsonResponse({"ok": False, "message": error})
    time_to, error = _parse_time(data.get("timeTo"))
    if error:
        return JsonResponse({"ok": False, "message": error})

    start = _combine(date_from, time_from, end=False)
    end = _combine(date_to, time_to, end=True)
    if start and end and start > end:
        start, end = end, start

    qs = PatientEncounter.objects.filter(who_deleted__isnull=True)
    rows = []
    for item in qs:
        stamp = _combine(item.appeal_date, item.appeal_time, end=False)
        if start or end:
            if not stamp:
                continue
            if start and stamp < start:
                continue
            if end and stamp > end:
                continue
        rows.append(_row(item))
    return JsonResponse({"ok": True, "rows": rows})


@login_required
@group_required(APPEALS_GROUP)
def encounter_suggestions(request):
    suggestions = {}
    for api_name, field in SUGGESTION_FIELDS:
        values = PatientEncounter.objects.exclude(**{field: ""}).order_by(field).values_list(field, flat=True).distinct()
        suggestions[api_name] = [value for value in values if value]
    return JsonResponse({"ok": True, "suggestions": suggestions})


@login_required
@group_required(APPEALS_GROUP)
def encounter_create(request):
    data = json.loads(request.body or "{}")
    now = datetime.now()
    doctor = _doctor(request)
    item = PatientEncounter(
        appeal_date=now.date(),
        appeal_time=now.time().replace(second=0, microsecond=0),
        who_created=doctor,
    )
    error = _apply_fields(item, data)
    if error:
        return JsonResponse({"ok": False, "message": error})
    item.save()
    _write_history(item, "create", {}, _snapshot(item), doctor)
    return JsonResponse({"ok": True, "row": _row(item)})


def _card_address(card):
    fact = (card.fact_address or "").strip()
    if fact:
        return fact
    return (card.main_address or "").strip()


def _card_enp(individual):
    enp = individual.get_enp()
    if enp:
        return str(enp).strip()
    return (individual.tfoms_enp or "").strip()


@login_required
@group_required(APPEALS_GROUP)
def encounter_create_from_card(request):
    data = json.loads(request.body or "{}")
    try:
        card_pk = int(data.get("cardPk"))
    except (TypeError, ValueError):
        return JsonResponse({"ok": False, "message": "Карта не выбрана"})
    card = Card.objects.select_related("individual").filter(pk=card_pk).first()
    if not card or not card.individual_id:
        return JsonResponse({"ok": False, "message": "Карта не найдена"})
    individual = card.individual
    now = datetime.now()
    doctor = _doctor(request)
    item = PatientEncounter(
        appeal_date=now.date(),
        appeal_time=now.time().replace(second=0, microsecond=0),
        who_created=doctor,
        patient_fio=individual.fio(),
        birth_date=individual.birthday,
        address=_card_address(card),
        enp=_card_enp(individual),
    )
    item.save()
    _write_history(item, "create", {}, _snapshot(item), doctor)
    return JsonResponse({"ok": True, "row": _row(item)})


@login_required
@group_required(APPEALS_GROUP)
def encounter_update(request):
    data = json.loads(request.body or "{}")
    pk = data.get("id")
    item = PatientEncounter.objects.filter(pk=pk, who_deleted__isnull=True).first()
    if not item:
        return JsonResponse({"ok": False, "message": "Запись не найдена"})
    before = _snapshot(item)
    error = _apply_fields(item, data)
    if error:
        return JsonResponse({"ok": False, "message": error})
    item.save()
    _write_history(item, "update", before, _snapshot(item), _doctor(request))
    return JsonResponse({"ok": True, "row": _row(item)})


@login_required
@group_required(APPEALS_GROUP)
def encounter_delete(request):
    data = json.loads(request.body or "{}")
    pk = data.get("id")
    item = PatientEncounter.objects.filter(pk=pk, who_deleted__isnull=True).first()
    if not item:
        return JsonResponse({"ok": False, "message": "Запись не найдена"})
    doctor = _doctor(request)
    before = _snapshot(item)
    item.who_deleted = doctor
    item.save(update_fields=["who_deleted", "updated_at"])
    _write_history(item, "delete", before, {}, doctor)
    return JsonResponse({"ok": True})
