import json
import os
import shlex
import uuid
from datetime import date, datetime, timedelta
from io import BytesIO
from urllib.parse import quote

from django.http import HttpResponse
from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Mm, Pt
from docxtpl import DocxTemplate, InlineImage
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from appconf.manager import SettingManager
from document_management.models import DocumentManagerLog, Documents
from document_management.print_fields import (
    curator_names_for_print,
    curator_print_key,
    doctor_short_fio,
    field_print_key,
    gost_signature_stamp_lines,
    monitoring_period_text,
    signature_stamp_lines,
)
from employees.models import EmployeePosition
from laboratory.settings import COMMAND_DOCX_2_PDF, FONTS_FOLDER
from utils.common import get_system_name
from results.schema_docx.forms100 import transform_value
from results.sql_func import get_paraclinic_result_by_iss

MENTEE_FIELD_TYPE = 46
MENTOR_FIELD_TYPE = 47
KIND_APPROVE = "approve"
KIND_SIGN = "sign"
KIND_ASSERT = "assert"
_SHEET_ROLE = {
    KIND_APPROVE: "Кто согласовал",
    KIND_SIGN: "Кто подписал",
    KIND_ASSERT: "Кто утвердил",
}
_SHEET_ROLE_ORDER = {KIND_APPROVE: 0, KIND_SIGN: 1, KIND_ASSERT: 2}

DOCX_CONTENT_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"

_MONTHS_GENITIVE = (
    "",
    "января",
    "февраля",
    "марта",
    "апреля",
    "мая",
    "июня",
    "июля",
    "августа",
    "сентября",
    "октября",
    "ноября",
    "декабря",
)


def _error(message, status=400):
    return HttpResponse(message, status=status, content_type="text/plain; charset=utf-8")


def _file_name(document, extension):
    title = ""
    if document.type_document and document.type_document.title:
        title = document.type_document.title
    safe = "".join(char if char.isalnum() or char in " _-" else "_" for char in title).strip() or "document"
    return f"{safe}-{document.pk}.{extension}"


def _file_response(payload, name, content_type, attachment):
    response = HttpResponse(payload, content_type=content_type)
    disposition = "attachment" if attachment else "inline"
    response["Content-Disposition"] = f"{disposition}; filename*=utf-8''{quote(name)}"
    return response


def _person_payload(raw):
    if not raw:
        return {}
    if isinstance(raw, dict):
        return raw
    try:
        data = json.loads(raw)
    except (TypeError, ValueError):
        return {}
    if isinstance(data, dict):
        return data
    return {}


def _person_print_values(raw):
    payload = _person_payload(raw)
    stored_fio = str(payload.get("fio") or "").strip()
    try:
        position_id = int(payload.get("id"))
    except (TypeError, ValueError):
        position_id = None
    row = None
    if position_id:
        row = EmployeePosition.objects.filter(pk=position_id).select_related("employee", "position", "department").first()
    if not row:
        return stored_fio, "", ""
    fio = EmployeePosition._employee_fio(row.employee).strip() if row.employee_id else stored_fio
    position = (row.position.name or "").strip() if row.position_id else ""
    department = (row.department.name or "").strip() if row.department_id else ""
    return fio or stored_fio, position, department


def _parse_print_date(value):
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value or "").strip()
    if not text:
        return None
    for fmt in ("%d.%m.%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(text[:10], fmt).date()
        except ValueError:
            continue
    return None


def _shift_date(value, days, months):
    months = int(months or 0)
    days = int(days or 0)
    month_index = value.month - 1 + months
    year = value.year + month_index // 12
    month = month_index % 12 + 1
    if month == 12:
        month_end = date(year + 1, 1, 1) - timedelta(days=1)
    else:
        month_end = date(year, month + 1, 1) - timedelta(days=1)
    shifted = date(year, month, min(value.day, month_end.day))
    return shifted + timedelta(days=days)


def ru_date(value, days=0, months=0):
    parsed = _parse_print_date(value)
    if not parsed:
        return ""
    try:
        shifted = _shift_date(parsed, days, months)
    except (TypeError, ValueError, OverflowError):
        return ""
    return f"«{shifted.day:02d}» {_MONTHS_GENITIVE[shifted.month]} {shifted.year}"


def _printed_field_value(field_type, value):
    if field_type in (MENTEE_FIELD_TYPE, MENTOR_FIELD_TYPE):
        fio, position, department = _person_print_values(value)
        return fio, (fio, position, department)
    if field_type in (1, 34):
        return transform_value(value, field_type) or "", None
    return value, None


def _context_for_iss(iss_pk):
    context = {}
    if not iss_pk:
        return context
    for row in get_paraclinic_result_by_iss(iss_pk):
        try:
            field_type = int(row.field_type)
        except (TypeError, ValueError):
            field_type = None
        value = row.field_value if row.field_value is not None else ""
        printed, person = _printed_field_value(field_type, value)
        text = "" if printed is None else str(printed).strip()
        name = field_print_key(getattr(row, "group_title", ""), getattr(row, "field_title", ""))
        if name:
            context[name] = text
        key = (row.attached or "").strip()
        if not key:
            continue
        if person:
            fio, position, department = person
            context[key] = fio
            context[f"{key}_fio"] = fio
            context[f"{key}_dolzhnost"] = position
            context[f"{key}_podrazdelenie"] = department
            continue
        context[key] = printed
    return context


def _document_iss(document):
    from directions.models import Issledovaniya

    if not document:
        return None
    return Issledovaniya.objects.filter(document=document).select_related("research").order_by("pk").first()


def _parent_iss(document):
    if not document or not document.parent_document_id:
        return None
    from directions.models import Issledovaniya

    return Issledovaniya.objects.filter(document_id=document.parent_document_id).select_related("research").order_by("pk").first()


def _period_monitoring(iss_pk):
    from directions.models import MonitoringResult

    if not iss_pk:
        return None
    rows = list(MonitoringResult.objects.filter(issledovaniye_id=iss_pk).select_related("hospital").order_by("pk")[:50])
    for row in rows:
        if row.hospital_id or row.period_param_year or row.period_param_quarter or row.period_param_month:
            return row
    return rows[0] if rows else None


def _hospital_title(monitoring):
    hospital = monitoring.hospital if monitoring and monitoring.hospital_id else None
    if not hospital:
        return ""
    title = (hospital.title or "").strip()
    if title:
        return title
    return (getattr(hospital, "short_title", None) or "").strip()


def _form_title(document, iss):
    if iss and iss.research_id and (iss.research.title or "").strip():
        return iss.research.title.strip()
    if document and document.type_document_id and document.type_document and (document.type_document.title or "").strip():
        return document.type_document.title.strip()
    return ""


def _approved_curator_names(iss_pk):
    from directions.models import ParaclinicResultIndicator

    if not iss_pk:
        return {}
    rows = ParaclinicResultIndicator.objects.filter(issledovaniye_id=iss_pk, approved=True).select_related("doctor_profile", "field", "field__group").order_by("pk")
    names = {}
    for row in rows:
        doctor = row.doctor_profile
        group_title = ""
        if row.field_id and row.field and row.field.group_id and row.field.group:
            group_title = row.field.group.title or ""
        key = curator_print_key(group_title)
        if not doctor or not key:
            continue
        fio = doctor_short_fio(doctor.family, doctor.name, doctor.patronymic)
        if fio:
            names[key] = fio
    return names


def _document_print_context(document, iss):
    parent_iss = _parent_iss(document)
    monitoring = _period_monitoring(iss.pk if iss else None)
    if not monitoring and parent_iss:
        monitoring = _period_monitoring(parent_iss.pk)
    parent_names = _approved_curator_names(parent_iss.pk) if parent_iss else {}
    is_journal_copy = bool(document and getattr(document, "approval_journal_copy", False))
    context = curator_names_for_print(is_journal_copy, parent_names)
    context["org"] = _hospital_title(monitoring)
    context["period"] = monitoring_period_text(monitoring)
    context["form_title"] = _form_title(document, iss)
    return context


def _format_sign_moment(value):
    if not value:
        return ""
    from django.utils import timezone

    if timezone.is_aware(value):
        value = timezone.localtime(value)
    return value.strftime("%d.%m.%Y %H:%M")


def _certificate_stamp_parts(certificate):
    if not certificate:
        return "", "", "", ""
    thumbprint = (certificate.thumbprint or "").strip()
    valid_from = certificate.valid_from.strftime("%d.%m.%Y") if certificate.valid_from else ""
    valid_to = certificate.valid_to.strftime("%d.%m.%Y") if certificate.valid_to else ""
    return (certificate.owner or "").strip(), thumbprint, valid_from, valid_to


def _person_full_name(doctor):
    if not doctor:
        return ""
    getter = getattr(doctor, "get_full_fio", None)
    if callable(getter):
        full_name = (getter() or "").strip()
        if full_name:
            return full_name
    return doctor_short_fio(getattr(doctor, "family", ""), getattr(doctor, "name", ""), getattr(doctor, "patronymic", ""))


def _stamp_lines(signed_at, certificate, doctor):
    owner, thumbprint, valid_from, valid_to = _certificate_stamp_parts(certificate)
    if not owner and doctor:
        owner = doctor_short_fio(doctor.family, doctor.name, doctor.patronymic)
    return signature_stamp_lines(owner, _format_sign_moment(signed_at), thumbprint, valid_from, valid_to)


def _gost_stamp_lines(certificate, doctor):
    owner, thumbprint, valid_from, valid_to = _certificate_stamp_parts(certificate)
    if not owner:
        owner = _person_full_name(doctor)
    return gost_signature_stamp_lines(owner, thumbprint, valid_from, valid_to)


def _append_assert_sign(sources, sign):
    if not sign:
        return
    certificate = sign.sign_certificate if sign.sign_certificate_id else None
    sources.append((KIND_ASSERT, sign.signed_at, certificate, sign.doctor))


def _signature_sources(document):
    if not document:
        return []
    from document_management.models import DocumentApprovalSign, DocumentEmployeeApprove, DocumentEmployeeSign

    sources = []
    seen_assert = set()
    if getattr(document, "approval_journal_copy", False) and document.parent_document_id:
        parent_sign = DocumentApprovalSign.objects.filter(document_id=document.parent_document_id).select_related("doctor", "sign_certificate").first()
        if parent_sign:
            seen_assert.add(parent_sign.pk)
            _append_assert_sign(sources, parent_sign)
    own_sign = DocumentApprovalSign.objects.filter(document_id=document.pk).select_related("doctor", "sign_certificate").first()
    if own_sign and own_sign.pk not in seen_assert:
        _append_assert_sign(sources, own_sign)
    approves = (
        DocumentEmployeeApprove.objects.filter(
            document_id=document.pk,
            time_approve__isnull=False,
            is_cancel=False,
            sign_certificate__isnull=False,
        )
        .select_related("employee", "sign_certificate")
        .order_by("time_approve", "pk")
    )
    for row in approves:
        sources.append((KIND_APPROVE, row.time_approve, row.sign_certificate, row.employee))
    rows = DocumentEmployeeSign.objects.filter(document_id=document.pk, signed_at__isnull=False).select_related("employee", "sign_certificate").order_by("signed_at", "pk")
    for row in rows:
        certificate = row.sign_certificate if row.sign_certificate_id else None
        sources.append((KIND_SIGN, row.signed_at, certificate, row.employee))
    return sources


def _document_stamps(document):
    stamps = []
    for _kind, signed_at, certificate, doctor in _signature_sources(document):
        lines = _stamp_lines(signed_at, certificate, doctor)
        if lines:
            stamps.append(lines)
    return stamps


def _card_fio(certificate, doctor):
    owner, _thumbprint, _valid_from, _valid_to = _certificate_stamp_parts(certificate)
    if owner:
        return owner
    return _person_full_name(doctor)


def _signature_cards(document):
    cards = []
    for index, (kind, signed_at, certificate, doctor) in enumerate(_signature_sources(document)):
        lines = _gost_stamp_lines(certificate, doctor)
        if not lines:
            continue
        cards.append(
            {
                "kind": kind,
                "order": _SHEET_ROLE_ORDER.get(kind, 9),
                "index": index,
                "role": _SHEET_ROLE.get(kind, "Кто подписал"),
                "fio": _card_fio(certificate, doctor),
                "signed_at": _format_sign_moment(signed_at),
                "lines": lines,
            }
        )
    cards.sort(key=lambda card: (card["order"], card["index"]))
    return cards


def _set_run_font(run, bold):
    run.bold = bold
    run.font.size = Pt(8)
    run.font.name = "Times New Roman"
    r_pr = run._element.get_or_add_rPr()
    r_fonts = r_pr.find(qn("w:rFonts"))
    if r_fonts is None:
        r_fonts = OxmlElement("w:rFonts")
        r_pr.append(r_fonts)
    for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        r_fonts.set(qn(attr), "Times New Roman")


def _set_cell_border(cell):
    tc_pr = cell._tc.get_or_add_tcPr()
    borders = OxmlElement("w:tcBorders")
    for edge in ("top", "left", "bottom", "right"):
        element = OxmlElement(f"w:{edge}")
        element.set(qn("w:val"), "single")
        element.set(qn("w:sz"), "8")
        element.set(qn("w:space"), "0")
        element.set(qn("w:color"), "000000")
        borders.append(element)
    tc_pr.append(borders)


def _set_table_width(table, width_mm):
    width = int(width_mm * 1440 / 25.4)
    tbl_pr = table._tbl.tblPr
    tbl_w = tbl_pr.find(qn("w:tblW"))
    if tbl_w is None:
        tbl_w = OxmlElement("w:tblW")
        tbl_pr.append(tbl_w)
    tbl_w.set(qn("w:w"), str(width))
    tbl_w.set(qn("w:type"), "dxa")
    grid = table._tbl.find(qn("w:tblGrid"))
    if grid is not None and len(grid):
        grid[0].set(qn("w:w"), str(width))


def _fill_stamp_cell(cell, lines):
    cell.text = lines[0]
    first = cell.paragraphs[0]
    first.paragraph_format.space_before = Pt(2)
    first.paragraph_format.space_after = Pt(0)
    _set_run_font(first.runs[0], True)
    for line in lines[1:]:
        paragraph = cell.add_paragraph()
        paragraph.paragraph_format.space_before = Pt(0)
        paragraph.paragraph_format.space_after = Pt(0)
        _set_run_font(paragraph.add_run(line), False)
    _set_cell_border(cell)


def _append_signature_stamps(docx_bytes, stamps):
    if not stamps:
        return docx_bytes
    document = Document(BytesIO(docx_bytes))
    document.add_paragraph()
    for lines in stamps:
        table = document.add_table(rows=1, cols=1)
        table.autofit = False
        _set_table_width(table, 95)
        cell = table.cell(0, 0)
        cell.width = Mm(95)
        _fill_stamp_cell(cell, lines)
        document.add_paragraph()
    buffer = BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def _creator_signs(document):
    from directions.models import DirectionDocument, DocumentSign

    row = DirectionDocument.for_document(document)
    if not row:
        return []
    return list(
        DocumentSign.objects.filter(
            document=row,
            sign_type=DirectionDocument.CREATOR_SIGN_TYPE,
            sign_certificate__isnull=False,
        ).select_related("sign_certificate", "executor")
    )


def _stamp_user_value(template, document):
    from results.schema_docx.forms100 import _certificate_stamp_image, get_stamp_doctor_image

    signs = _creator_signs(document)
    if signs:
        try:
            image = _certificate_stamp_image(signs)
        except Exception:
            image = None
        if image:
            width_mm = 90
            height_mm = width_mm * image.height_px / image.width_px
            return InlineImage(template, image, width=Mm(width_mm), height=Mm(height_mm))
        doctor = signs[0].executor if signs[0].executor_id else None
        return get_stamp_doctor_image(template, doctor)
    return ""


def _render_docx_bytes(document, include_stamp=True):
    iss = _document_iss(document)
    template = DocxTemplate(document.type_document.print_docx.path)
    context = _context_for_iss(iss.pk if iss else None)
    context.update(_document_print_context(document, iss))
    context["ru_date"] = ru_date
    context["stamp_user"] = _stamp_user_value(template, document) if include_stamp else ""
    template.render(context)
    buffer = BytesIO()
    template.save(buffer)
    return _append_signature_stamps(buffer.getvalue(), _document_stamps(document))


def _docx_bytes_to_pdf(docx_bytes):
    command = (COMMAND_DOCX_2_PDF or "").strip()
    if not command:
        raise RuntimeError("Не настроена конвертация docx в pdf")
    dir_param = SettingManager.get("dir_param", default="/tmp", default_type="s")
    temp_file_dir = os.path.join(dir_param, f"dou_print_{uuid.uuid4().hex}")
    docx_path = f"{temp_file_dir}.docx"
    pdf_path = f"{temp_file_dir}.pdf"
    try:
        with open(docx_path, "wb") as handle:
            handle.write(docx_bytes)
        os.system(f"{command} {shlex.quote(docx_path)}")
        if not os.path.exists(pdf_path):
            raise RuntimeError("PDF не создан")
        with open(pdf_path, "rb") as handle:
            return handle.read()
    finally:
        for path in (docx_path, pdf_path):
            if os.path.exists(path):
                os.remove(path)


def _has_print_template(document):
    return bool(document and document.type_document_id and document.type_document and document.type_document.print_docx)


def _document_title(document):
    if document and document.type_document_id and document.type_document and document.type_document.title:
        title = document.type_document.title.strip()
        if title:
            return title
    return "Документ"


def _pdf_text(value):
    return str(value or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("\n", "<br/>")


def _field_print_value(row):
    field_type = row.get_field_type()
    raw = row.value if row.value is not None else ""
    if field_type in (MENTEE_FIELD_TYPE, MENTOR_FIELD_TYPE):
        fio, position, department = _person_print_values(raw)
        return ", ".join(part for part in (fio, position, department) if part)
    if field_type in (1, 34):
        return (transform_value(raw, field_type) or "").strip()
    return str(row.string_value or "").strip()


def _default_pdf_rows(document):
    from directions.models import ParaclinicResult

    iss = _document_iss(document)
    if not iss:
        return []
    rows = []
    last_group_id = None
    queryset = ParaclinicResult.objects.filter(issledovaniye=iss).select_related("field", "field__group")
    queryset = queryset.order_by("field__group__order", "field__order", "field_id", "pk")
    for row in queryset:
        value = _field_print_value(row).replace("\r\n", "\n").replace("\r", "\n").strip()
        if not value:
            continue
        group_id = row.field.group_id if row.field_id else None
        if group_id != last_group_id:
            last_group_id = group_id
            group_title = ""
            if row.field_id and row.field.group_id and row.field.group:
                group_title = (row.field.group.title or "").strip()
            if group_title:
                rows.append(("group", group_title))
        title = ""
        if row.field_id:
            title = (row.field.get_title() or row.field.title or "").strip()
        rows.append(("field", title or "Поле", value))
    return rows


def _ensure_print_fonts():
    for name, filename in (("FreeSans", "FreeSans.ttf"), ("FreeSansBold", "FreeSansBold.ttf")):
        try:
            pdfmetrics.getFont(name)
        except KeyError:
            pdfmetrics.registerFont(TTFont(name, os.path.join(FONTS_FOLDER, filename)))


def _is_pdf_attachment(row):
    extension = (getattr(row, "extension", "") or "").lower().lstrip(".")
    original_name = getattr(row, "original_name", "") or ""
    stored_name = ""
    stored = getattr(row, "file", None)
    if stored is not None:
        stored_name = os.path.basename(getattr(stored, "name", "") or "")
    name = (original_name or stored_name).lower()
    return extension == "pdf" or name.endswith(".pdf")


def _attached_pdf_parts(document):
    iss = _document_iss(document)
    if not iss:
        return []
    from directions.models import ParaclinicResultFile

    rows = (
        ParaclinicResultFile.objects.filter(result__issledovaniye_id=iss.pk)
        .select_related("result", "result__field", "result__field__group")
        .order_by("result__field__group__order", "result__field__order", "result_id", "created_at", "pk")
    )
    parts = []
    for row in rows:
        if not _is_pdf_attachment(row):
            continue
        stored = row.file
        if not stored:
            continue
        try:
            path = stored.path
        except (ValueError, OSError):
            continue
        if not path or not os.path.exists(path):
            continue
        with open(path, "rb") as handle:
            payload = handle.read()
        if payload.startswith(b"%PDF"):
            parts.append(payload)
    return parts


def _merge_pdf_parts(parts):
    from pdfrw import PdfReader, PdfWriter

    writer = PdfWriter()
    output = BytesIO()
    for part in parts:
        writer.addpages(PdfReader(BytesIO(part)).pages)
    writer.write(output)
    return output.getvalue()


def _document_hospital_title(document):
    from hospitals.models import Hospitals

    doctor = document.who_create if document and document.who_create_id else None
    hospital = doctor.hospital if doctor and getattr(doctor, "hospital_id", None) else None
    if not hospital:
        hospital = Hospitals.get_default_hospital()
    if not hospital:
        return ""
    return (hospital.safe_full_title or "").strip()


def _sheet_document_title(document):
    topic = (document.topic_value() or "").strip() if document else ""
    if topic:
        return topic
    return _document_title(document)


def _sheet_document_number(document):
    if not document:
        return ""
    number = (document.number_registration or "").strip()
    if number:
        return number
    return str(document.pk)


def _sheet_creator_line(document):
    doctor = document.who_create if document and document.who_create_id else None
    name = _person_full_name(doctor)
    created = _format_sign_moment(document.create_at) if document else ""
    created_date = created.split(" ")[0] if created else ""
    return ", ".join(part for part in (name, created_date) if part)


def _signature_sheet_header(document):
    return [
        ("Информационная система", get_system_name()),
        ("Больница", _document_hospital_title(document)),
        ("Документ", _sheet_document_title(document)),
        ("Номер", _sheet_document_number(document)),
        ("Создатель", _sheet_creator_line(document)),
    ]


def _stamp_box(lines, width):
    body_style = ParagraphStyle("gostStampBody", fontName="FreeSans", fontSize=7, leading=9, alignment=TA_LEFT)
    text = f'<font face="FreeSansBold">{_pdf_text(lines[0])}</font>'
    if len(lines) > 1:
        text += "<br/>" + "<br/>".join(_pdf_text(line) for line in lines[1:])
    table = Table([[Paragraph(text, body_style)]], colWidths=[width])
    table.setStyle(
        TableStyle(
            [
                ("BOX", (0, 0), (-1, -1), 0.6, colors.black),
                ("LEFTPADDING", (0, 0), (-1, -1), 1.6 * mm),
                ("RIGHTPADDING", (0, 0), (-1, -1), 1.6 * mm),
                ("TOPPADDING", (0, 0), (-1, -1), 1.4 * mm),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 1.4 * mm),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    return table


def _signature_card(card, width):
    role_style = ParagraphStyle("gostRole", fontName="FreeSansBold", fontSize=9, leading=12, alignment=TA_LEFT)
    person_style = ParagraphStyle("gostPerson", fontName="FreeSans", fontSize=8, leading=11, alignment=TA_LEFT)
    rows = [
        [Paragraph(_pdf_text(card.get("role") or ""), role_style)],
        [Paragraph(_pdf_text(card.get("fio") or ""), person_style)],
        [Paragraph(_pdf_text(card.get("signed_at") or ""), person_style)],
        [_stamp_box(card.get("lines") or ["ДОКУМЕНТ ПОДПИСАН ЭЛЕКТРОННОЙ ПОДПИСЬЮ"], width)],
    ]
    table = Table(rows, colWidths=[width])
    table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 0.4 * mm),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 0.6 * mm),
                ("TOPPADDING", (0, 0), (0, 0), 0),
                ("BOTTOMPADDING", (0, -1), (-1, -1), 0),
            ]
        )
    )
    return table


def _render_signature_sheet(header_rows, cards):
    if not cards:
        return None
    _ensure_print_fonts()
    buffer = BytesIO()
    pdf = SimpleDocTemplate(buffer, pagesize=A4, leftMargin=12 * mm, rightMargin=12 * mm, topMargin=12 * mm, bottomMargin=12 * mm)
    label_style = ParagraphStyle("gostSheetLabel", fontName="FreeSans", fontSize=10, leading=13, alignment=TA_LEFT, spaceAfter=1)
    story = []
    for label, value in header_rows:
        text = f'<font face="FreeSansBold">{_pdf_text(label)}:</font> {_pdf_text(value)}'
        story.append(Paragraph(text, label_style))
    story.append(Spacer(1, 6 * mm))
    column_width = 90 * mm
    gap = 6 * mm
    blank = Paragraph("", label_style)
    for index in range(0, len(cards), 2):
        left = _signature_card(cards[index], column_width)
        right = _signature_card(cards[index + 1], column_width) if index + 1 < len(cards) else blank
        row = Table([[left, "", right]], colWidths=[column_width, gap, column_width])
        row.setStyle(
            TableStyle(
                [
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 0),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                    ("TOPPADDING", (0, 0), (-1, -1), 0),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5 * mm),
                ]
            )
        )
        story.append(row)
    pdf.build(story)
    return buffer.getvalue()


def _render_gost_stamp_page(document):
    return _render_signature_sheet(_signature_sheet_header(document), _signature_cards(document))


def _pdf_bytes_without_template(document):
    parts = _attached_pdf_parts(document)
    if not parts:
        return _render_default_pdf_bytes(document)
    stamp_page = _render_gost_stamp_page(document)
    if stamp_page:
        parts.append(stamp_page)
    return _merge_pdf_parts(parts)


def _render_default_pdf_bytes(document):
    _ensure_print_fonts()
    buffer = BytesIO()
    title = _document_title(document)
    pdf = SimpleDocTemplate(buffer, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=15 * mm, bottomMargin=15 * mm)
    title_style = ParagraphStyle("douDefaultTitle", fontName="FreeSansBold", fontSize=14, leading=18, alignment=TA_LEFT)
    group_style = ParagraphStyle("douDefaultGroup", fontName="FreeSansBold", fontSize=12, leading=15, alignment=TA_LEFT, spaceBefore=6)
    field_style = ParagraphStyle("douDefaultField", fontName="FreeSans", fontSize=10, leading=13, alignment=TA_LEFT, spaceBefore=3)
    story = [Paragraph(_pdf_text(title), title_style), Spacer(1, 4 * mm)]
    for row in _default_pdf_rows(document):
        if row[0] == "group":
            story.append(Paragraph(_pdf_text(row[1]), group_style))
            continue
        line = f'<font face="FreeSansBold">{_pdf_text(row[1])}:</font> {_pdf_text(row[2])}'
        story.append(Paragraph(line, field_style))
    stamp_style = ParagraphStyle(
        "douSignatureStamp",
        fontName="FreeSans",
        fontSize=9,
        leading=12,
        alignment=TA_LEFT,
        borderPadding=6,
        borderWidth=0.6,
        borderColor=colors.black,
        spaceBefore=10,
    )
    for lines in _document_stamps(document):
        if not lines:
            continue
        text = f'<font face="FreeSansBold">{_pdf_text(lines[0])}</font>'
        if len(lines) > 1:
            text += "<br/>" + "<br/>".join(_pdf_text(line) for line in lines[1:])
        story.append(Paragraph(text, stamp_style))
    pdf.build(story)
    return buffer.getvalue()


def render_document_print(document_id, output_format, doctor):
    try:
        pk = int(document_id)
    except (TypeError, ValueError):
        return _error("Документ не найден")
    document = Documents.objects.select_related("type_document").filter(pk=pk).first()
    if not doctor or not document or not Documents.can_see_document(document, doctor):
        return _error("Документ не найден")
    output_format = (output_format or "").lower()
    if output_format not in ("docx", "pdf"):
        return _error("Укажите формат docx или pdf")
    if output_format == "docx" and not _has_print_template(document):
        return _error("У вида нет шаблона печати")
    if output_format == "docx":
        try:
            docx_bytes = _render_docx_bytes(document)
        except Exception as exc:
            DocumentManagerLog.write(DocumentManagerLog.PRINT_ERROR, doctor, {"error": str(exc), "message": "Печать ДОУ docx"}, document_id=document.pk)
            return _error("Не удалось заполнить шаблон")
        return _file_response(docx_bytes, _file_name(document, "docx"), DOCX_CONTENT_TYPE, True)
    if _has_print_template(document):
        try:
            docx_bytes = _render_docx_bytes(document)
        except Exception as exc:
            DocumentManagerLog.write(DocumentManagerLog.PRINT_ERROR, doctor, {"error": str(exc), "message": "Печать ДОУ docx"}, document_id=document.pk)
            return _error("Не удалось заполнить шаблон")
        try:
            pdf_bytes = _docx_bytes_to_pdf(docx_bytes)
        except Exception as exc:
            DocumentManagerLog.write(DocumentManagerLog.PRINT_ERROR, doctor, {"error": str(exc), "message": "Печать ДОУ pdf"}, document_id=document.pk)
            return _error("Не удалось сделать PDF")
        from directions.models import DirectionDocument

        if not DirectionDocument.creator_signed(document):
            DirectionDocument.store_document_file(document, pdf_bytes)
        return _file_response(pdf_bytes, _file_name(document, "pdf"), "application/pdf", False)
    try:
        pdf_bytes = _pdf_bytes_without_template(document)
    except Exception as exc:
        DocumentManagerLog.write(DocumentManagerLog.PRINT_ERROR, doctor, {"error": str(exc), "message": "Печать ДОУ pdf"}, document_id=document.pk)
        return _error("Не удалось сделать PDF")
    from directions.models import DirectionDocument

    if not DirectionDocument.creator_signed(document):
        DirectionDocument.store_document_file(document, pdf_bytes)
    return _file_response(pdf_bytes, _file_name(document, "pdf"), "application/pdf", False)


def render_document_pdf_bytes(document):
    if not document:
        return None, "Документ не найден"
    if _has_print_template(document):
        try:
            docx_bytes = _render_docx_bytes(document, include_stamp=False)
        except Exception:
            return None, "Не удалось заполнить шаблон"
        try:
            return _docx_bytes_to_pdf(docx_bytes), None
        except Exception:
            return None, "Не удалось сделать PDF"
    try:
        return _pdf_bytes_without_template(document), None
    except Exception:
        return None, "Не удалось сделать PDF"
