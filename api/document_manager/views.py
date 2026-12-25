import os

import simplejson as json
from django.contrib.auth.decorators import login_required
from django.http import FileResponse, HttpResponse, JsonResponse

from directory.models import Researches
from document_management.models import (  # noqa: I001
    list_record_favorites,
    toggle_record_favorite,
    toggle_case_favorite,
    toggle_favorite_case,
    UserMyCase,
    AddresseeGroup,
    DocumentFieldGroups,
    DocumentRecent,
    DocumentResolution,
    DocumentReview,
    DocumentPickerFavorite,
    DocumentCase,
    DocumentBlock,
    DocumentEmployeeApprove,
    DocumentEmployeeSign,
    DocumentManagerLog,
    Documents,
    DocumentJournal,
    DocumentNumberGenerator,
    GroupDocuments,
    PlaceSection,
    DouTest,
    DouTestAttempt,
    DouIndicator,
    Plans,
    DocumentPlanPeople,
    ControlPlan,
    TypeCases,
    TypeDocuments,
    TypeSection,
)
from laboratory.decorators import group_required
from utils.response import status_response


def _request_data(request):
    if not request.body:
        return {}
    return json.loads(request.body)


def _audit(request, action, body=None, document_id=None, case_id=None, block_id=None, object_key=""):
    DocumentManagerLog.write(
        action,
        getattr(request.user, "doctorprofile", None),
        body,
        document_id=document_id,
        case_id=case_id,
        block_id=block_id,
        object_key=object_key,
    )


def _load_save_request(request):
    content_type = (request.content_type or "").lower()
    if content_type.startswith("multipart/form-data"):
        form_raw = request.POST.get("form")
        if form_raw is None:
            form_file = request.FILES.get("form")
            if form_file is not None:
                form_raw = form_file.read().decode("utf-8")
        if not form_raw:
            form_raw = "{}"
        files = {key: value for key, value in request.FILES.items() if key != "form"}
        return json.loads(form_raw), files
    if not request.body:
        return {}, {}
    return json.loads(request.body), {}


def _save_from_request(request, with_confirm=None):
    rb, request_files = _load_save_request(request)
    request_data = rb.get("data") or {}
    confirm = rb.get("with_confirm", False) if with_confirm is None else with_confirm
    return Documents.save_paraclinic_result(
        request_data.get("pk"),
        request_data.get("research"),
        confirm,
        rb.get("visibility_state") or {},
        request.user.doctorprofile,
        request_files,
        rb.get("caseTopic"),
        confirm_duplicate=bool(rb.get("confirmDuplicate")),
    )


@login_required
@group_required("Конструктор: ДОУ", "ДОУ: просмотр документов")
def groups_list(request):
    return JsonResponse({"result": GroupDocuments.get_list()})


@login_required
@group_required("Конструктор: ДОУ")
def groups_update(request):
    data = _request_data(request)
    result = GroupDocuments.save_group(data.get("id", -1), data.get("title", ""))
    if result.get("ok"):
        _audit(request, DocumentManagerLog.GROUP, {"id": result.get("id"), "title": result.get("title")}, object_key=result.get("id"))
        return status_response(True, data=result)
    return status_response(False, result.get("message"))


@login_required
@group_required("Конструктор: ДОУ", "ДОУ: просмотр документов")
def types_list(request):
    data = _request_data(request)
    available_only = bool(data.get("availableOnly"))
    doctor = getattr(request.user, "doctorprofile", None) if available_only else None
    return JsonResponse({"result": TypeDocuments.get_list(data.get("groupId"), doctor, available_only)})


@login_required
@group_required("Конструктор: ДОУ")
def types_update(request):
    data = _request_data(request)
    result = TypeDocuments.save_type(
        data.get("id", -1),
        data.get("title", ""),
        data.get("groupId"),
        data.get("code", ""),
        data.get("layoutTemplateId"),
        data.get("layoutTemplateIds"),
        data.get("creatorIds"),
        data.get("placeSectionId"),
        data.get("journalId"),
        data.get("monitoringId"),
        data.get("testId"),
        data.get("isPlan"),
        data.get("isTestDefaulta"),
        data.get("approveLabel"),
        data.get("showApprove", True),
        data.get("showSign", True),
        data.get("approveEcp", False),
        data.get("creatorEcp", False),
    )
    if result.get("ok"):
        _audit(request, DocumentManagerLog.TYPE, {"id": result.get("id"), "title": result.get("title")}, object_key=result.get("id"))
        return status_response(True, data=result)
    return status_response(False, result.get("message"))


@login_required
@group_required("Конструктор: ДОУ")
def monitorings_list(request):
    rows = [{"id": row.pk, "label": row.title} for row in Researches.objects.filter(is_monitoring=True, hide=False).order_by("title", "pk")]
    return JsonResponse({"rows": rows})


@login_required
@group_required("Конструктор: ДОУ")
def types_print_template(request):
    type_id = request.POST.get("id")
    uploaded = request.FILES.get("file")
    obj = TypeDocuments.objects.filter(pk=type_id).first()
    if not obj:
        return status_response(False, "Вид документа не найден")
    if not uploaded:
        return status_response(False, "Файл не выбран")
    result = obj.save_print_docx(uploaded)
    if result.get("ok"):
        _audit(request, DocumentManagerLog.PRINT_TEMPLATE, {"id": obj.pk, "fileName": result.get("fileName")}, object_key=obj.pk)
        return status_response(True, data=result)
    return status_response(False, result.get("message"))


@login_required
@group_required("Конструктор: ДОУ")
def types_print_template_delete(request):
    data = _request_data(request)
    obj = TypeDocuments.objects.filter(pk=data.get("id")).first()
    if not obj:
        return status_response(False, "Вид документа не найден")
    result = obj.clear_print_docx()
    _audit(request, DocumentManagerLog.PRINT_TEMPLATE, {"id": obj.pk, "fileName": ""}, object_key=obj.pk)
    return status_response(True, data=result)


@login_required
@group_required("Конструктор: ДОУ")
def types_print_template_file(request):
    obj = TypeDocuments.objects.filter(pk=request.GET.get("id")).first()
    if not obj or not obj.print_docx:
        return HttpResponse("Шаблон не найден", status=404, content_type="text/plain; charset=utf-8")
    try:
        handle = obj.print_docx.open("rb")
    except OSError:
        return HttpResponse("Шаблон не найден", status=404, content_type="text/plain; charset=utf-8")
    name = os.path.basename(obj.print_docx.name)
    return FileResponse(
        handle,
        as_attachment=True,
        filename=name,
        content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )


@login_required
@group_required("ДОУ: просмотр документов")
def documents_print(request):
    from document_management.print_docx import render_document_print

    doctor = getattr(request.user, "doctorprofile", None)
    return render_document_print(request.GET.get("id"), request.GET.get("format"), doctor)


@login_required
@group_required("Конструктор: ДОУ", "ДОУ: просмотр документов")
def cases_list(request):
    return JsonResponse({"result": TypeCases.get_list()})


@login_required
@group_required("ДОУ: просмотр документов")
def cases_details(request):
    data = _request_data(request)
    try:
        pk = int(data.get("id"))
    except (TypeError, ValueError):
        pk = 0
    case = DocumentCase.objects.filter(pk=pk).first() if pk > 0 else None
    doctor = getattr(request.user, "doctorprofile", None)
    if not case or not case.can_access(doctor):
        return status_response(False, "Дело не найдено")
    payload = case.as_json(doctor)
    payload["ok"] = True
    return JsonResponse(payload)


@login_required
@group_required("ДОУ: просмотр документов")
def record_favorites_list(request):
    data = _request_data(request)
    doctor = getattr(request.user, "doctorprofile", None)
    cases = bool(data.get("cases"))
    return JsonResponse({"result": list_record_favorites(doctor, cases=cases)})


@login_required
@group_required("ДОУ: просмотр документов")
def record_favorites_toggle(request):
    data = _request_data(request)
    doctor = getattr(request.user, "doctorprofile", None)
    if data.get("caseId"):
        result = toggle_favorite_case(doctor, data.get("caseId"))
        if result.get("ok"):
            _audit(request, DocumentManagerLog.CASE_FAVORITE, {"favorite": result.get("favorite")}, case_id=data.get("caseId"))
    elif data.get("case"):
        result = toggle_case_favorite(doctor, data.get("id"))
        if result.get("ok"):
            _audit(
                request,
                DocumentManagerLog.CASE_FAVORITE,
                {"favorite": result.get("favorite")},
                document_id=data.get("id"),
            )
    else:
        result = toggle_record_favorite(doctor, data.get("id"))
        if result.get("ok"):
            _audit(request, DocumentManagerLog.FAVORITE, {"favorite": result.get("favorite")}, document_id=data.get("id"))
    if result.get("ok"):
        return status_response(True, data=result)
    return status_response(False, result.get("message"))


@login_required
def favorites_list(request):
    doctor = getattr(request.user, "doctorprofile", None)
    return JsonResponse({"result": DocumentPickerFavorite.picker_pks(doctor)})


@login_required
def favorites_toggle(request):
    data = _request_data(request)
    doctor = getattr(request.user, "doctorprofile", None)
    result = DocumentPickerFavorite.toggle(doctor, data.get("pk"))
    if result.get("ok"):
        _audit(request, DocumentManagerLog.PICKER_FAVORITE, {"id": data.get("pk"), "favorite": result.get("favorite")}, object_key=data.get("pk"))
        return status_response(True, data=result)
    return status_response(False, result.get("message"))


@login_required
def section_types_list(request):
    data = _request_data(request)
    if data.get("forPicker"):
        doctor = getattr(request.user, "doctorprofile", None)
        return JsonResponse({"result": TypeSection.get_visible_list(doctor)})
    return JsonResponse({"result": TypeSection.get_list()})


@login_required
@group_required("Конструктор: ДОУ")
def section_types_update(request):
    data = _request_data(request)
    result = TypeSection.save_section(
        data.get("id", -1),
        data.get("title", ""),
        data.get("columnsCount"),
        data.get("accessMode"),
        data.get("accessMemberIds"),
    )
    if result.get("ok"):
        _audit(request, DocumentManagerLog.SECTION_TYPE, {"id": result.get("id"), "title": result.get("title")}, object_key=result.get("id"))
        return status_response(True, data=result)
    return status_response(False, result.get("message"))


@login_required
@group_required("Конструктор: ДОУ", "ДОУ: просмотр документов")
def places_list(request):
    return JsonResponse({"result": PlaceSection.get_list()})


@login_required
@group_required("Конструктор: ДОУ")
def places_update(request):
    data = _request_data(request)
    result = PlaceSection.save_place(
        data.get("id", -1),
        data.get("title", ""),
        data.get("columnsCount"),
        data.get("typeSectionId"),
        data.get("accessMode"),
        data.get("accessMemberIds"),
    )
    if result.get("ok"):
        _audit(request, DocumentManagerLog.PLACE, {"id": result.get("id"), "title": result.get("title")}, object_key=result.get("id"))
        return status_response(True, data=result)
    return status_response(False, result.get("message"))


@login_required
@group_required("Конструктор: ДОУ")
def cases_update(request):
    data = _request_data(request)
    result = TypeCases.save_case(
        data.get("id", -1),
        data.get("title", ""),
        data.get("code", ""),
        data.get("defaultTypeDocumentId"),
        data.get("placeSectionId"),
    )
    if result.get("ok"):
        _audit(request, DocumentManagerLog.CASE_TYPE, {"id": result.get("id"), "title": result.get("title")}, object_key=result.get("id"))
        return status_response(True, data=result)
    return status_response(False, result.get("message"))


def _case_from_request(data, doctor):
    case_id = data.get("caseId")
    if case_id not in (None, ""):
        try:
            pk = int(case_id)
        except (TypeError, ValueError):
            return None
        case = DocumentCase.objects.filter(pk=pk).first()
        if not case or not case.can_access(doctor):
            return None
        return case
    document = Documents.objects.select_related("document_case").filter(pk=data.get("id")).first()
    if not document or not document.document_case_id or not Documents.can_see_document(document, doctor):
        return None
    return document.document_case


@login_required
@group_required("ДОУ: просмотр документов")
def cases_my(request):
    data = _request_data(request)
    doctor = getattr(request.user, "doctorprofile", None)
    result = UserMyCase.toggle(who=doctor, case_id=data.get("id"))
    if result.get("ok"):
        _audit(request, DocumentManagerLog.MY_CASE, {"inMyCases": result.get("inMyCases")}, case_id=data.get("id"))
        return status_response(True, data=result)
    return status_response(False, result.get("message"))


@login_required
@group_required("ДОУ: просмотр документов")
def cases_access(request):
    data = _request_data(request)
    doctor = request.user.doctorprofile
    case = _case_from_request(data, doctor)
    if not case:
        return status_response(False, "Дело не найдено")
    result = case.set_access(doctor, data.get("members"))
    if result.get("ok"):
        _audit(request, DocumentManagerLog.CASE_ACCESS, {"caseId": case.pk}, case_id=case.pk)
        return status_response(True, data=result)
    return status_response(False, result.get("message"))


@login_required
@group_required("ДОУ: просмотр документов")
def cases_comment(request):
    data = _request_data(request)
    doctor = request.user.doctorprofile
    case = _case_from_request(data, doctor)
    if not case:
        return status_response(False, "Дело не найдено")
    result = case.set_comment(doctor, data.get("comment"))
    if result.get("ok"):
        _audit(request, DocumentManagerLog.CASE_COMMENT, {"comment": result.get("comment")}, case_id=case.pk)
        return status_response(True, data=result)
    return status_response(False, result.get("message"))


@login_required
@group_required("ДОУ: просмотр документов")
def cases_topic(request):
    data = _request_data(request)
    doctor = request.user.doctorprofile
    case = _case_from_request(data, doctor)
    if not case:
        return status_response(False, "Дело не найдено")
    result = case.set_topic(doctor, data.get("topic"))
    if result.get("ok"):
        _audit(request, DocumentManagerLog.CASE_TOPIC, {"topic": result.get("topic")}, case_id=case.pk)
        return status_response(True, data=result)
    return status_response(False, result.get("message"))


@login_required
@group_required("ДОУ: просмотр документов")
def cases_close(request):
    data = _request_data(request)
    doctor = request.user.doctorprofile
    case = _case_from_request(data, doctor)
    if not case:
        return status_response(False, "Дело не найдено")
    result = case.close_case(doctor)
    if result.get("ok"):
        _audit(request, DocumentManagerLog.CASE_CLOSE, {"closedAt": result.get("closedAt")}, case_id=case.pk)
        return status_response(True, data=result)
    return status_response(False, result.get("message"))


def _block_for(data, doctor):
    block = DocumentBlock.objects.select_related("who_create").filter(pk=data.get("id")).first()
    if not block or not block.can_read(doctor):
        return None
    return block


@login_required
@group_required("ДОУ: просмотр документов")
def blocks_list(request):
    doctor = getattr(request.user, "doctorprofile", None)
    return JsonResponse({"result": DocumentBlock.list_for(doctor)})


@login_required
@group_required("ДОУ: просмотр документов")
def blocks_create(request):
    data = _request_data(request)
    doctor = getattr(request.user, "doctorprofile", None)
    result = DocumentBlock.create_block(doctor, data.get("title"))
    if result.get("ok"):
        _audit(request, DocumentManagerLog.BLOCK_CREATE, {"id": result.get("id"), "title": data.get("title")}, block_id=result.get("id"))
        return status_response(True, data=result)
    return status_response(False, result.get("message"))


@login_required
@group_required("ДОУ: просмотр документов")
def blocks_details(request):
    data = _request_data(request)
    doctor = getattr(request.user, "doctorprofile", None)
    block = _block_for(data, doctor)
    if not block:
        return status_response(False, "Блок не найден")
    return JsonResponse(block.as_json(doctor))


@login_required
@group_required("ДОУ: просмотр документов")
def blocks_update(request):
    data = _request_data(request)
    doctor = getattr(request.user, "doctorprofile", None)
    block = _block_for(data, doctor)
    if not block:
        return status_response(False, "Блок не найден")
    result = block.save_settings(doctor, data.get("title"), data.get("isPublished"))
    if result.get("ok"):
        _audit(request, DocumentManagerLog.BLOCK_UPDATE, {"title": result.get("title"), "isPublished": result.get("isPublished")}, block_id=block.pk)
        return status_response(True, data=result)
    return status_response(False, result.get("message"))


@login_required
@group_required("ДОУ: просмотр документов")
def blocks_read_access(request):
    data = _request_data(request)
    doctor = getattr(request.user, "doctorprofile", None)
    block = _block_for(data, doctor)
    if not block:
        return status_response(False, "Блок не найден")
    result = block.set_read_access(doctor, data.get("members"))
    if result.get("ok"):
        _audit(request, DocumentManagerLog.BLOCK_READ, {"blockId": block.pk}, block_id=block.pk)
        return status_response(True, data=result)
    return status_response(False, result.get("message"))


@login_required
@group_required("ДОУ: просмотр документов")
def blocks_write_access(request):
    data = _request_data(request)
    doctor = getattr(request.user, "doctorprofile", None)
    block = _block_for(data, doctor)
    if not block:
        return status_response(False, "Блок не найден")
    result = block.set_write_access(doctor, data.get("members"))
    if result.get("ok"):
        _audit(request, DocumentManagerLog.BLOCK_WRITE, {"blockId": block.pk}, block_id=block.pk)
        return status_response(True, data=result)
    return status_response(False, result.get("message"))


@login_required
@group_required("ДОУ: просмотр документов")
def documents_block(request):
    data = _request_data(request)
    doctor = request.user.doctorprofile
    document = Documents.objects.select_related("block").filter(pk=data.get("id")).first()
    if not document or not Documents.can_see_document(document, doctor):
        return status_response(False, "Документ не найден")
    result = DocumentBlock.assign_document(document, doctor, data.get("blockIds", data.get("blockId")))
    if result.get("ok"):
        _audit(request, DocumentManagerLog.BLOCK_ASSIGN, {"blockIds": result.get("blockIds")}, document_id=document.pk, block_id=result.get("blockId"))
        return status_response(True, data=result)
    return status_response(False, result.get("message"))


@login_required
@group_required("ДОУ: просмотр документов")
def documents_approvers(request):
    data = _request_data(request)
    doctor = request.user.doctorprofile
    document = Documents.objects.filter(pk=data.get("id")).first()
    if not document or not Documents.can_see_document(document, doctor):
        return status_response(False, "Документ не найден")
    result = DocumentEmployeeApprove.set_approvers(
        document,
        doctor,
        data.get("members"),
        data.get("approvalOrder"),
        data.get("parallelMembers"),
    )
    if result.get("ok"):
        return status_response(True, data=result)
    return status_response(False, result.get("message"))


@login_required
@group_required("ДОУ: просмотр документов")
def documents_approve(request):
    data = _request_data(request)
    doctor = request.user.doctorprofile
    document = Documents.objects.filter(pk=data.get("id")).first()
    if not document or not Documents.can_see_document(document, doctor):
        return status_response(False, "Документ не найден")
    from directions.models import SignatureCertificateDetails

    certificate = None
    if data.get("sign"):
        certificate = SignatureCertificateDetails.get_or_update(str(data.get("certThumbprint") or ""), data.get("certDetails"))
    result = DocumentEmployeeApprove.approve(document, doctor, data.get("comment"), data.get("sign"), certificate)
    if result.get("ok"):
        return status_response(True, data=result)
    return status_response(False, result.get("message"))


@login_required
@group_required("ДОУ: просмотр документов")
def documents_approve_file(request):
    data = _request_data(request)
    doctor = request.user.doctorprofile
    document = Documents.objects.filter(pk=data.get("id")).first()
    if not document or not Documents.can_see_document(document, doctor):
        return status_response(False, "Документ не найден")
    result = DocumentEmployeeApprove.sign_file(document, doctor)
    if result.get("ok"):
        return JsonResponse(result)
    return status_response(False, result.get("message"))


@login_required
@group_required("ДОУ: просмотр документов")
def documents_approve_cancel(request):
    data = _request_data(request)
    doctor = request.user.doctorprofile
    document = Documents.objects.filter(pk=data.get("id")).first()
    if not document or not Documents.can_see_document(document, doctor):
        return status_response(False, "Документ не найден")
    result = DocumentEmployeeApprove.cancel(document, doctor, data.get("employeeId"))
    if result.get("ok"):
        return status_response(True, data=result)
    return status_response(False, result.get("message"))


@login_required
@group_required("ДОУ: просмотр документов")
def documents_signers(request):
    data = _request_data(request)
    doctor = request.user.doctorprofile
    document = Documents.objects.filter(pk=data.get("id")).first()
    if not document or not Documents.can_see_document(document, doctor):
        return status_response(False, "Документ не найден")
    result = DocumentEmployeeSign.set_signers(document, doctor, data.get("members"))
    if result.get("ok"):
        return status_response(True, data=result)
    return status_response(False, result.get("message"))


@login_required
@group_required("ДОУ: просмотр документов")
def documents_sign_file(request):
    data = _request_data(request)
    doctor = request.user.doctorprofile
    document = Documents.objects.filter(pk=data.get("id")).first()
    if not document or not Documents.can_see_document(document, doctor):
        return status_response(False, "Документ не найден")
    result = DocumentEmployeeSign.sign_file(document, doctor)
    if result.get("ok"):
        return JsonResponse(result)
    return status_response(False, result.get("message"))


@login_required
@group_required("ДОУ: просмотр документов")
def documents_sign(request):
    from directions.models import SignatureCertificateDetails

    data = _request_data(request)
    doctor = request.user.doctorprofile
    document = Documents.objects.filter(pk=data.get("id")).first()
    if not document or not Documents.can_see_document(document, doctor):
        return status_response(False, "Документ не найден")
    certificate = SignatureCertificateDetails.get_or_update(str(data.get("certThumbprint") or ""), data.get("certDetails"))
    result = DocumentEmployeeSign.sign(document, doctor, data.get("sign"), certificate)
    if result.get("ok"):
        return status_response(True, data=result)
    return status_response(False, result.get("message"))


@login_required
@group_required("ДОУ: просмотр документов")
def documents_creator_sign_file(request):
    data = _request_data(request)
    doctor = request.user.doctorprofile
    document = Documents.objects.filter(pk=data.get("id")).first()
    if not document or not Documents.can_see_document(document, doctor):
        return status_response(False, "Документ не найден")
    result = Documents.creator_sign_file(document, doctor)
    if result.get("ok"):
        return JsonResponse(result)
    return status_response(False, result.get("message"))


@login_required
@group_required("ДОУ: просмотр документов")
def documents_creator_sign(request):
    from directions.models import SignatureCertificateDetails

    data = _request_data(request)
    doctor = request.user.doctorprofile
    document = Documents.objects.filter(pk=data.get("id")).first()
    if not document or not Documents.can_see_document(document, doctor):
        return status_response(False, "Документ не найден")
    certificate = SignatureCertificateDetails.get_or_update(str(data.get("certThumbprint") or ""), data.get("certDetails"))
    result = Documents.creator_sign(document, doctor, data.get("sign"), certificate)
    if result.get("ok"):
        return status_response(True, data=result)
    return status_response(False, result.get("message"))


@login_required
@group_required("ДОУ: просмотр документов")
def documents_case(request):
    data = _request_data(request)
    doctor = request.user.doctorprofile
    document = Documents.objects.select_related("document_case").filter(pk=data.get("id")).first()
    if not document or not Documents.can_see_document(document, doctor):
        return status_response(False, "Документ не найден")
    result = DocumentCase.assign_document(document, doctor, data.get("caseIds", data.get("caseId")))
    if result.get("ok"):
        _audit(request, DocumentManagerLog.CASE_ASSIGN, {"caseIds": result.get("caseIds")}, document_id=document.pk, case_id=result.get("caseId"))
        return status_response(True, data=result)
    return status_response(False, result.get("message"))


@login_required
@group_required("Конструктор: ДОУ")
def plans_list(request):
    return JsonResponse({"result": Plans.get_list()})


@login_required
@group_required("Конструктор: ДОУ", "ДОУ: просмотр документов")
def plans_choices(request):
    doctor = getattr(request.user, "doctorprofile", None)
    return JsonResponse({"ok": True, **Plans.choice_lists(doctor)})


@login_required
@group_required("Конструктор: ДОУ", "ДОУ: просмотр документов")
def plans_preview(request):
    data = _request_data(request)
    doctor = getattr(request.user, "doctorprofile", None)
    ids = Plans.parse_ids(data.get("ids"))
    if ids is None:
        return status_response(False, "Некорректный список планов")
    document = None
    document_id = data.get("documentId")
    if document_id not in (None, "", -1, "-1"):
        document = Documents.objects.select_related("who_create", "who_create__podrazdeleniye").filter(pk=document_id).first()
        if document and not Documents.can_see_document(document, doctor):
            document = None
    addressees = data.get("addressees") if "addressees" in data else None
    return JsonResponse({"ok": True, "result": Plans.preview_for(ids, doctor, document, addressees=addressees)})


@login_required
@group_required("Конструктор: ДОУ", "ДОУ: просмотр документов")
def plans_people(request):
    data = _request_data(request)
    doctor = getattr(request.user, "doctorprofile", None)
    result = DocumentPlanPeople.save_for(data, doctor)
    if result.get("ok"):
        return JsonResponse(result)
    return status_response(False, result.get("message"))


@login_required
@group_required("Конструктор: ДОУ")
def plans_details(request):
    data = _request_data(request)
    result = Plans.get_details(data.get("id"))
    if result.get("userCreated"):
        return status_response(False, "План не найден")
    if result.get("ok"):
        return JsonResponse(result)
    return status_response(False, result.get("message"))


@login_required
@group_required("Конструктор: ДОУ")
def plans_update(request):
    data = _request_data(request)
    result = Plans.save_plan(
        data.get("id", -1),
        data.get("title", ""),
        data.get("groups"),
        data.get("indicators"),
        data.get("tests"),
        short_title=data.get("shortTitle", ""),
    )
    if result.get("ok"):
        _audit(request, DocumentManagerLog.PLAN, {"id": result.get("id"), "title": result.get("title")}, object_key=result.get("id"))
        return status_response(True, data=result)
    return status_response(False, result.get("message"))


@login_required
@group_required("Конструктор: ДОУ", "ДОУ: просмотр документов")
def tests_list(request):
    return JsonResponse({"result": DouTest.get_list()})


@login_required
@group_required("Конструктор: ДОУ", "ДОУ: просмотр документов")
def tests_details(request):
    data = _request_data(request)
    result = DouTest.get_details(data.get("id"))
    if result.get("ok"):
        return JsonResponse(result)
    return status_response(False, result.get("message"))


@login_required
@group_required("Конструктор: ДОУ", "ДОУ: просмотр документов")
def tests_attempt(request):
    data = _request_data(request)
    doctor = getattr(request.user, "doctorprofile", None)
    if data.get("documentId") not in (None, "", -1, "-1"):
        result = DouTestAttempt.get_for_document(data.get("documentId"), doctor)
    else:
        result = DouTestAttempt.get_for(data.get("id"), doctor)
    if result.get("ok"):
        return JsonResponse(result)
    return status_response(False, result.get("message"))


@login_required
@group_required("Конструктор: ДОУ", "ДОУ: просмотр документов")
def tests_attempt_save(request):
    data = _request_data(request)
    doctor = getattr(request.user, "doctorprofile", None)
    result = DouTestAttempt.save_for(data.get("id"), doctor, data.get("answerIds"), bool(data.get("confirm")), data.get("documentId"))
    if result.get("ok"):
        return JsonResponse(result)
    return status_response(False, result.get("message"))


@login_required
@group_required("Конструктор: ДОУ", "ДОУ: просмотр документов")
def tests_attempt_reset(request):
    data = _request_data(request)
    doctor = getattr(request.user, "doctorprofile", None)
    result = DouTestAttempt.reset_for(data.get("id"), doctor)
    if result.get("ok"):
        return JsonResponse(result)
    return status_response(False, result.get("message"))


@login_required
@group_required("Конструктор: ДОУ")
def tests_update(request):
    data = _request_data(request)
    result = DouTest.save_test(
        data.get("id", -1),
        data.get("title", ""),
        data.get("questions"),
        data.get("orderMode"),
        data.get("questionLimit"),
        data.get("questionPick"),
        data.get("professionalDirections", ""),
        data.get("competencies", ""),
        data.get("passPercent"),
        data.get("attemptLimit"),
        data.get("shortTitle", ""),
    )
    if result.get("ok"):
        _audit(request, DocumentManagerLog.TEST, {"id": result.get("id"), "title": result.get("title")}, object_key=result.get("id"))
        return status_response(True, data=result)
    return status_response(False, result.get("message"))


@login_required
@group_required("Конструктор: ДОУ")
def tests_import(request):
    uploaded = request.FILES.get("file")
    if not uploaded:
        return status_response(False, "Файл не выбран")
    name = (uploaded.name or "").lower()
    if not name.endswith(".xlsx"):
        return status_response(False, "Нужен файл .xlsx")
    result = DouTest.parse_xlsx(uploaded)
    if result.get("ok"):
        return JsonResponse(result)
    return status_response(False, result.get("message"))


@login_required
@group_required("Конструктор: ДОУ")
def structure_details(request):
    data = _request_data(request)
    result = DocumentFieldGroups.get_structure(data.get("id"))
    if result.get("ok"):
        return JsonResponse(result)
    return status_response(False, result.get("message"))


@login_required
@group_required("Конструктор: ДОУ")
def structure_update(request):
    data = _request_data(request)
    result = DocumentFieldGroups.save_structure(data.get("id"), data.get("groups"))
    if result.get("ok"):
        _audit(request, DocumentManagerLog.STRUCTURE, {"id": result.get("id")}, object_key=result.get("id"))
        return status_response(True, data=result)
    return status_response(False, result.get("message"))


@login_required
@group_required("Конструктор: ДОУ", "ДОУ: просмотр документов")
def journals_list(request):
    return JsonResponse({"result": DocumentJournal.list_json()})


@login_required
@group_required("Конструктор: ДОУ")
def journals_update(request):
    data = _request_data(request)
    result = DocumentJournal.save_journal(data.get("id", -1), data.get("title", ""))
    if result.get("ok"):
        _audit(request, DocumentManagerLog.JOURNAL, {"id": result.get("id"), "title": result.get("title")}, object_key=result.get("id"))
        return status_response(True, data=result)
    return status_response(False, result.get("message"))


@login_required
@group_required("Конструктор: ДОУ")
def number_generators_list(request):
    return JsonResponse({"result": DocumentNumberGenerator.list_json()})


@login_required
@group_required("Конструктор: ДОУ")
def number_generators_details(request):
    data = _request_data(request)
    result = DocumentNumberGenerator.get_details(data.get("id"))
    if result.get("ok"):
        return JsonResponse(result)
    return status_response(False, result.get("message"))


@login_required
@group_required("Конструктор: ДОУ")
def number_generators_update(request):
    data = _request_data(request)
    result = DocumentNumberGenerator.save_generator(data.get("id", -1), data.get("title", ""), data.get("mask", ""), data.get("journalId"), data.get("resetEachYear"))
    if result.get("ok"):
        _audit(request, DocumentManagerLog.NUMBER_GENERATOR, {"id": result.get("id")}, object_key=result.get("id"))
        return status_response(True, data=result)
    return status_response(False, result.get("message"))


def _registrar_filters(doctor, data):
    registrar = bool(data.get("registrar"))
    signed_only = registrar and Documents.registrar_mode(doctor) == "signed"
    confirmed_only = (not signed_only) and (registrar or bool(data.get("confirmedOnly")))
    return registrar, signed_only, confirmed_only


def _document_list_counts(doctor, confirmed_only=False, signed_only=False, registrar=False):
    counts = {
        "pendingReviewCount": DocumentReview.pending_count(doctor, confirmed_only, signed_only),
        "pendingApprovalCount": DocumentEmployeeApprove.pending_count(doctor),
        "pendingSignatureCount": DocumentEmployeeSign.pending_count(doctor, confirmed_only or registrar),
        "internalIncomingCount": Documents.chief_signed_count(),
    }
    if registrar:
        counts["journalBadges"] = Documents.registrar_journal_badges(doctor)
    return counts


@login_required
@group_required("ДОУ: просмотр документов")
def documents_list(request):
    data = _request_data(request)
    doctor = request.user.doctorprofile
    registrar, signed_only, confirmed_only = _registrar_filters(doctor, data)
    counts = _document_list_counts(doctor, confirmed_only, signed_only, registrar)
    if data.get("countOnly"):
        return JsonResponse(counts)
    if data.get("filter") == "internalIncoming":
        return JsonResponse({"result": Documents.chief_signed_rows(), **counts})
    if data.get("filter") == "onControl":
        return JsonResponse({"result": Documents.control_plan_rows(doctor), **counts})
    if data.get("participant"):
        rows = []
        message = None
        if data.get("plans"):
            found = Documents.participant_plans(doctor, data.get("dateFrom"), data.get("dateTo"))
            if found.get("ok"):
                rows.extend(found.get("result") or [])
            elif not message:
                message = found.get("message")
        if data.get("cases"):
            found = Documents.participant_cases(doctor, data.get("dateFrom"), data.get("dateTo"))
            if found.get("ok"):
                rows.extend(found.get("result") or [])
            elif not message:
                message = found.get("message")
        payload = {"result": rows, **counts}
        if message:
            payload["message"] = message
        return JsonResponse(payload)
    return JsonResponse(
        {
            "result": Documents.get_list(
                data.get("typeId"),
                data.get("groupId"),
                data.get("filter"),
                doctor,
                data.get("hidden"),
                data.get("myCases"),
                data.get("journalId"),
                confirmed_only,
                signed_only,
                registrar,
            ),
            **counts,
        }
    )


@login_required
@group_required("ДОУ: просмотр документов")
def documents_control_done(request):
    data = _request_data(request)
    result = ControlPlan.set_completion(data.get("id"), request.user.doctorprofile, data.get("done"), data.get("doneDate"))
    if result.get("ok"):
        return JsonResponse(result)
    return status_response(False, result.get("message"))


@login_required
@group_required("ДОУ: просмотр документов")
def documents_find(request):
    data = _request_data(request)
    result = Documents.find_by_id(data.get("id"), request.user.doctorprofile)
    if result.get("ok"):
        return JsonResponse(result)
    return status_response(False, result.get("message"))


@login_required
@group_required("ДОУ: просмотр документов")
def documents_search(request):
    data = _request_data(request)
    doctor = request.user.doctorprofile
    _registrar, signed_only, confirmed_only = _registrar_filters(doctor, data)
    result = Documents.search(
        data.get("query"),
        by_number=bool(data.get("byNumber")),
        by_text=bool(data.get("byText")),
        by_case=bool(data.get("byCase")),
        who=doctor,
        date_from=data.get("dateFrom"),
        date_to=data.get("dateTo"),
        journal_id=data.get("journalId"),
        confirmed_only=confirmed_only,
        signed_only=signed_only,
        table=_registrar,
    )
    if result.get("ok"):
        return JsonResponse(result)
    return status_response(False, result.get("message"))


@login_required
@group_required("ДОУ: просмотр документов")
def documents_recent(request):
    data = _request_data(request)
    doctor = request.user.doctorprofile
    _registrar, signed_only, _confirmed = _registrar_filters(doctor, data)
    return JsonResponse(DocumentRecent.get_page(doctor, data.get("page", 1), data.get("pageSize"), data.get("journalId"), signed_only, _registrar))


@login_required
@group_required("ДОУ: просмотр документов")
def documents_create(request):
    data = _request_data(request)
    result = Documents.create_document(
        data.get("typeId"),
        request.user.doctorprofile,
        data.get("caseId"),
        data.get("topic"),
        data.get("periodParams"),
        data.get("parentDocumentId"),
    )
    if result.get("ok"):
        return status_response(True, data=result)
    return status_response(False, result.get("message"))


@login_required
@group_required("ДОУ: просмотр документов")
def documents_open_test(request):
    data = _request_data(request)
    result = Documents.open_for_test(
        data.get("testId"),
        request.user.doctorprofile,
        data.get("planDocumentId"),
        data.get("planTestId"),
    )
    if result.get("ok"):
        return status_response(True, data=result)
    return status_response(False, result.get("message"))


@login_required
@group_required("ДОУ: просмотр документов")
def documents_details(request):
    data = _request_data(request)
    result = Documents.get_details(data.get("id"), request.user.doctorprofile)
    if result.get("ok"):
        return JsonResponse(result)
    return status_response(False, result.get("message"))


@login_required
@group_required("ДОУ: просмотр документов")
def documents_links(request):
    data = _request_data(request)
    result = Documents.link_tree(data.get("id"), request.user.doctorprofile)
    if result.get("ok"):
        return JsonResponse(result)
    return status_response(False, result.get("message"))


def _document_save_response(result):
    if result.get("ok"):
        return status_response(True, data=result)
    extra = {"duplicatePlan": True} if result.get("duplicatePlan") else None
    return status_response(False, result.get("message"), extra)


@login_required
@group_required("ДОУ: просмотр документов")
def documents_save(request):
    return _document_save_response(_save_from_request(request))


@login_required
@group_required("ДОУ: просмотр документов")
def documents_confirm(request):
    return _document_save_response(_save_from_request(request, with_confirm=True))


@login_required
@group_required("ДОУ: просмотр документов")
def documents_register(request):
    data = _request_data(request)
    doctor = request.user.doctorprofile
    result = Documents.register(data.get("id"), doctor)
    if result.get("ok"):
        _audit(request, DocumentManagerLog.REGISTER, {"id": result.get("id"), "number": result.get("number")}, document_id=result.get("id"))
        return status_response(True, data=result)
    return status_response(False, result.get("message"))


@login_required
@group_required("ДОУ: просмотр документов")
def documents_resolutions(request):
    data = _request_data(request)
    result = DocumentResolution.list_for(data.get("id"), request.user.doctorprofile)
    if result.get("ok"):
        return JsonResponse(result)
    return status_response(False, result.get("message"))


@login_required
@group_required("ДОУ: просмотр документов")
def documents_resolutions_save(request):
    data = _request_data(request)
    result = DocumentResolution.save_for(data.get("id"), data.get("rows"), request.user.doctorprofile)
    if result.get("ok"):
        _audit(request, DocumentManagerLog.RESOLUTION, {"id": result.get("id")}, document_id=result.get("id"))
        return status_response(True, data=result)
    return status_response(False, result.get("message"))


@login_required
@group_required("Конструктор: ДОУ")
def indicators_list(request):
    return JsonResponse({"result": DouIndicator.get_list()})


@login_required
@group_required("Конструктор: ДОУ")
def indicators_details(request):
    data = _request_data(request)
    result = DouIndicator.get_details(data.get("id"))
    if result.get("ok"):
        return JsonResponse(result)
    return status_response(False, result.get("message"))


@login_required
@group_required("Конструктор: ДОУ")
def indicators_update(request):
    data = _request_data(request)
    result = DouIndicator.save_catalog(data.get("id", -1), data.get("title", ""), data.get("indicators"))
    if result.get("ok"):
        return status_response(True, data=result)
    return status_response(False, result.get("message"))


@login_required
@group_required("Конструктор: ДОУ")
def indicators_delete(request):
    data = _request_data(request)
    result = DouIndicator.delete_group(data.get("id"))
    if result.get("ok"):
        return status_response(True, data=result)
    return status_response(False, result.get("message"))


@login_required
@group_required("ДОУ: просмотр документов")
def indicators_create(request):
    data = _request_data(request)
    result = Plans.create_user_indicator(request.user.doctorprofile, data.get("title", ""))
    if result.get("ok"):
        return status_response(True, data=result)
    return status_response(False, result.get("message"))


@login_required
@group_required("ДОУ: просмотр документов")
def documents_plan(request):
    data = _request_data(request)
    document = Documents.objects.select_related("plan", "type_document").filter(pk=data.get("id")).first()
    if not document:
        return status_response(False, "Документ не найден")
    result = document.save_user_plan(
        request.user.doctorprofile,
        data.get("title", ""),
        data.get("groups"),
        data.get("indicators"),
        data.get("tests"),
        with_confirm=bool(data.get("withConfirm")),
        short_title=data.get("shortTitle", ""),
        confirm_duplicate=bool(data.get("confirmDuplicate")),
    )
    return _document_save_response(result)


@login_required
@group_required("ДОУ: просмотр документов")
def documents_confirm_reset(request):
    data = _request_data(request)
    result = Documents.confirm_reset(data.get("id"), request.user.doctorprofile)
    if result.get("ok"):
        return status_response(True, data=result)
    return status_response(False, result.get("message"))


@login_required
@group_required("ДОУ: просмотр документов")
def documents_hide(request):
    data = _request_data(request)
    result = Documents.set_hidden(data.get("id"), data.get("hidden"), request.user.doctorprofile)
    if result.get("ok"):
        return status_response(True, data=result)
    return status_response(False, result.get("message"))


@login_required
@group_required("История документа")
def documents_history(request):
    data = _request_data(request)
    return JsonResponse(Documents.get_history_for_document(data.get("q")), safe=False)


@login_required
@group_required("Конструктор: ДОУ", "ДОУ: просмотр документов")
def addressees_groups_list(request):
    data = _request_data(request)
    include_all = data.get("includeAll", True) and AddresseeGroup.can_see_all(request.user)
    include_hidden = data.get("includeHidden", False)
    global_only = data.get("globalOnly", False)
    doctor = getattr(request.user, "doctorprofile", None)
    doctor_id = None if global_only else (doctor.pk if doctor else None)
    return JsonResponse(
        {
            "result": AddresseeGroup.get_list(
                include_all=include_all,
                include_hidden=include_hidden,
                doctor_id=doctor_id,
                global_only=global_only,
            )
        }
    )


@login_required
@group_required("Конструктор: ДОУ")
def addressees_groups_details(request):
    data = _request_data(request)
    result = AddresseeGroup.get_details(data.get("id"))
    if result.get("ok"):
        return JsonResponse(result)
    return status_response(False, result.get("message"))


@login_required
@group_required("Конструктор: ДОУ")
def addressees_groups_update(request):
    data = _request_data(request)
    result = AddresseeGroup.save_group(data.get("id", -1), data.get("title", ""), data.get("hide", False), data.get("memberIds"))
    if result.get("ok"):
        _audit(request, DocumentManagerLog.ADDRESSEE_GROUP, {"id": result.get("id"), "title": result.get("title")}, object_key=result.get("id"))
        return status_response(True, data=result)
    return status_response(False, result.get("message"))


@login_required
@group_required("Конструктор: ДОУ", "ДОУ: просмотр документов")
def addressees_groups_save_personal(request):
    data = _request_data(request)
    doctor = getattr(request.user, "doctorprofile", None)
    result = AddresseeGroup.save_personal(doctor, data.get("title", ""), data.get("memberIds"))
    if result.get("ok"):
        _audit(request, DocumentManagerLog.ADDRESSEE_GROUP, {"id": result.get("id"), "title": result.get("title")}, object_key=result.get("id"))
        return status_response(True, data=result)
    return status_response(False, result.get("message"))


@login_required
@group_required("Конструктор: ДОУ", "ДОУ: просмотр документов")
def addressees_groups_add_member(request):
    data = _request_data(request)
    doctor = getattr(request.user, "doctorprofile", None)
    result = AddresseeGroup.add_personal_member(data.get("id"), doctor, data.get("memberId"))
    if result.get("ok"):
        _audit(request, DocumentManagerLog.ADDRESSEE_MEMBER, {"id": result.get("id"), "memberId": data.get("memberId")}, object_key=result.get("id"))
        return status_response(True, data=result)
    return status_response(False, result.get("message"))


@login_required
@group_required("Конструктор: ДОУ", "ДОУ: просмотр документов")
def addressees_groups_delete(request):
    data = _request_data(request)
    doctor = getattr(request.user, "doctorprofile", None)
    result = AddresseeGroup.delete_personal(data.get("id"), doctor)
    if result.get("ok"):
        _audit(request, DocumentManagerLog.ADDRESSEE_GROUP, {"id": data.get("id"), "deleted": True}, object_key=data.get("id"))
        return status_response(True)
    return status_response(False, result.get("message"))


@login_required
@group_required("Конструктор: ДОУ", "ДОУ: просмотр документов")
def addressees_hospitals(request):
    return JsonResponse({"result": AddresseeGroup.get_hospitals()})


@login_required
@group_required("Конструктор: ДОУ", "ДОУ: просмотр документов")
def addressees_employees(request):
    data = _request_data(request)
    page_size = None if data.get("all") else data.get("pageSize", 100)
    allow_all = AddresseeGroup.can_list_all_employees(request.user, request.user.doctorprofile) or bool(data.get("hospitalScope"))
    return JsonResponse(
        AddresseeGroup.get_employees(
            data.get("groupId", AddresseeGroup.ALL_ID),
            data.get("hospitalId"),
            data.get("query", ""),
            data.get("page", 1),
            page_size,
            allow_all,
            bool(data.get("signersOnly")),
        )
    )
