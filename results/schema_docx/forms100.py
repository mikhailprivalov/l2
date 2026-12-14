from io import BytesIO

import pytz
import qrcode

from api.dicom import search_dicom_study
from appconf.manager import SettingManager
from directions.models import DirectionDocument, DocumentSign, Napravleniya, Issledovaniya, ParaclinicResult
from directory.models import ParaclinicInputField, ParaclinicInputGroups
from docx.shared import Mm
from docxtpl import DocxTemplate, InlineImage
import os
import datetime
from pdfrw import PdfReader, PdfWriter
from PIL import Image, ImageDraw, ImageFont

from integration_framework.models import EquipmentReceive
from laboratory.settings import COMMAND_DOCX_2_PDF, FONTS_FOLDER
from results.schema_docx.paraclinic_files import append_paraclinic_images_to_pdf, hospital_for_paraclinic_pdf_appendix
from results.sql_func import get_paraclinic_result_by_iss, get_paraclinic_results_by_direction
from slog.models import Log
from hospitals.models import TitleResearchHospital
from utils.dates import normalize_date
import simplejson as json


def _certificate_signs(direction):
    last_time_confirm = direction.last_time_confirm()
    document_for_sign = DirectionDocument.objects.filter(
        direction=direction,
        last_confirmed_at=last_time_confirm,
        is_archive=False,
        file_type=DirectionDocument.PDF,
    ).first()
    if not document_for_sign:
        return []
    signs = []
    seen = set()
    queryset = DocumentSign.objects.filter(document=document_for_sign, sign_certificate__isnull=False).select_related("sign_certificate")
    for sign in queryset:
        thumbprint = sign.sign_certificate.thumbprint
        if thumbprint in seen:
            continue
        seen.add(thumbprint)
        signs.append(sign)
    return signs


def _text_size(font, text):
    bbox = font.getbbox(text)
    return bbox[2] - bbox[0], bbox[3] - bbox[1]


def _certificate_stamp_image(signs):
    font_bold = ImageFont.truetype(os.path.join(FONTS_FOLDER, "FreeSansBold.ttf"), 28)
    font = ImageFont.truetype(os.path.join(FONTS_FOLDER, "FreeSans.ttf"), 22)
    padding = 18
    line_gap = 8
    block_gap = 16
    blocks = []
    max_width = 0
    total_height = 0
    for sign in signs:
        certificate = sign.sign_certificate
        valid_from = certificate.valid_from.strftime("%d.%m.%Y") if certificate.valid_from else ""
        valid_to = certificate.valid_to.strftime("%d.%m.%Y") if certificate.valid_to else ""
        lines = [
            ("ДОКУМЕНТ ПОДПИСАН ЭЛЕКТРОННОЙ ПОДПИСЬЮ", font_bold),
            (f"Сертификат: {certificate.thumbprint or ''}", font),
            (f"Владелец: {certificate.owner or ''}", font),
            (f"Действителен с {valid_from} по {valid_to}", font),
        ]
        measured = []
        block_width = 0
        block_height = padding * 2
        for text, line_font in lines:
            width, height = _text_size(line_font, text)
            measured.append((text, line_font, height))
            block_width = max(block_width, width)
            block_height += height + line_gap
        block_width += padding * 2
        blocks.append((measured, block_width, block_height))
        max_width = max(max_width, block_width)
        total_height += block_height + block_gap
    if not blocks:
        return None
    total_height -= block_gap
    image = Image.new("RGB", (max_width, total_height), "white")
    draw = ImageDraw.Draw(image)
    top = 0
    for measured, block_width, block_height in blocks:
        box = (0, top, block_width - 1, top + block_height - 1)
        if hasattr(draw, "rounded_rectangle"):
            draw.rounded_rectangle(box, radius=12, outline="black", width=2)
        else:
            draw.rectangle(box, outline="black", width=2)
        text_top = top + padding
        for text, line_font, height in measured:
            draw.text((padding, text_top), text, fill="black", font=line_font)
            text_top += height + line_gap
        top += block_height + block_gap
    buffer = BytesIO()
    image.save(buffer, format="PNG")
    buffer.seek(0)
    buffer.width_px = image.width
    buffer.height_px = image.height
    return buffer


def qr_code_image(doc, link, size_mm=20):
    link = (link or "").strip()
    if not link:
        return ""
    image = qrcode.make(link)
    buffer = BytesIO()
    image.save(buffer, format="PNG")
    buffer.seek(0)
    return InlineImage(doc, buffer, width=Mm(size_mm), height=Mm(size_mm))


def stamp_doctor_value(doc, direction, doctor):
    signs = _certificate_signs(direction) if direction else []
    if signs:
        try:
            image = _certificate_stamp_image(signs)
        except Exception as exc:
            Log.log(key=getattr(direction, "pk", ""), type=997, body={getattr(direction, "pk", ""): {"error": str(exc), "message": "Штамп сертификата"}})
            image = None
        if image:
            width_mm = 90
            height_mm = width_mm * image.height_px / image.width_px
            return InlineImage(doc, image, width=Mm(width_mm), height=Mm(height_mm))
    return get_stamp_doctor_image(doc, doctor)


def get_stamp_doctor_image(doc, doctor):
    if not doctor:
        return ""
    stamp_path = doctor.get_signature_stamp_pdf()
    if not stamp_path or not os.path.exists(stamp_path):
        return ""
    width = doctor.width_stamp_jpg if doctor.width_stamp_jpg else 35
    height = doctor.height_stamp_jpg if doctor.height_stamp_jpg else 35
    return InlineImage(doc, stamp_path, width=Mm(width), height=Mm(height))


def _research_title_for_user(iss, user):
    fallback = iss.research.title if iss.research else ""
    hospital_id = TitleResearchHospital.hospital_id_from_user(user)
    return TitleResearchHospital.get_display_title(hospital_id, iss.research, fallback)


def transform_value(field_value, type_field):
    result = ""
    if type_field == 1:
        result = normalize_date(field_value)
    if type_field == 34:
        try:
            field_json = json.loads(field_value)
            code = field_json.get("code")
            title = field_json.get("title")
            result = f"{code} - {title}"
        except:
            result = ""
    return result


def _print_doctor(iss):
    if not iss:
        return None
    return iss.pdf_print_doctor() or iss.doc_confirmation


def _profile_print_doctor(iss):
    doctor = iss.pdf_print_doctor() if iss else None
    if doctor and iss._pdf_uses_hospital_profile(doctor):
        return doctor
    return None


def _confirmer_doctor_fio(field_value, iss, print_doctor):
    if not field_value or not iss or not iss.doc_confirmation_id or not print_doctor:
        return None
    try:
        data = json.loads(field_value) if isinstance(field_value, str) else field_value
    except Exception:
        return None
    if not isinstance(data, dict):
        return None
    try:
        doctor_id = int(data.get("id"))
    except (TypeError, ValueError):
        return None
    if doctor_id != iss.doc_confirmation_id:
        return None
    return print_doctor.get_full_fio()


def _docx_field_value(field_value, field_type, default_value, iss, print_doctor):
    default_value = default_value or ""
    if print_doctor:
        if "%docprofile" in default_value:
            return print_doctor.get_full_fio()
        if "%doc_position" in default_value:
            return print_doctor.get_position() or ""
        if field_type == 35:
            replaced = _confirmer_doctor_fio(field_value, iss, print_doctor)
            if replaced is not None:
                return replaced
    if field_type in (1, 34):
        return transform_value(field_value, field_type)
    return field_value


def _field_default_values(iss):
    if not iss or not iss.research_id:
        return {}
    rows = ParaclinicInputField.objects.filter(group__research_id=iss.research_id).only("id", "default_value")
    return {row.pk: row.default_value or "" for row in rows}


def _docx_result_data(iss, key_attr):
    print_doctor = _profile_print_doctor(iss)
    defaults = _field_default_values(iss) if print_doctor else {}
    data = {}
    for row in get_paraclinic_result_by_iss(iss.pk):
        data[getattr(row, key_attr)] = _docx_field_value(row.field_value, row.field_type, defaults.get(row.field_id, ""), iss, print_doctor)
    return data


def _docx_doctor_context(doc, direction, iss):
    doctor = _print_doctor(iss)
    return {
        "doc_confirm": doctor.get_full_fio() if doctor else "",
        "doc_position": (doctor.get_position() or "") if doctor else "",
        "doc_speciality": (doctor.get_speciality() or "") if doctor else "",
        "stamp_doctor": stamp_doctor_value(doc, direction, doctor),
    }


def _one_line_field(title, value):
    value = " ".join(str(value or "").split())
    if not value:
        return ""
    title = (title or "").strip()
    if not title:
        return value
    if title.endswith("?") or title.endswith(":"):
        return f"{title} {value}"
    return f"{title}: {value}"


def _join_inline_fields(pairs):
    return " ".join(part for part in (_one_line_field(title, value) for title, value in pairs) if part)


def _research_summary_title(iss):
    research = iss.research if iss.research_id else None
    summary = research.summary if research and research.summary_id else None
    return summary.title if summary else ""


def _inline_group_lines(iss):
    lines = {}
    print_doctor = _profile_print_doctor(iss)
    groups = ParaclinicInputGroups.objects.filter(research_id=iss.research_id, fields_inline=True).order_by("order")
    for group in groups:
        group_title = (group.title or "").strip()
        if not group_title:
            continue
        results = ParaclinicResult.objects.filter(issledovaniye=iss, field__group=group).exclude(value="").select_related("field").order_by("field__order")
        pairs = []
        for result in results:
            field_type = result.field_type if result.field_type is not None else result.field.field_type
            value = _docx_field_value(result.value, field_type, result.field.default_value, iss, print_doctor)
            pairs.append((result.field.title, value))
        lines[group_title] = _join_inline_fields(pairs)
    return lines


def _service_zone_name(hospital):
    if not hospital:
        return ""
    return (hospital.time_zone or "").strip()


def _service_datetime_moscow(direction):
    fact_date = direction.fact_research_date
    fact_time = direction.fact_research_time
    if not fact_date or not fact_time:
        return None
    zone_name = ""
    creator = direction.doc_who_create or direction.doc
    if creator and creator.hospital_id:
        zone_name = _service_zone_name(creator.hospital)
    if not zone_name:
        zone_name = _service_zone_name(direction.hospital)
    try:
        source_timezone = pytz.timezone(zone_name or "Europe/Moscow")
    except pytz.UnknownTimeZoneError:
        source_timezone = pytz.timezone("Europe/Moscow")
    aware_dt = source_timezone.localize(datetime.datetime.combine(fact_date, fact_time))
    return aware_dt.astimezone(pytz.timezone("Europe/Moscow"))


def _read_docx_converted_pdf(temp_file_dir: str) -> bytes:
    pdf_path = f"{temp_file_dir}.pdf"
    writer = PdfWriter()
    pdf_all = BytesIO()
    writer.addpages(PdfReader(pdf_path).pages)
    writer.write(pdf_all)
    return pdf_all.getvalue()


def _setting_map_value(mapping, key):
    if not isinstance(mapping, dict) or key is None:
        return None
    for candidate in (key, str(key)):
        if candidate in mapping:
            return mapping[candidate]
    try:
        key_int = int(key)
    except (TypeError, ValueError):
        return None
    if key_int != key and key_int in mapping:
        return mapping[key_int]
    return None


def _equipment_title(direction, iss):
    from laboratory.settings import EQUIPMENT_TITLE

    override = _setting_map_value(_setting_map_value(EQUIPMENT_TITLE, iss.research_id), direction.hospital_id)
    if override is not None and str(override).strip():
        return str(override).strip()
    equipment = EquipmentReceive.objects.filter(napravleniye=direction).first()
    if equipment:
        return equipment.equipment_model.title or ""
    return ""


def form_01(direction: Napravleniya, iss: Issledovaniya, fwb, doc, leftnone, user=None, **kwargs):
    current_template_file = None
    if kwargs.get('link', False) == "hospital":
        current_template_file = iss.doc_confirmation.hospital.schema_docx.path
    if kwargs.get('link', False) == "research":
        current_template_file = iss.research.schema_pdf.path
    if kwargs.get('link', False) == "created_direction_hospital":
        current_template_file = direction.hospital.schema_docx_result_created_direction_hospital.path
    try:
        result_data = _docx_result_data(iss, "attached")
        name_pdf_file = ""
        for k, v in result_data.items():
            if "name_file" in k:
                name_pdf_file = f"{name_pdf_file}{v}"
        if name_pdf_file:
            name_pdf_file = f"{name_pdf_file}_{direction.pk}"
            name_pdf_file = name_pdf_file.replace(" ", "_")
        doc = DocxTemplate(current_template_file)
        direction = Napravleniya.objects.select_related('hospital', 'doc__hospital', 'doc_who_create__hospital').filter(pk=iss.napravleniye_id).first()
        contrast_amount = direction.contrast_amount
        dose = direction.dose
        request_code = direction.request_code
        anamnesis = direction.anamnesis
        direction_comment = direction.direction_comment
        converted_dt = _service_datetime_moscow(direction) or ""
        equipment_title = _equipment_title(direction, iss)

        individula = direction.client.get_data_individual()
        meta_info = {
            "contrast_amount": contrast_amount,
            "dose": dose,
            "request_code": request_code,
            "anamnesis": anamnesis,
            "direction_comment": direction_comment,
            "converted_dt": converted_dt,
            "equipment_title": equipment_title,
            "date_service": converted_dt.strftime('%d.%m.%Y') if converted_dt else "",
            "time_service": converted_dt.strftime('%H:%M') if converted_dt else "",
            "card_number": direction.client.number,
            "fio": individula.get('fio'),
            "sex": individula.get('sex'),
            "born": individula.get('born'),
            "protocol_number": direction.pk,
            "research": f"{iss.research.code} {_research_title_for_user(iss, user)}",
            "hosp_confirmation": iss.doc_confirmation.hospital.title if iss.doc_confirmation else "",
            "license_data": iss.doc_confirmation.hospital.license_data if iss.doc_confirmation else "",
            "direction_pk": direction.pk,
        }
        context = {**meta_info, **result_data, **_docx_doctor_context(doc, direction, iss)}
        doc.render(context)
        dir_param = SettingManager.get("dir_param", default='/tmp', default_type='s')
        today = datetime.datetime.now()
        date_now1 = datetime.datetime.strftime(today, "%y%m%d%H%M%S%f")[:-3]
        date_now_str = str(direction.client_id) + str(date_now1)
        temp_file_dir = os.path.join(dir_param, date_now_str + '_dir')
        doc.save(f"{temp_file_dir}.docx")

        os.system(f"{COMMAND_DOCX_2_PDF} {temp_file_dir}.docx")
        pdf_out = _read_docx_converted_pdf(temp_file_dir)
        pdf_out = append_paraclinic_images_to_pdf(
            pdf_out,
            iss,
            hospital_for_paraclinic_pdf_appendix(direction, iss),
        )
        os.remove(f"{temp_file_dir}.pdf")
        os.remove(f"{temp_file_dir}.docx")
        return pdf_out, name_pdf_file
    except AttributeError as e:
        Log.log(key=direction.pk, type=997, body={direction.pk: {"error": str(e), "protocolid": direction.pk, "message": "Версии библиотек не те"}})
    except Exception as e:
        Log.log(key=direction.pk, type=997, body={direction.pk: {"error": str(e), "protocolid": direction.pk}})

    return fwb


def form_02(direction: Napravleniya, iss: Issledovaniya, fwb, doc, leftnone, user=None, **kwargs):
    current_template_file = None
    if kwargs.get('link', False) == "created_direction_hospital":
        current_template_file = direction.hospital.schema_docx_result_created_direction_hospital.path
    try:
        result_data = _docx_result_data(iss, "field_title")
        result_data.update(_inline_group_lines(iss))
        name_pdf_file = ""
        for k, v in result_data.items():
            if "name_file" in k:
                name_pdf_file = f"{name_pdf_file}{v}"
        if name_pdf_file:
            name_pdf_file = f"{name_pdf_file}_{direction.pk}"
            name_pdf_file = name_pdf_file.replace(" ", "_")
        doc = DocxTemplate(current_template_file)
        direction = Napravleniya.objects.select_related('hospital', 'doc__hospital', 'doc_who_create__hospital').filter(pk=iss.napravleniye_id).first()
        contrast_amount = direction.contrast_amount
        dose = direction.dose
        anatomical_area = direction.anatomical_area
        visit_reason = direction.visit_reason
        request_code = direction.request_code
        anamnesis = direction.anamnesis
        direction_comment = direction.direction_comment
        converted_dt = _service_datetime_moscow(direction) or ""
        equipment_title = _equipment_title(direction, iss)

        individula = direction.client.get_data_individual()
        if direction.doc_who_create:
            laborant = direction.doc_who_create.get_fio()
        else:
            laborant = direction.doc.get_fio()

        result = get_paraclinic_results_by_direction(iss.napravleniye_id)
        data = {r.cda_title_field: r.value for r in result}
        reason_visit = f"{data.get('пр-Диагноз', '')} {data.get('пр-Причина', '')}"
        stage = f"{data.get('пр-Этап исследования', '')}"
        limit_visual = f"{data.get('пр-Ограничения визуализации', '')}"
        peroral_amount = f"{data.get('пр-Пероральный контраст', '')}"
        allergy = f"{data.get('пр-Аллергическая реакция', '')}"
        text_contrast = direction.type_contrast.title if direction.type_contrast else ""
        meta_info = {
            "contrast_amount": f"{text_contrast} {contrast_amount}",
            "area": anatomical_area,
            "dose": dose,
            "reason": visit_reason,
            "request_code": request_code,
            "anamnesis": anamnesis,
            "direction_comment": direction_comment,
            "converted_dt": converted_dt,
            "equipment_title": equipment_title,
            "date_service": converted_dt.strftime('%d.%m.%Y') if converted_dt else "",
            "time_service": converted_dt.strftime('%H:%M') if converted_dt else "",
            "card_number": direction.client.number,
            "fio": individula.get('fio'),
            "sex": individula.get('sex'),
            "born": individula.get('born'),
            "protocol_number": direction.pk,
            "research": f"{iss.research.code} {_research_title_for_user(iss, user)}",
            "summary": _research_summary_title(iss),
            "hosp_confirmation": iss.doc_confirmation.hospital.title if iss.doc_confirmation else "",
            "license_data": iss.doc_confirmation.hospital.license_data if iss.doc_confirmation else "",
            "direction_pk": direction.pk,
            "time_confirm": iss.time_confirmation.astimezone(pytz.timezone('Europe/Moscow')).strftime("%d.%m.%Y - %H:%M:%S") if iss.time_confirmation else "XX:XX:XX:XX:XX",
            "rt_laborant": laborant,
            "reason_visit": reason_visit,
            "limit_visual": limit_visual,
            "stage": stage,
            "peroral_amount": peroral_amount,
            "allergy": allergy,
        }
        abs_qr_code_link = direction.hospital.qr_code_link
        dicom_link = search_dicom_study(direction.pk)
        qr_code_link = None
        if dicom_link:
            dicom_link_data = dicom_link.split("=")
            dcm_tag = dicom_link_data[1]
            qr_code_link = f"{abs_qr_code_link}={dcm_tag}"

        context = {**meta_info, **result_data, **_docx_doctor_context(doc, direction, iss)}

        if qr_code_link:
            context["qr_code"] = qr_code_image(doc, qr_code_link, 40)

        doc.render(context)

        dir_param = SettingManager.get("dir_param", default='/tmp', default_type='s')
        today = datetime.datetime.now()
        date_now1 = datetime.datetime.strftime(today, "%y%m%d%H%M%S%f")[:-3]
        date_now_str = str(direction.client_id) + str(date_now1)
        temp_file_dir = os.path.join(dir_param, date_now_str + '_dir')
        doc.save(f"{temp_file_dir}.docx")

        os.system(f"{COMMAND_DOCX_2_PDF} {temp_file_dir}.docx")
        pdf_out = _read_docx_converted_pdf(temp_file_dir)
        pdf_out = append_paraclinic_images_to_pdf(
            pdf_out,
            iss,
            hospital_for_paraclinic_pdf_appendix(direction, iss),
        )
        os.remove(f"{temp_file_dir}.pdf")
        os.remove(f"{temp_file_dir}.docx")
        return pdf_out, name_pdf_file
    except AttributeError as e:
        Log.log(key=direction.pk, type=997, body={direction.pk: {"error": str(e), "protocolid": direction.pk, "message": "Версии библиотек не те"}})
    except Exception as e:
        Log.log(key=direction.pk, type=997, body={direction.pk: {"error": str(e), "protocolid": direction.pk}})

    return fwb
