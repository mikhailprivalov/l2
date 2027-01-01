import json
import logging
import re
from datetime import datetime, timedelta
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.db import transaction
from django.db.models import Case, Exists, IntegerField, OuterRef, Prefetch, Q, Value, When
from django.core.files.base import ContentFile
import base64
import uuid
from django.conf import settings as django_settings
from django.utils import timezone

from appconf.manager import SettingManager
from brokers_queue.rmq.rentgen_publisher import send_request_to_rentgen_rmq, send_study_link_to_rentgen_rmq
from directory.models import Contrasts, Researches
from ftp_orders.json_export import spool_order_json, spool_study_link_json
from laboratory.decorators import group_required
from laboratory.utils import strfdatetime
from utils.response import status_response
from directions.models import (
    Napravleniya,
    IstochnikiFinansirovaniya,
    NapravleniyaFiles,
    ParaclinicResult,
    DocumentSign,
    DirectionDocument,
)
from clients.models import Card
from integration_framework.models import EquipmentReceive, EquipmentReceiveLink
from hospitals.models import DisableIstochnikiFinansirovaniya, Hospitals, TitleResearchHospital
from users.models import DoctorProfile, DoctorProfileEquipment, PermissionHospitalProtocolDoctorProfile
from slog.models import Log

logger = logging.getLogger(__name__)


def _research_fallback_title(research):
    if not research:
        return ""
    return research.short_title or research.title or ""


def _titles_for_hospital_from_directions(hospital_id, directions):
    research_ids = []
    for direction in directions:
        for iss in direction.issledovaniya_set.all():
            if iss.research_id:
                research_ids.append(iss.research_id)
    return TitleResearchHospital.get_titles_for_hospital(hospital_id, research_ids)


def _iss_display_title(iss, hospital_id, synonyms=None):
    if not iss or not iss.research:
        return ""
    fallback = _research_fallback_title(iss.research)
    if synonyms is not None:
        return synonyms.get(iss.research_id) or fallback
    return TitleResearchHospital.get_display_title(hospital_id, iss.research, fallback)


def _first_iss_display_title(direction, hospital_id, synonyms=None):
    for iss in direction.issledovaniya_set.all():
        title = _iss_display_title(iss, hospital_id, synonyms)
        if title:
            return title
    return ""


def get_requests_journal_max_period_days():
    return getattr(django_settings, 'REQUESTS_JOURNAL_MAX_PERIOD_DAYS', 40)


def _request_accept_cancel_restricted():
    return bool(getattr(django_settings, 'REQUEST_ACCEPT_DOCTOR_CANNOT_CANCEL', False))


def _request_accept_doctor_cancel_minutes():
    raw = getattr(django_settings, 'REQUEST_ACCEPT_DOCTOR_CANCEL_MINUTES', 0)
    try:
        value = int(raw)
    except (TypeError, ValueError):
        return 0
    return value if value > 0 else 0


def _doctor_cancel_accept_deadline(direction):
    minutes = _request_accept_doctor_cancel_minutes()
    if minutes <= 0 or not direction.accept_time:
        return None
    return direction.accept_time + timedelta(minutes=minutes)


def _doctor_cancel_accept_until_ts(direction):
    deadline = _doctor_cancel_accept_deadline(direction)
    if not deadline:
        return None
    return int(deadline.timestamp() * 1000)


def _doctor_accept_cancel_expired(direction):
    minutes = _request_accept_doctor_cancel_minutes()
    if minutes <= 0:
        return False
    deadline = _doctor_cancel_accept_deadline(direction)
    if not deadline:
        return True
    return timezone.now() > deadline


def _request_accept_cancel_group_name():
    name = getattr(django_settings, 'REQUEST_ACCEPT_CANCEL_GROUP', 'Отмена принятия заявки')
    return str(name or 'Отмена принятия заявки')


def _cancel_accept_group_names():
    names = ["Заполнение заявок", "Врач-диагностики", "Журнал заявок", _request_accept_cancel_group_name()]
    unique = []
    for name in names:
        if name and name not in unique:
            unique.append(name)
    return tuple(unique)


def _user_can_cancel_request_accept(user):
    if not _request_accept_cancel_restricted():
        return False
    if getattr(user, 'is_superuser', False):
        return True
    return user.groups.filter(name=_request_accept_cancel_group_name()).exists()


def _log_request_accept_action(direction, doctor, log_type):
    Log.log(str(direction.pk), log_type, user=doctor, body={})


def _equipment_receive_matches_patient_family(equipment_receive, family):
    fields = getattr(django_settings, 'EQUIPMENT_RECEIVE_FAMILY_MATCH_FIELDS', None) or []
    if not fields:
        return True
    family_norm = (family or '').strip().casefold()
    if not family_norm:
        return False
    for field_name in fields:
        if not isinstance(field_name, str) or not hasattr(equipment_receive, field_name):
            continue
        value = getattr(equipment_receive, field_name)
        if value is None:
            continue
        value_norm = str(value).strip().casefold()
        if not value_norm:
            continue
        if family_norm == value_norm or family_norm in value_norm:
            return True
    return False


def get_allowed_hospital_ids(doctor_profile):
    permissions = PermissionHospitalProtocolDoctorProfile.objects.filter(doctor_profile=doctor_profile)
    return [p.hospital_id for p in permissions if p.hospital_id]


def check_hospital_access(doctor_profile, hospital_id):
    if hospital_id == -1:
        allowed_ids = get_allowed_hospital_ids(doctor_profile)
        if not allowed_ids:
            raise ValueError("У пользователя нет доступа ни к одной организации")
        return allowed_ids
    else:
        allowed_ids = get_allowed_hospital_ids(doctor_profile)
        if hospital_id not in allowed_ids:
            raise ValueError("У пользователя нет доступа к указанной организации")
        return [hospital_id]


@login_required
@group_required('Создание и исполнение заявок', 'Лаборант-диагностики')
def get_requests(request):
    request_data = json.loads(request.body)
    date_from = request_data.get('dateFrom')
    date_to = request_data.get('dateTo')
    search_type = request_data.get('searchType', 'all')
    card_id = request_data.get('cardId')
    only_mine = request_data.get('onlyMine', False)
    offset = request_data.get('offset', 0)
    limit = request_data.get('limit', 50)

    directions = (
        Napravleniya.objects.filter(is_request=True)
        .select_related("client__individual", "doc")
        .prefetch_related('issledovaniya_set__research')
        .prefetch_related('napravleniyafiles_set')
        .order_by("-data_sozdaniya")
    )

    if search_type in ('search', 'card'):
        hospital_id = request.user.doctorprofile.hospital_id
        if hospital_id:
            directions = directions.filter(hospital_id=hospital_id)
        else:
            directions = directions.filter(doc=request.user.doctorprofile)
        if only_mine:
            directions = directions.filter(doc=request.user.doctorprofile)
    else:
        directions = directions.filter(doc=request.user.doctorprofile)

    if search_type == 'card' and card_id:
        directions = directions.filter(client_id=card_id)

    if search_type == 'cancel':
        directions = directions.filter(cancel=True)
    else:
        directions = directions.filter(cancel=False)

    if date_from and date_to:
        try:
            search_date_from = datetime.strptime(date_from, '%d.%m.%Y').date()
            search_date_to = datetime.strptime(date_to, '%d.%m.%Y').date()
            directions = directions.filter(
                data_sozdaniya__date__gte=search_date_from,
                data_sozdaniya__date__lte=search_date_to,
            )
        except ValueError:
            pass

    total_count = directions.count()
    directions_list = list(directions[offset : offset + limit])

    direction_ids = [d.pk for d in directions_list]
    equipment_receives = set(EquipmentReceiveLink.objects.filter(napravleniye_id__in=direction_ids).values_list('napravleniye_id', flat=True))

    hospital_id = request.user.doctorprofile.get_hospital_id()
    synonyms = _titles_for_hospital_from_directions(hospital_id, directions_list)

    rows = []
    for direction in directions_list:
        has_image = direction.pk in equipment_receives
        files = [
            {
                "id": f.pk,
                "name": f.uploaded_file.name.split('/')[-1] if f.uploaded_file else 'Файл',
                "url": f.uploaded_file.url if f.uploaded_file else '',
            }
            for f in direction.napravleniyafiles_set.all()
        ]

        research_titles = []
        for iss in direction.issledovaniya_set.all():
            title = _iss_display_title(iss, hospital_id, synonyms)
            if title:
                research_titles.append(title)

        rows.append(
            {
                "id": direction.pk,
                "patient": direction.client.individual.fio(),
                "datetime": strfdatetime(direction.data_sozdaniya, '%d.%m.%Y %H:%M'),
                "hasImage": has_image,
                "acceptWhoDoctor": True if direction.accept_time else False,
                "hasResult": direction.total_confirmed,
                "hasTextResult": bool((direction.text_result or "").strip()),
                "cardId": direction.client.pk,
                "files": files,
                "researchTitle": research_titles[0] if research_titles else "",
                "isCito": direction.is_cito,
                "creator": direction.doc.get_fio() if direction.doc and direction.doc != request.user.doctorprofile else "",
            }
        )

    return JsonResponse({"rows": rows, "total": total_count, "hasMore": offset + limit < total_count})


@login_required
@group_required('Создание и исполнение заявок', 'Лаборант-диагностики')
def get_equipment_list(request):
    doctor_equipments = DoctorProfileEquipment.objects.filter(doctor_profile=request.user.doctorprofile).select_related('equipment')

    rows = [
        {
            "id": doctor_equipment.equipment.pk,
            "label": doctor_equipment.equipment.title,
        }
        for doctor_equipment in doctor_equipments
        if doctor_equipment.equipment
    ]

    return JsonResponse({"rows": rows})


@login_required
@group_required('Создание и исполнение заявок', 'Лаборант-диагностики')
def get_request_images(request):
    request_data = json.loads(request.body)
    date = request_data.get('date')
    equipment_id = request_data.get('equipmentId')
    page = request_data.get('page', 1)
    page_size = request_data.get('pageSize', 50)
    last_id = request_data.get('lastId')

    if not equipment_id:
        return JsonResponse({"rows": [], "hasMore": False, "total": 0})

    doctor_equipment = DoctorProfileEquipment.objects.filter(doctor_profile=request.user.doctorprofile, equipment_id=equipment_id).first()

    if not doctor_equipment:
        return JsonResponse({"rows": [], "hasMore": False, "total": 0})

    rows = []
    has_more = False
    total = 0

    if date:
        try:
            date_parts = date.split('.')
            search_date = f'{date_parts[2]}-{date_parts[1]}-{date_parts[0]}'
            equipment = doctor_equipment.equipment

            base_queryset = EquipmentReceive.objects.filter(
                created_at__date=search_date,
                equipment_model=equipment,
            ).prefetch_related(
                Prefetch(
                    'request_links',
                    queryset=EquipmentReceiveLink.objects.filter(napravleniye__is_request=True)
                    .select_related('napravleniye__client__individual', 'doc_save_link')
                    .order_by('time_save_link', 'pk'),
                )
            )

            total = base_queryset.count()

            equipment_receives_query = base_queryset.order_by('-created_at')

            if last_id:
                equipment_receives_query = equipment_receives_query.filter(id__lt=last_id)

            offset = (page - 1) * page_size if not last_id else 0
            equipment_receives = equipment_receives_query[offset : offset + page_size + 1]

            equipment_receives_list = list(equipment_receives)

            if len(equipment_receives_list) > page_size:
                has_more = True
                equipment_receives_list = equipment_receives_list[:page_size]
            else:
                has_more = False

            for equipment_receive in equipment_receives_list:
                links = list(equipment_receive.request_links.all())
                request_ids = [link.napravleniye_id for link in links]
                patient_fio = equipment_receive.tag_patient_name or ""
                if links and links[0].napravleniye_id and links[0].napravleniye.client_id:
                    patient_fio = links[0].napravleniye.client.individual.fio()

                rows.append(
                    {
                        "id": equipment_receive.pk,
                        "family": equipment_receive.family,
                        "name": equipment_receive.name,
                        "patronymic": equipment_receive.patronymic,
                        "birthday": equipment_receive.birthday.strftime('%d.%m.%Y') if equipment_receive.birthday else '',
                        "sex": equipment_receive.sex,
                        "patientId": equipment_receive.tag_patient_id,
                        "orderId": equipment_receive.order_id,
                        "patient": patient_fio,
                        "datetime": strfdatetime(equipment_receive.created_at),
                        "linked": bool(request_ids),
                        "requestId": request_ids[0] if request_ids else None,
                        "requestIds": request_ids,
                        "equipmentId": str(equipment_receive.id),
                    }
                )

        except ValueError:
            pass

    return JsonResponse({"rows": rows, "hasMore": has_more, "total": total})


@login_required
@group_required('Создание и исполнение заявок', 'Лаборант-диагностики')
def get_image_details(request):
    request_data = json.loads(request.body)
    image_id = request_data.get('imageId')

    if not image_id:
        return JsonResponse({"success": False, "message": "ID изображения не указан"})

    equipment_receive = (
        EquipmentReceive.objects.select_related('doc_save_link', 'doc_reset_link', 'equipment_model')
        .prefetch_related(
            Prefetch(
                'request_links',
                queryset=EquipmentReceiveLink.objects.filter(napravleniye__is_request=True).select_related('doc_save_link').order_by('time_save_link', 'pk'),
            )
        )
        .get(pk=image_id)
    )

    equipment = equipment_receive.equipment_model

    if not equipment:
        return JsonResponse({"success": False, "message": "Оборудование не найдено"})

    doctor_equipment = DoctorProfileEquipment.objects.filter(doctor_profile=request.user.doctorprofile, equipment=equipment).first()

    if not doctor_equipment:
        return JsonResponse({"success": False, "message": "Нет доступа к этому изображению"})

    request_links = [
        {
            "id": link.napravleniye_id,
            "docSaveLink": link.doc_save_link.get_fio() if link.doc_save_link else None,
            "timeSaveLink": strfdatetime(link.time_save_link) if link.time_save_link else None,
        }
        for link in equipment_receive.request_links.all()
    ]
    first_link = request_links[0] if request_links else None

    details = {
        "id": equipment_receive.pk,
        "studyInstanceUidTag": equipment_receive.study_instance_uid_tag,
        "napravleniyeId": first_link["id"] if first_link else None,
        "requests": request_links,
        "family": equipment_receive.family,
        "name": equipment_receive.name,
        "patronymic": equipment_receive.patronymic,
        "birthday": equipment_receive.birthday.strftime('%d.%m.%Y') if equipment_receive.birthday else None,
        "sex": equipment_receive.sex,
        "patientId": equipment_receive.tag_patient_id,
        "orderId": equipment_receive.order_id,
        "docSaveLink": first_link["docSaveLink"] if first_link else None,
        "timeSaveLink": first_link["timeSaveLink"] if first_link else None,
        "docResetLink": equipment_receive.doc_reset_link.get_fio() if equipment_receive.doc_reset_link else None,
        "timeResetLink": strfdatetime(equipment_receive.time_reset_link) if equipment_receive.time_reset_link else None,
        "createdAt": strfdatetime(equipment_receive.created_at),
        "updatedAt": strfdatetime(equipment_receive.updated_at),
        "linked": bool(request_links),
        "equipmentTitle": equipment.title if equipment else None,
    }

    return JsonResponse({"success": True, "data": details})


def _request_file_name(raw_name):
    name = raw_name if isinstance(raw_name, str) else ""
    name = name.replace("\\", "/").split("/")[-1].strip()
    return name or f"{uuid.uuid4()}.bin"


def _prepare_request_files(files, existing_bytes=0):
    if files is None:
        files = []
    if not isinstance(files, list):
        return "Некорректный список файлов", []

    max_mb = SettingManager._request_creation_files_max_total_mb()
    max_bytes = max_mb * 1024 * 1024
    allowed = set(SettingManager._request_creation_file_extensions())
    decoded = []
    total = existing_bytes
    for file_data in files:
        if not isinstance(file_data, dict):
            return "Некорректный список файлов", []
        url = file_data.get("url") or ""
        if not isinstance(url, str) or not url.startswith("data:"):
            continue
        if "," not in url:
            return "Не удалось прочитать файл", []
        _, data = url.split(",", 1)
        try:
            content = base64.b64decode(data)
        except (ValueError, TypeError):
            return "Не удалось прочитать файл", []
        name = _request_file_name(file_data.get("name"))
        extension = name.rsplit(".", 1)[-1].lower() if "." in name else ""
        if allowed and extension not in allowed:
            return f"Файл «{name}» имеет недопустимое расширение", []
        total += len(content)
        if total > max_bytes:
            return f"Суммарный размер файлов превышает {max_mb} МБ", []
        decoded.append((name, content))
    return None, decoded


def _stored_request_file_size(file_obj):
    uploaded = file_obj.uploaded_file
    if not uploaded:
        return 0
    try:
        return uploaded.size
    except (OSError, ValueError):
        return 0


def _existing_request_files_size(direction):
    return sum(_stored_request_file_size(file_obj) for file_obj in direction.napravleniyafiles_set.all())


def _save_request_files(direction, decoded_files):
    for name, content in decoded_files:
        NapravleniyaFiles(napravleniye=direction, uploaded_file=ContentFile(content, name=name)).save()


def _request_mode_allowed(doctor):
    hospital = getattr(doctor, "hospital", None)
    if hospital is None:
        return True, True, True
    return hospital.request_allow_cito, hospital.request_allow_dynamic, hospital.request_allow_express


def _request_fin_source(card, doctor, fin_source_id):
    try:
        pk = int(fin_source_id)
    except (TypeError, ValueError):
        return None, "Не выбран источник финансирования"
    hospital_id = getattr(doctor, 'hospital_id', None)
    if hospital_id and DisableIstochnikiFinansirovaniya.objects.filter(hospital_id=hospital_id, fin_source_id=pk).exists():
        return None, "Источник финансирования недоступен"
    if doctor.disabled_fin_source.filter(pk=pk).exists():
        return None, "Источник финансирования недоступен"
    source = IstochnikiFinansirovaniya.objects.filter(pk=pk, base_id=card.base_id, hide=False).first()
    if not source:
        return None, "Источник финансирования недоступен"
    return source, None


@login_required
@group_required('Создание и исполнение заявок', 'Лаборант-диагностики')
def create_request(request):
    request_data = json.loads(request.body)
    patient_id = request_data.get('patientId')
    research_id = request_data.get('researchId')
    request_fields = request_data.get('requestFields', {})

    if not patient_id or not research_id:
        return status_response(False, "Не указаны обязательные поля")

    hospital = request.user.doctorprofile.get_hospital()
    if hospital and hospital.only_services_with_hospital_synonym:
        try:
            research_pk = int(research_id)
        except (TypeError, ValueError):
            research_pk = None
        synonyms = TitleResearchHospital.priced_synonyms_for_hospital(hospital.pk, request.user.doctorprofile.pk)
        if not research_pk or research_pk not in synonyms:
            return status_response(False, "Услуга недоступна: нет в действующем прайсе больницы")

    if not request_fields.get('date') or not request_fields.get('time'):
        return status_response(False, "Не указана дата или время исследования")

    try:
        request_code = Napravleniya.normalize_request_code(request_fields.get('requestCode', ''))
    except ValueError as e:
        return status_response(False, str(e))

    card = Card.objects.get(pk=patient_id)

    fin_source, fin_error = _request_fin_source(card, request.user.doctorprofile, request_fields.get('finSource'))
    if fin_error:
        return status_response(False, fin_error)

    file_error, decoded_files = _prepare_request_files(request_fields.get('files', []))
    if file_error:
        return status_response(False, file_error)

    with transaction.atomic():
        allow_cito, allow_dynamic, allow_express = _request_mode_allowed(request.user.doctorprofile)
        is_cito = bool(request_fields.get('cito', False)) if allow_cito else False
        is_dynamic = bool(request_fields.get('isDynamic', False)) if allow_dynamic else False
        is_express = bool(request_fields.get('isExpress', False)) if allow_express else False
        result = Napravleniya.gen_napravleniya_by_issledovaniya(
            client_id=patient_id,
            diagnos="",
            finsource=fin_source.pk,
            history_num="",
            ofname_id=-1,
            doc_current=request.user.doctorprofile,
            researches={-1: [research_id]},
            comments={},
            is_cito=is_cito,
        )

        if not result.get('r'):
            return status_response(False, result.get('message', 'Ошибка создания заявки'))

        direction_id = result['list_id'][0] if result['list_id'] else None
        if not direction_id:
            return status_response(False, "Не удалось получить ID заявки")

        direction = Napravleniya.objects.get(pk=direction_id)

        direction.is_cito = is_cito
        direction.is_dynamic = is_dynamic
        direction.is_express = is_express
        direction.not_send_egisz = bool(request_fields.get('notSendEgisz', False))
        direction.is_request = True
        direction.contrast_amount = request_fields.get('contrastAmount', '')
        direction.dose = request_fields.get('dose', '')
        direction.request_code = request_code
        direction.anatomical_area = Napravleniya.normalize_anatomical_area(request_fields.get('anatomy', ''))
        direction.visit_reason = Napravleniya.normalize_visit_reason(request_fields.get('visitReason', ''))
        direction.anamnesis = request_fields.get('anamnesis', '')
        direction.direction_comment = request_fields.get('comment', '')
        current_contrast = request_fields.get('currentContrast', -1)
        contrast_type = Contrasts.objects.filter(pk=int(current_contrast)).first()
        if contrast_type:
            direction.type_contrast = contrast_type
            direction.text_contrast = contrast_type.title
        direction.fact_research_date = request_fields.get('date', '') or None
        direction.fact_research_time = request_fields.get('time', '') or None
        direction.save(
            update_fields=[
                'is_cito',
                'is_dynamic',
                'is_express',
                'not_send_egisz',
                'is_request',
                'contrast_amount',
                'dose',
                'request_code',
                'anatomical_area',
                'visit_reason',
                'anamnesis',
                'direction_comment',
                'fact_research_date',
                'fact_research_time',
                'type_contrast',
                'text_contrast',
            ]
        )

        _save_request_files(direction, decoded_files)

    direction = Napravleniya.objects.select_related('client__individual', 'hospital', 'type_contrast').get(pk=direction_id)
    research = Researches.objects.filter(pk=research_id).first()
    send_request_to_rentgen_rmq(direction, request.user.doctorprofile, research)

    try:
        spool_order_json(direction)
    except Exception:
        logger.exception('Failed to spool order json for request %s', direction.pk)

    return status_response(True, "Заявка успешно создана", {"requestId": direction_id})


def _direction_image_rows(direction):
    links = EquipmentReceiveLink.objects.filter(napravleniye=direction).select_related('equipment_receive', 'equipment_receive__equipment_model').order_by('time_save_link', 'pk')
    rows = []
    for link in links:
        equipment_receive = link.equipment_receive
        rows.append(
            {
                "id": equipment_receive.pk,
                "studyInstanceUidTag": equipment_receive.study_instance_uid_tag,
                "family": equipment_receive.family,
                "name": equipment_receive.name,
                "patronymic": equipment_receive.patronymic,
                "birthday": equipment_receive.birthday.strftime('%d.%m.%Y') if equipment_receive.birthday else None,
                "sex": equipment_receive.sex,
                "patientId": equipment_receive.tag_patient_id,
                "orderId": equipment_receive.order_id,
                "patient": equipment_receive.tag_patient_name or "",
                "datetime": strfdatetime(equipment_receive.created_at),
                "createdAt": strfdatetime(equipment_receive.created_at),
                "equipmentTitle": equipment_receive.equipment_model.title if equipment_receive.equipment_model else None,
            }
        )
    return rows


@login_required
@group_required('Создание и исполнение заявок', 'Лаборант-диагностики')
def link_image_to_request(request):
    request_data = json.loads(request.body)
    image_id = request_data.get('imageId')
    request_id = request_data.get('requestId')
    unlink = bool(request_data.get('unlink'))

    if not image_id:
        return status_response(False, "ID изображения не указан")
    if not request_id:
        return status_response(False, "ID заявки не указан")

    try:
        equipment_receive = EquipmentReceive.objects.get(pk=image_id)
    except EquipmentReceive.DoesNotExist:
        return status_response(False, "Изображение не найдено")

    equipment = equipment_receive.equipment_model

    if not equipment:
        return status_response(False, "Оборудование не найдено")

    doctor_equipment = DoctorProfileEquipment.objects.filter(doctor_profile=request.user.doctorprofile, equipment=equipment).first()

    if not doctor_equipment:
        return status_response(False, "Нет доступа к этому изображению")

    try:
        napravleniye = Napravleniya.objects.select_related('client__individual').get(pk=request_id, is_request=True, doc=request.user.doctorprofile)
    except Napravleniya.DoesNotExist:
        return status_response(False, "Заявка не найдена")

    with transaction.atomic():
        if unlink:
            if not EquipmentReceiveLink.detach(equipment_receive, napravleniye, request.user.doctorprofile):
                return status_response(False, "Изображение не привязано к этой заявке")
            Log.log(
                str(napravleniye.pk),
                250003,
                request.user.doctorprofile,
                {
                    "imageId": equipment_receive.pk,
                    "requestId": napravleniye.pk,
                    "studyInstanceUid": equipment_receive.study_instance_uid_tag,
                },
            )
            has_image = EquipmentReceiveLink.objects.filter(napravleniye=napravleniye).exists()
            return status_response(True, "Изображение отвязано от заявки", {"requestId": napravleniye.pk, "requestHasImage": has_image})

        patient_family = napravleniye.client.individual.family if napravleniye.client_id else ''
        if not _equipment_receive_matches_patient_family(equipment_receive, patient_family):
            return status_response(False, "Фамилия пациента не совпадает с данными снимка")

        _, created = EquipmentReceiveLink.attach(equipment_receive, napravleniye, request.user.doctorprofile)
        if not created:
            return status_response(True, "Изображение уже привязано к заявке", {"requestId": napravleniye.pk, "requestHasImage": True})

        send_study_link_to_rentgen_rmq(napravleniye, equipment_receive, request.user.doctorprofile)

        try:
            spool_study_link_json(napravleniye, equipment_receive)
        except Exception:
            logger.exception('Failed to spool study link json for request %s', napravleniye.pk)

        return status_response(True, "Изображение успешно привязано к заявке", {"requestId": napravleniye.pk, "requestHasImage": True})


def _is_request_editable(direction):
    return not direction.cancel and not direction.accept_who_doctor_id and not direction.total_confirmed


def _get_request_research_id(direction):
    for iss in direction.issledovaniya_set.all():
        if iss.research_id:
            return iss.research_id
    return None


def _get_request_research_title(direction, hospital_id=None):
    return _first_iss_display_title(direction, hospital_id)


def _build_request_edit_snapshot(direction, hospital_id=None):
    files = [f.uploaded_file.name.split('/')[-1] if f.uploaded_file else 'Файл' for f in direction.napravleniyafiles_set.all()]
    return {
        'researchId': _get_request_research_id(direction),
        'researchTitle': _get_request_research_title(direction, hospital_id),
        'date': str(direction.fact_research_date) if direction.fact_research_date else '',
        'time': direction.fact_research_time.strftime('%H:%M') if direction.fact_research_time else '',
        'dose': direction.dose or '',
        'cito': direction.is_cito,
        'isDynamic': direction.is_dynamic,
        'isExpress': direction.is_express,
        'contrast': direction.text_contrast or '',
        'contrastAmount': direction.contrast_amount or '',
        'requestCode': direction.request_code or '',
        'finSource': direction.istochnik_f_id,
        'finSourceTitle': direction.istochnik_f.title if direction.istochnik_f_id else '',
        'anatomy': direction.anatomical_area or '',
        'visitReason': direction.visit_reason or '',
        'anamnesis': direction.anamnesis or '',
        'comment': direction.direction_comment or '',
        'files': files,
    }


def _build_edit_log_body(old_snapshot, new_snapshot):
    old = {}
    new = {}
    for key in new_snapshot:
        if old_snapshot.get(key) != new_snapshot.get(key):
            old[key] = old_snapshot.get(key)
            new[key] = new_snapshot.get(key)
    return {'old': old, 'new': new} if old else None


@login_required
@group_required('Создание и исполнение заявок', 'Лаборант-диагностики')
def get_request_details(request):
    request_data = json.loads(request.body)
    request_id = request_data.get('requestId')

    if not request_id:
        return JsonResponse({"success": False, "message": "ID заявки не указан"})

    try:
        direction = (
            Napravleniya.objects.select_related('client__individual', 'doc', 'doc_who_create', 'istochnik_f')
            .prefetch_related('issledovaniya_set__research', 'napravleniyafiles_set')
            .get(pk=request_id, is_request=True)
        )
    except Napravleniya.DoesNotExist:
        return JsonResponse({"success": False, "message": "Заявка не найдена"})

    if direction.doc != request.user.doctorprofile:
        return JsonResponse({"success": False, "message": "Нет доступа к этой заявке"})

    researches = []
    hospital_id = request.user.doctorprofile.get_hospital_id()
    for iss in direction.issledovaniya_set.all():
        if iss.research:
            display_title = _iss_display_title(iss, hospital_id)
            researches.append(
                {
                    'id': iss.research.pk,
                    'title': display_title,
                    'short_title': display_title,
                }
            )

    files = []
    for file_obj in direction.napravleniyafiles_set.all():
        files.append(
            {
                'id': file_obj.pk,
                'name': file_obj.uploaded_file.name.split('/')[-1] if file_obj.uploaded_file else 'Файл',
                'url': file_obj.uploaded_file.url if file_obj.uploaded_file else '',
                'size': _stored_request_file_size(file_obj),
            }
        )

    images = _direction_image_rows(direction)
    has_image = bool(images)

    details = {
        "id": direction.pk,
        "patient": direction.client.individual.fio(),
        "cardId": direction.client.pk,
        "datetime": strfdatetime(direction.data_sozdaniya, '%d.%m.%Y %H:%M'),
        "doctor": direction.doc.get_fio() if direction.doc else 'Не указан',
        "factResearchDate": strfdatetime(direction.fact_research_date, '%d.%m.%Y') if direction.fact_research_date else None,
        "factResearchTime": direction.fact_research_time.strftime('%H:%M') if direction.fact_research_time else None,
        "contrastAmount": direction.contrast_amount or '',
        "dose": direction.dose or '',
        "requestCode": direction.request_code or '',
        "finSourceId": direction.istochnik_f_id,
        "finSourceTitle": direction.istochnik_f.title if direction.istochnik_f_id else '',
        "basePk": direction.client.base_id,
        "anatomy": direction.anatomical_area or '',
        "visitReason": direction.visit_reason or '',
        "anamnesis": direction.anamnesis or '',
        "comment": direction.direction_comment or '',
        "isCito": direction.is_cito,
        "isDynamic": direction.is_dynamic,
        "isExpress": direction.is_express,
        "hasImage": has_image,
        "images": images,
        "researches": researches,
        "files": files,
        "contrastText": direction.text_contrast or '',
        "editable": _is_request_editable(direction),
        "researchId": _get_request_research_id(direction),
        "currentContrast": direction.type_contrast_id or -1,
        "editDate": str(direction.fact_research_date) if direction.fact_research_date else '',
        "editTime": direction.fact_research_time.strftime('%H:%M') if direction.fact_research_time else '',
    }

    return JsonResponse({"success": True, "data": details})


@login_required
@group_required('Создание и исполнение заявок', 'Лаборант-диагностики')
def update_request(request):
    request_data = json.loads(request.body)
    request_id = request_data.get('requestId')
    research_id = request_data.get('researchId')
    request_fields = request_data.get('requestFields', {})

    if not request_id:
        return status_response(False, "ID заявки не указан")

    if not research_id:
        return status_response(False, "Не указана услуга")

    if not request_fields.get('date') or not request_fields.get('time'):
        return status_response(False, "Не указана дата или время исследования")

    try:
        request_code = Napravleniya.normalize_request_code(request_fields.get('requestCode', ''))
    except ValueError as e:
        return status_response(False, str(e))

    files = request_fields.get('files', [])

    try:
        direction = (
            Napravleniya.objects.select_related('type_contrast', 'client', 'istochnik_f')
            .prefetch_related('issledovaniya_set__research', 'napravleniyafiles_set')
            .get(pk=request_id, is_request=True)
        )
    except Napravleniya.DoesNotExist:
        return status_response(False, "Заявка не найдена")

    if direction.doc != request.user.doctorprofile:
        return status_response(False, "Нет доступа к этой заявке")

    if not _is_request_editable(direction):
        return status_response(False, "Редактирование доступно только для новых заявок")

    if not Researches.objects.filter(pk=research_id).exists():
        return status_response(False, "Услуга не найдена")

    fin_source, fin_error = _request_fin_source(direction.client, request.user.doctorprofile, request_fields.get('finSource'))
    if fin_error:
        return status_response(False, fin_error)

    file_error, decoded_files = _prepare_request_files(files, existing_bytes=_existing_request_files_size(direction))
    if file_error:
        return status_response(False, file_error)

    with transaction.atomic():
        hospital_id = request.user.doctorprofile.get_hospital_id()
        old_snapshot = _build_request_edit_snapshot(direction, hospital_id)

        iss = direction.issledovaniya_set.first()
        if not iss:
            return status_response(False, "Исследование не найдено")

        old_is_cito = direction.is_cito
        old_research_id = iss.research_id
        old_fin_id = direction.istochnik_f_id
        allow_cito, allow_dynamic, allow_express = _request_mode_allowed(request.user.doctorprofile)
        is_cito = bool(request_fields.get('cito', False)) if allow_cito else direction.is_cito

        if iss.research_id != research_id:
            ParaclinicResult.objects.filter(issledovaniye=iss).exclude(field__group__research_id=research_id).delete()
            iss.research_id = research_id
            iss.save(update_fields=['research'])

        direction.is_cito = is_cito
        if allow_dynamic:
            direction.is_dynamic = bool(request_fields.get('isDynamic', False))
        if allow_express:
            direction.is_express = bool(request_fields.get('isExpress', False))
        direction.istochnik_f = fin_source
        direction.contrast_amount = request_fields.get('contrastAmount', '')
        direction.dose = request_fields.get('dose', '')
        direction.request_code = request_code
        direction.anatomical_area = Napravleniya.normalize_anatomical_area(request_fields.get('anatomy', ''))
        direction.visit_reason = Napravleniya.normalize_visit_reason(request_fields.get('visitReason', ''))
        direction.anamnesis = request_fields.get('anamnesis', '')
        direction.direction_comment = request_fields.get('comment', '')
        current_contrast = request_fields.get('currentContrast', -1)
        contrast_type = Contrasts.objects.filter(pk=int(current_contrast)).first()
        if contrast_type:
            direction.type_contrast = contrast_type
            direction.text_contrast = contrast_type.title
        else:
            direction.type_contrast = None
            direction.text_contrast = ''
        direction.fact_research_date = request_fields.get('date', '') or None
        direction.fact_research_time = request_fields.get('time', '') or None
        direction.save(
            update_fields=[
                'is_cito',
                'is_dynamic',
                'is_express',
                'istochnik_f',
                'contrast_amount',
                'dose',
                'request_code',
                'anatomical_area',
                'visit_reason',
                'anamnesis',
                'direction_comment',
                'fact_research_date',
                'fact_research_time',
                'type_contrast',
                'text_contrast',
            ]
        )

        if old_is_cito != is_cito or old_research_id != research_id or old_fin_id != fin_source.pk:
            from contracts.models import PriceCoast

            price_modifier = IstochnikiFinansirovaniya.get_price_modifier(fin_source, direction.client.work_place_db)
            iss.coast = PriceCoast.get_coast_from_price(iss.research_id, price_modifier, is_cito=is_cito)
            iss.save(update_fields=['coast'])

        _save_request_files(direction, decoded_files)

        direction = Napravleniya.objects.select_related('type_contrast', 'istochnik_f').prefetch_related('issledovaniya_set__research', 'napravleniyafiles_set').get(pk=request_id)
        new_snapshot = _build_request_edit_snapshot(direction, hospital_id)
        log_body = _build_edit_log_body(old_snapshot, new_snapshot)
        if log_body:
            Log.log(key=request_id, type=250002, user=request.user.doctorprofile, body=log_body)

    direction = Napravleniya.objects.select_related('client__individual', 'hospital', 'type_contrast').get(pk=request_id)
    research = Researches.objects.filter(pk=research_id).first()
    send_request_to_rentgen_rmq(direction, request.user.doctorprofile, research)

    if decoded_files:
        try:
            spool_order_json(direction)
        except Exception:
            logger.exception('Failed to spool order json for request %s', direction.pk)

    return status_response(True, "Заявка успешно обновлена")


@login_required
@group_required('Создание и исполнение заявок', 'Лаборант-диагностики', 'Врач-диагностики')
def get_request_params(request):
    request_data = json.loads(request.body)
    request_id = request_data.get('requestId')
    hospital_id = request_data.get('hospitalId', -1)

    if not request_id:
        return JsonResponse({"success": False, "message": "ID заявки не указан"})

    try:
        allowed_hospital_ids = check_hospital_access(request.user.doctorprofile, hospital_id)
    except ValueError as e:
        return JsonResponse({"success": False, "message": str(e)})

    try:
        direction = Napravleniya.objects.select_related('client__individual', 'doc').prefetch_related('napravleniyafiles_set').get(pk=request_id, is_request=True)
    except Napravleniya.DoesNotExist:
        return JsonResponse({"success": False, "message": "Заявка не найдена"})

    if allowed_hospital_ids and direction.hospital_id not in allowed_hospital_ids:
        return JsonResponse({"success": False, "message": "У пользователя нет доступа к этой заявке"})

    params = {}

    if direction.doc:
        params["creator"] = direction.doc.get_fio()

    params["createdAt"] = strfdatetime(direction.data_sozdaniya, '%d.%m.%Y %H:%M')

    if direction.fact_research_date:
        params["researchDate"] = strfdatetime(direction.fact_research_date, '%d.%m.%Y')

    if direction.fact_research_time:
        params["researchTime"] = direction.fact_research_time.strftime('%H:%M')

    if direction.dose:
        params["dose"] = direction.dose

    if direction.contrast_amount:
        params["contrastAmount"] = direction.contrast_amount

    if direction.request_code:
        params["requestCode"] = direction.request_code

    params["isCito"] = direction.is_cito

    images = _direction_image_rows(direction)
    params["hasImage"] = bool(images)
    params["images"] = images
    if images:
        params["imageId"] = images[0]["id"]
        params["imageData"] = images[0]

    if direction.anamnesis:
        params["anamnesis"] = direction.anamnesis

    if direction.direction_comment:
        params["comment"] = direction.direction_comment
    if direction.is_dynamic:
        params["isDynamic"] = direction.is_dynamic
    if direction.is_express:
        params["isExpress"] = direction.is_express
    if direction.text_contrast:
        params["textContrast"] = direction.text_contrast

    files = []
    for file_obj in direction.napravleniyafiles_set.all():
        files.append({"name": file_obj.uploaded_file.name.split('/')[-1] if file_obj.uploaded_file else 'Файл', "url": file_obj.uploaded_file.url if file_obj.uploaded_file else ''})
    params["files"] = files

    return JsonResponse({"success": True, "params": params})


@login_required
@group_required('Создание и исполнение заявок', 'Лаборант-диагностики')
def get_unlinked_requests(request):
    request_data = json.loads(request.body)
    date = request_data.get("date")

    directions = (
        Napravleniya.objects.filter(is_request=True, doc=request.user.doctorprofile)
        .select_related("client__individual")
        .prefetch_related('issledovaniya_set__research')
        .order_by("-data_sozdaniya")
    )

    if date:
        try:
            search_date = datetime.strptime(date, "%d.%m.%Y").date()
            directions = directions.filter(data_sozdaniya__date=search_date)
        except ValueError:
            pass

    rows = []
    hospital_id = request.user.doctorprofile.get_hospital_id()
    synonyms = _titles_for_hospital_from_directions(hospital_id, directions)
    for direction in directions:
        research_titles = []
        for iss in direction.issledovaniya_set.all():
            title = _iss_display_title(iss, hospital_id, synonyms)
            if title:
                research_titles.append(title)

        rows.append(
            {
                "id": direction.pk,
                "patient": direction.client.individual.fio(),
                "datetime": strfdatetime(direction.data_sozdaniya, "%d.%m.%Y %H:%M"),
                "cardId": direction.client.pk,
                "researchTitle": research_titles[0] if research_titles else "",
            }
        )

    return JsonResponse({"rows": rows})


def _synonyms_by_direction_hospital(directions):
    research_ids_by_hospital = {}
    for direction in directions:
        if not direction.hospital_id:
            continue
        ids = research_ids_by_hospital.setdefault(direction.hospital_id, [])
        for iss in direction.issledovaniya_set.all():
            if iss.research_id:
                ids.append(iss.research_id)
    return {hospital_id: TitleResearchHospital.get_titles_for_hospital(hospital_id, research_ids) for hospital_id, research_ids in research_ids_by_hospital.items()}


def direction_to_request(direction, doctor_profile, synonyms=None):
    hospital_id = direction.hospital_id
    research_titles = []
    podrzdeleniye_titles = []
    for iss in direction.issledovaniya_set.all():
        title = _iss_display_title(iss, hospital_id, synonyms)
        if title:
            research_titles.append(title)
        podrzdeleniye_titles.append(iss.research.podrazdeleniye.title if iss.research and iss.research.podrazdeleniye else "-")

    return {
        "id": direction.pk,
        "patient": direction.client.individual.fio(short=True),
        "family": direction.client.individual.family or "",
        "clinic": direction.doc.get_hospital_title() if direction.doc else "Не указан",
        "datetime": strfdatetime(direction.data_sozdaniya, "%H:%M"),
        "orderDate": strfdatetime(direction.data_sozdaniya, "%d.%m"),
        "research": research_titles[0] if research_titles else "",
        "podrzdeleniye": podrzdeleniye_titles[0] if podrzdeleniye_titles else "-",
        "cardId": direction.client.pk,
        "waitFill": not direction.total_confirmed,
        "cito": direction.is_cito,
        "accepted": direction.accept_who_doctor is not None,
        "acceptedAt": strfdatetime(direction.accept_time) if direction.accept_time else None,
        "acceptedBy": direction.accept_who_doctor.get_fio() if direction.accept_who_doctor else None,
        "acceptedByCurrentUser": direction.accept_who_doctor == doctor_profile if direction.accept_who_doctor else False,
        "doctorCancelAcceptUntilTs": _doctor_cancel_accept_until_ts(direction),
    }


def _parse_date_range(date_from, date_to, max_days=None):
    if max_days is None:
        max_days = get_requests_journal_max_period_days()
    if not date_from or not date_to:
        return None, None, None

    try:
        search_date_from = datetime.strptime(date_from, '%d.%m.%Y').date()
        search_date_to = datetime.strptime(date_to, '%d.%m.%Y').date()
    except ValueError:
        return None, None, 'Некорректный формат даты'

    if search_date_from > search_date_to:
        search_date_from, search_date_to = search_date_to, search_date_from

    if (search_date_to - search_date_from).days > max_days:
        return None, None, f'Период не может превышать {max_days} дней'

    return search_date_from, search_date_to, None


def _get_research_title(direction, hospital_id=None):
    return _first_iss_display_title(direction, hospital_id)


def _get_last_confirmed_issledovaniya(direction):
    confirmed = [iss for iss in direction.issledovaniya_set.all() if iss.time_confirmation]
    if not confirmed:
        return None
    return max(confirmed, key=lambda iss: iss.time_confirmation)


def _get_request_status_label(direction):
    if direction.cancel:
        return 'Скрыта'
    if direction.total_confirmed:
        return 'Исполнена'
    if direction.accept_who_doctor_id:
        return 'В работе'
    if direction.is_cito:
        return 'CITO'
    return 'Новая'


def _get_journal_doctor_fio(direction, confirmed_by):
    if direction.total_confirmed and confirmed_by:
        return confirmed_by
    if direction.accept_who_doctor:
        return direction.accept_who_doctor.get_fio()
    return '—'


def direction_to_all_list_row(direction, hospital_id=None, can_cancel_accept=False, check_signing=False):
    last_confirmed = _get_last_confirmed_issledovaniya(direction)
    confirmed_by = None
    if last_confirmed:
        if last_confirmed.doc_confirmation:
            confirmed_by = last_confirmed.doc_confirmation.get_fio()
        elif last_confirmed.doc_confirmation_string:
            confirmed_by = last_confirmed.doc_confirmation_string

    hospital_title = 'Не указана'
    if direction.hospital:
        hospital_title = direction.hospital.short_title or direction.hospital.title

    return {
        'id': direction.pk,
        'hospital': hospital_title,
        'patient': direction.client.individual.fio(short=True),
        'research': _get_research_title(direction, hospital_id),
        'doctorFio': _get_journal_doctor_fio(direction, confirmed_by),
        'createdAt': strfdatetime(direction.data_sozdaniya, '%d.%m.%Y %H:%M'),
        'acceptedAt': strfdatetime(direction.accept_time, '%d.%m.%Y %H:%M') if direction.accept_time else None,
        'acceptedBy': direction.accept_who_doctor.get_fio() if direction.accept_who_doctor else None,
        'confirmedAt': strfdatetime(direction.last_confirmed_at, '%d.%m.%Y %H:%M') if direction.last_confirmed_at else None,
        'confirmedBy': confirmed_by,
        'status': _get_request_status_label(direction),
        'cito': direction.is_cito,
        'hidden': direction.cancel,
        'canHide': not direction.cancel,
        'canCancelAccept': bool(
            can_cancel_accept
            and direction.accept_who_doctor_id
            and not direction.total_confirmed
            and not direction.cancel
            and not any(iss.time_confirmation for iss in direction.issledovaniya_set.all())
        ),
        'totallySigned': bool(direction.eds_total_signed) if check_signing else False,
        'hasSnils': bool(check_signing and direction.client_id and direction.client.get_card_documents(check_has_type=['СНИЛС'])),
    }


def _apply_status_filter(directions, statuses):
    if not statuses:
        return directions.filter(cancel=False)

    status_filter = Q()
    if 'hidden' in statuses:
        status_filter |= Q(cancel=True)
    if 'new' in statuses:
        status_filter |= Q(accept_who_doctor__isnull=True, total_confirmed=False, cancel=False)
    if 'cito' in statuses:
        status_filter |= Q(is_cito=True, cancel=False)
    if 'accepted' in statuses:
        status_filter |= Q(accept_who_doctor__isnull=False, total_confirmed=False, cancel=False)
    if 'confirmed' in statuses:
        status_filter |= Q(total_confirmed=True, cancel=False)

    return directions.filter(status_filter).distinct()


def _parse_mo_sign_filter(request_data):
    mode = str(request_data.get('moSignFilter') or '').strip()
    if mode in ('required', 'signed'):
        return mode
    if mode in ('none', 'off'):
        return ''
    if request_data.get('signFromMo'):
        return 'required'
    return ''


def _cda_protocol_sign(sign_type):
    return (
        DocumentSign.objects.filter(
            sign_type=sign_type,
            document__direction_id=OuterRef('pk'),
            document__is_archive=False,
            document__file_type__iexact=DirectionDocument.CDA,
        )
        .exclude(document__file='')
        .exclude(document__file__isnull=True)
    )


def _apply_sign_from_mo_filter(directions, mode):
    doctor_signed_cda = _cda_protocol_sign('Врач')
    mo_signed_cda = _cda_protocol_sign('Медицинская организация')
    directions = directions.filter(Exists(doctor_signed_cda))
    if mode == 'signed':
        return directions.filter(Exists(mo_signed_cda))
    if mode == 'required':
        return directions.exclude(Exists(mo_signed_cda))
    return directions


def _apply_doctor_filter(directions, doctor_id, statuses):
    if not doctor_id or doctor_id == -1:
        return directions

    doctor_q = Q()

    if not statuses:
        doctor_q = (
            Q(doc_id=doctor_id)
            | Q(accept_who_doctor_id=doctor_id)
            | Q(
                issledovaniya__doc_confirmation_id=doctor_id,
                issledovaniya__time_confirmation__isnull=False,
            )
        )
    else:
        if 'new' in statuses:
            doctor_q |= Q(
                doc_id=doctor_id,
                accept_who_doctor__isnull=True,
                total_confirmed=False,
                is_cito=False,
            )
        if 'cito' in statuses:
            doctor_q |= Q(is_cito=True) & (
                Q(doc_id=doctor_id, accept_who_doctor__isnull=True, total_confirmed=False)
                | Q(accept_who_doctor_id=doctor_id, total_confirmed=False)
                | Q(
                    total_confirmed=True,
                    issledovaniya__doc_confirmation_id=doctor_id,
                    issledovaniya__time_confirmation__isnull=False,
                )
            )
        if 'accepted' in statuses:
            doctor_q |= Q(accept_who_doctor_id=doctor_id, total_confirmed=False)
        if 'confirmed' in statuses:
            doctor_q |= Q(
                total_confirmed=True,
                issledovaniya__doc_confirmation_id=doctor_id,
                issledovaniya__time_confirmation__isnull=False,
            )

    return directions.filter(doctor_q).distinct()


def _apply_sort(directions, sort_by, sort_dir, default_order='-data_sozdaniya'):
    allowed_sort_fields = {
        'created': 'data_sozdaniya',
        'accepted': 'accept_time',
        'confirmed': 'last_confirmed_at',
        'status': 'status_sort',
    }
    if sort_by not in allowed_sort_fields:
        return directions.order_by(default_order, '-pk')

    if sort_dir not in ('asc', 'desc'):
        sort_dir = 'desc'

    if sort_by == 'status':
        directions = directions.annotate(
            status_sort=Case(
                When(cancel=True, then=Value(4)),
                When(total_confirmed=True, then=Value(3)),
                When(accept_who_doctor__isnull=False, total_confirmed=False, then=Value(2)),
                When(is_cito=True, then=Value(1)),
                default=Value(0),
                output_field=IntegerField(),
            )
        )

    prefix = '' if sort_dir == 'asc' else '-'
    field = allowed_sort_fields[sort_by]
    return directions.order_by(f'{prefix}{field}', '-pk')


def _get_visible_hospitals():
    return Hospitals.objects.filter(hide=False).order_by('short_title', 'title')


def _get_diagnostic_doctors_options(hospital_id=-1):
    if hospital_id and hospital_id != -1:
        hospital = _get_visible_hospitals().filter(pk=hospital_id).first()
    else:
        hospital = Hospitals.get_default_hospital()

    doctors = [{'id': -1, 'label': 'Все'}]
    if not hospital:
        return doctors

    diagnostic_doctors = (
        DoctorProfile.objects.filter(
            hospital=hospital,
            dismissed=False,
            user__groups__name='Врач-диагностики',
        )
        .distinct()
        .order_by('fio')
    )
    doctors.extend({'id': doctor.pk, 'label': doctor.get_fio()} for doctor in diagnostic_doctors)
    return doctors


def _parse_journal_direction_number(value):
    if isinstance(value, bool) or isinstance(value, float):
        return None, 'Некорректный номер'
    if isinstance(value, int):
        if value > 0:
            return value, None
        return None, 'Некорректный номер'
    text = str(value).strip()
    if not text.isdigit():
        return None, 'Некорректный номер'
    number = int(text)
    if number <= 0:
        return None, 'Некорректный номер'
    return number, None


def _journal_base_queryset():
    return (
        Napravleniya.objects.filter(is_request=True)
        .select_related(
            'client__individual',
            'doc',
            'hospital',
            'accept_who_doctor',
        )
        .prefetch_related(
            'issledovaniya_set__research',
            'issledovaniya_set__doc_confirmation',
        )
    )


def _requests_journal_response(request, directions, offset, limit, check_signing=False):
    total = directions.count()
    if limit is None:
        directions_list = list(directions[offset:])
    else:
        directions_list = list(directions[offset : offset + limit])
    user_hospital_id = request.user.doctorprofile.get_hospital_id()
    can_cancel_accept = _user_can_cancel_request_accept(request.user)
    rows = [
        direction_to_all_list_row(
            direction,
            user_hospital_id,
            can_cancel_accept,
            check_signing,
        )
        for direction in directions_list
    ]
    filter_options = _get_all_list_filter_options(user_hospital_id)
    return JsonResponse(
        {
            'rows': rows,
            'total': total,
            'maxPeriodDays': get_requests_journal_max_period_days(),
            **filter_options,
        }
    )


def _get_all_list_filter_options(hospital_id=-1):
    hospitals = [
        {'id': -1, 'label': 'Все'},
        *[{'id': hospital.pk, 'label': hospital.short_title or hospital.title} for hospital in _get_visible_hospitals()],
    ]

    return {
        'hospitals': hospitals,
        'doctors': _get_diagnostic_doctors_options(hospital_id),
    }


@login_required
@group_required('Журнал заявок')
def get_requests_all_list(request):
    request_data = json.loads(request.body)
    hospital_id = request_data.get('hospitalId', -1)
    try:
        hospital_id = int(hospital_id)
    except (TypeError, ValueError):
        hospital_id = -1

    if request_data.get('optionsOnly'):
        return JsonResponse(
            {
                'rows': [],
                'total': 0,
                'maxPeriodDays': get_requests_journal_max_period_days(),
                **_get_all_list_filter_options(hospital_id),
            }
        )

    date_type = request_data.get('dateType', 'created')
    date_from = request_data.get('dateFrom')
    date_to = request_data.get('dateTo')
    doctor_id = request_data.get('doctorId', -1)
    statuses = request_data.get('statuses') or []
    mo_sign_filter = _parse_mo_sign_filter(request_data)
    sort_by = request_data.get('sortBy', '')
    sort_dir = request_data.get('sortDir', 'desc')
    try:
        offset = int(request_data.get('offset', 0) or 0)
    except (TypeError, ValueError):
        offset = 0
    if offset < 0:
        offset = 0
    raw_limit = request_data.get('limit', None)
    limit = None
    if raw_limit not in (None, '', 0, '0'):
        try:
            limit = int(raw_limit)
        except (TypeError, ValueError):
            limit = None
        if limit is not None and limit <= 0:
            limit = None

    raw_direction_number = request_data.get('directionNumber', None)
    if raw_direction_number not in (None, ''):
        direction_pk, number_error = _parse_journal_direction_number(raw_direction_number)
        if number_error:
            return JsonResponse({'rows': [], 'total': 0, 'error': number_error})
        directions = _journal_base_queryset().filter(pk=direction_pk)
        if mo_sign_filter:
            directions = _apply_sign_from_mo_filter(directions, mo_sign_filter)
        directions = _apply_sort(directions, sort_by, sort_dir)
        return _requests_journal_response(request, directions, offset, limit, check_signing=bool(mo_sign_filter))

    date_type_fields = {
        'created': 'data_sozdaniya__date',
        'accepted': 'accept_time__date',
        'confirmed': 'last_confirmed_at__date',
    }
    date_type_orders = {
        'created': '-data_sozdaniya',
        'accepted': '-accept_time',
        'confirmed': '-last_confirmed_at',
    }
    if date_type not in date_type_fields:
        date_type = 'created'

    search_date_from, search_date_to, date_error = _parse_date_range(date_from, date_to)
    if date_error:
        return JsonResponse({'rows': [], 'total': 0, 'error': date_error})

    if not search_date_from or not search_date_to:
        return JsonResponse({'rows': [], 'total': 0, 'error': 'Укажите период дат'})

    date_field = date_type_fields[date_type]
    date_filter = {
        f'{date_field}__gte': search_date_from,
        f'{date_field}__lte': search_date_to,
    }

    directions = _journal_base_queryset().filter(**date_filter).filter(Q(hospital__isnull=True) | Q(hospital__hide=False))

    directions = _apply_status_filter(directions, statuses)

    if hospital_id and hospital_id != -1:
        if not _get_visible_hospitals().filter(pk=hospital_id).exists():
            return JsonResponse({'rows': [], 'total': 0, 'error': 'Больница недоступна'})
        directions = directions.filter(hospital_id=hospital_id)

    directions = _apply_doctor_filter(directions, doctor_id, statuses)
    if mo_sign_filter:
        directions = _apply_sign_from_mo_filter(directions, mo_sign_filter)
    patient_family = str(request_data.get('patientFamily') or '').strip()
    if patient_family:
        directions = directions.filter(client__individual__family__istartswith=patient_family)
    directions = _apply_sort(directions, sort_by, sort_dir, default_order=date_type_orders[date_type])
    return _requests_journal_response(request, directions, offset, limit, check_signing=bool(mo_sign_filter))


@login_required
@group_required("Заполнение заявок", "Врач-диагностики")
def get_requests_by_status(request):
    request_data = json.loads(request.body)
    date_from = request_data.get("dateFrom")
    date_to = request_data.get("dateTo")
    is_done = request_data.get("isDone", False)
    hospital_id = request_data.get("hospitalId", -1)

    try:
        allowed_hospital_ids = check_hospital_access(request.user.doctorprofile, hospital_id)
    except ValueError as e:
        return JsonResponse({"rows": [], "error": str(e)})

    date_filter = {}
    if date_from and date_to:
        try:
            search_date_from = datetime.strptime(date_from, '%d.%m.%Y').date()
            search_date_to = datetime.strptime(date_to, '%d.%m.%Y').date()
            if search_date_from > search_date_to:
                search_date_from, search_date_to = search_date_to, search_date_from
            if (search_date_to - search_date_from).days > 40:
                return JsonResponse({"rows": [], "error": "Период не может превышать 40 дней"})
            if SettingManager.get('show_directions_with_link_image', default='true', default_type='b'):
                date_filter = {
                    'equipment_receive_links__isnull': False,
                    'equipment_receive_links__time_save_link__date__gte': search_date_from,
                    'equipment_receive_links__time_save_link__date__lte': search_date_to,
                }
            else:
                date_filter = {
                    'data_sozdaniya__date__gte': search_date_from,
                    'data_sozdaniya__date__lte': search_date_to,
                }
        except ValueError:
            pass
    elif request_data.get("date"):
        search_date = '-'.join(request_data.get("date").split(".")[::-1])
        if SettingManager.get('show_directions_with_link_image', default='true', default_type='b'):
            date_filter = {
                'equipment_receive_links__isnull': False,
                'equipment_receive_links__time_save_link__date': search_date,
            }
        else:
            date_filter = {'data_sozdaniya__date': search_date}

    directions = Napravleniya.objects.filter(is_request=True, **date_filter).select_related("client__individual", "doc", "accept_who_doctor").prefetch_related("issledovaniya_set__research")

    if allowed_hospital_ids:
        directions = directions.filter(hospital_id__in=allowed_hospital_ids)

    if is_done:
        directions = directions.filter(issledovaniya__doc_confirmation=request.user.doctorprofile, total_confirmed=True).order_by("-issledovaniya__time_confirmation").distinct()
    else:
        directions = (
            directions.filter(
                total_confirmed=False,
            )
            .filter(
                Q(accept_who_doctor__isnull=True) | Q(accept_who_doctor=request.user.doctorprofile),
            )
            .order_by("-last_confirmed_at")
            .distinct()
        )
    directions = directions.filter(cancel=False)

    directions_list = list(directions)
    synonyms_by_hospital = _synonyms_by_direction_hospital(directions_list)

    rows = []
    for direction in directions_list:
        rows.append(direction_to_request(direction, request.user.doctorprofile, synonyms_by_hospital.get(direction.hospital_id)))
    filter_department = list(set([i.get("podrzdeleniye", "-") for i in rows]))

    if not is_done:
        rows.sort(key=lambda x: (not x["cito"], -int(x["datetime"].replace(":", ""))))
    return JsonResponse({"rows": rows, "filterDepartment": filter_department})


@login_required
@group_required("Заполнение заявок", "Врач-диагностики")
def get_request_by_number(request):
    request_data = json.loads(request.body)
    number = request_data.get("number")
    hospital_id = request_data.get("hospitalId", -1)

    try:
        allowed_hospital_ids = check_hospital_access(request.user.doctorprofile, hospital_id)
    except ValueError as e:
        return JsonResponse({"request": None, "error": str(e)})

    try:
        direction = Napravleniya.objects.get(pk=number, is_request=True)

        if allowed_hospital_ids and direction.hospital_id not in allowed_hospital_ids:
            return JsonResponse({"request": None, "error": "У пользователя нет доступа к этой заявке"})

        return JsonResponse({"request": direction_to_request(direction, request.user.doctorprofile)})
    except Napravleniya.DoesNotExist:
        return JsonResponse({"request": None, "error": "Заявка не найдена"})


@login_required
@group_required("Заполнение заявок", "Врач-диагностики")
def accept_request(request):
    request_data = json.loads(request.body)
    request_id = request_data.get("requestId")
    hospital_id = request_data.get("hospitalId", -1)

    if not request_id:
        return status_response(False, "ID заявки не указан")

    try:
        allowed_hospital_ids = check_hospital_access(request.user.doctorprofile, hospital_id)
    except ValueError as e:
        return status_response(False, str(e))

    with transaction.atomic():
        direction = Napravleniya.objects.select_for_update().get(pk=request_id, is_request=True)

        if allowed_hospital_ids and direction.hospital_id not in allowed_hospital_ids:
            return status_response(False, "У пользователя нет доступа к этой заявке")

        if direction.accept_who_doctor:
            if direction.accept_who_doctor == request.user.doctorprofile:
                return status_response(True, "Заявка уже принята вами")
            return status_response(False, "Заявка уже принята другим пользователем")

        now = timezone.now()
        direction.accept_who_doctor = request.user.doctorprofile
        direction.accept_time = now
        direction.save(update_fields=["accept_who_doctor", "accept_time"])
        _log_request_accept_action(direction, request.user.doctorprofile, 250004)

    return status_response(True, "Заявка успешно принята", {"doctorCancelAcceptUntilTs": _doctor_cancel_accept_until_ts(direction)})


@login_required
@group_required(*_cancel_accept_group_names())
def cancel_accept_request(request):
    request_data = json.loads(request.body)
    request_id = request_data.get("requestId")
    hospital_id = request_data.get("hospitalId", -1)

    if not request_id:
        return status_response(False, "ID заявки не указан")

    restricted = _request_accept_cancel_restricted()
    allowed_hospital_ids = None
    if not restricted:
        try:
            allowed_hospital_ids = check_hospital_access(request.user.doctorprofile, hospital_id)
        except ValueError as e:
            return status_response(False, str(e))
    elif not _user_can_cancel_request_accept(request.user):
        return status_response(False, "Отменить принятие может только администратор или пользователь с ролью отмены принятия")

    with transaction.atomic():
        direction = Napravleniya.objects.select_for_update().get(pk=request_id, is_request=True)

        if allowed_hospital_ids is not None and direction.hospital_id not in allowed_hospital_ids:
            return status_response(False, "У пользователя нет доступа к этой заявке")

        if not direction.accept_who_doctor:
            return status_response(False, "Заявка не принята")

        if not restricted and direction.accept_who_doctor != request.user.doctorprofile:
            return status_response(False, "Отменить принятие может только тот, кто принял заявку")

        if not restricted and _doctor_accept_cancel_expired(direction):
            minutes = _request_accept_doctor_cancel_minutes()
            return status_response(False, f"Снять принятие можно в течение {minutes} мин. после принятия")

        confirmed_researches = direction.issledovaniya_set.filter(time_confirmation__isnull=False)
        if direction.total_confirmed or confirmed_researches.exists():
            return status_response(False, "Нельзя отменить принятие заявки, которая уже исполнена")

        direction.accept_who_doctor = None
        direction.accept_time = None
        direction.save(update_fields=["accept_who_doctor", "accept_time"])
        _log_request_accept_action(direction, request.user.doctorprofile, 250005)

    return status_response(True, "Принятие заявки отменено")


WORK_SCHEDULE_DAYS = (
    ("mon", "Понедельник"),
    ("tue", "Вторник"),
    ("wed", "Среда"),
    ("thu", "Четверг"),
    ("fri", "Пятница"),
    ("sat", "Суббота"),
    ("sun", "Воскресенье"),
)
WORK_SCHEDULE_TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


def _empty_work_schedule():
    return {day: {"from": "", "to": ""} for day, _title in WORK_SCHEDULE_DAYS}


def _clock(value):
    text = str(value or "").strip()
    if len(text) >= 5 and text[2] == ":":
        return text[:5]
    return text


def _normalize_work_schedule(raw):
    schedule = _empty_work_schedule()
    if not isinstance(raw, dict):
        return schedule
    for day, _title in WORK_SCHEDULE_DAYS:
        row = raw.get(day)
        if not isinstance(row, dict):
            continue
        schedule[day] = {"from": _clock(row.get("from")), "to": _clock(row.get("to"))}
    return schedule


def _validate_work_schedule(raw):
    if not isinstance(raw, dict):
        return None, "Некорректный режим работы"
    schedule = _empty_work_schedule()
    for day, title in WORK_SCHEDULE_DAYS:
        row = raw.get(day) or {}
        if not isinstance(row, dict):
            return None, "Некорректный режим работы"
        start = _clock(row.get("from"))
        end = _clock(row.get("to"))
        if not start and not end:
            continue
        if not WORK_SCHEDULE_TIME_RE.match(start) or not WORK_SCHEDULE_TIME_RE.match(end):
            return None, f"{title}: укажите время с и по"
        if end <= start:
            return None, f"{title}: время «по» должно быть позже «с»"
        schedule[day] = {"from": start, "to": end}
    return schedule, None


def _current_hospital(request):
    profile = getattr(request.user, "doctorprofile", None)
    if not profile:
        return None
    return profile.get_hospital()


@login_required
@group_required("Создание и исполнение заявок")
def get_work_schedule(request):
    hospital = _current_hospital(request)
    if not hospital:
        return status_response(False, "Организация не найдена")
    return status_response(True, data={"schedule": _normalize_work_schedule(hospital.work_schedule)})


@login_required
@group_required("Создание и исполнение заявок")
def save_work_schedule(request):
    request_data = json.loads(request.body)
    schedule, error = _validate_work_schedule(request_data.get("schedule"))
    if error:
        return status_response(False, error)
    hospital = _current_hospital(request)
    if not hospital:
        return status_response(False, "Организация не найдена")
    hospital.work_schedule = schedule
    hospital.save(update_fields=["work_schedule"])
    return status_response(True, "Режим работы сохранён", {"schedule": schedule})


@login_required
@group_required("Заполнение заявок", "Врач-диагностики")
def get_permissions_doctor(request):
    access_hospital = PermissionHospitalProtocolDoctorProfile.get_access_hospital_by_doctor(request.user.doctorprofile)
    return JsonResponse({"hospitals": access_hospital})
