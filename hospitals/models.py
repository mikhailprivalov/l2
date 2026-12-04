import json
import os
import uuid
from typing import Optional

from django.core.mail import EmailMessage
from django.db import models
from appconf.manager import SettingManager
from clients.models import Card
from directory.models import Researches
from hospitals.sql_func import search_hospitals
from laboratory.settings import EMAIL_HOST_USER, MEDIA_ROOT


def get_file_path_to_schemas(instance: 'Hospitals', filename):
    return os.path.join('schemas-docx', str(instance.pk), str(uuid.uuid4()), filename)


class Hospitals(models.Model):
    title = models.CharField(max_length=255, help_text="Наименование")
    short_title = models.CharField(max_length=128, blank=True, default='', help_text="Краткое наименование", db_index=True)
    code_tfoms = models.CharField(max_length=128, blank=True, default='', help_text="Код больницы", db_index=True)
    oid = models.CharField(max_length=128, blank=True, default='', help_text="Код больницы", db_index=True)
    hide = models.BooleanField(default=False, blank=True, help_text='Скрытие больницы', db_index=True)
    is_default = models.BooleanField(default=False, blank=True, help_text='Больница по умолчанию для пустых полей', db_index=True)
    strict_tube_numbers = models.BooleanField(default=False, blank=True, help_text='Требовать наличия выделенного генератора номеров ёмкостей')
    strict_data_ownership = models.BooleanField(default=True, blank=True, help_text='Доступ к данным только с явным указанием владения')
    strict_external_numbers = models.BooleanField(default=True, blank=True, help_text='Требовать наличия выделенного генератора номеров заказов')
    address = models.CharField(max_length=128, blank=True, default='', help_text="Адрес больницы")
    phones = models.CharField(max_length=128, blank=True, default='', help_text="Телефон больницы")
    ogrn = models.CharField(max_length=16, blank=True, default='', help_text="ОГРН больницы")
    inn = models.CharField(max_length=12, blank=True, default='', help_text=" ИНН больницы")
    kpp = models.CharField(max_length=9, blank=True, default='', help_text=" КПП больницы")
    www = models.CharField(max_length=128, blank=True, default='', help_text="Сайт больницы")
    rmis_org_id = models.CharField(max_length=12, blank=True, default='', help_text="ID организации в РМИС")
    email = models.CharField(max_length=128, blank=True, default='', help_text="email")
    remote_url = models.CharField(max_length=128, blank=True, default='', help_text="Адрес L2")
    remote_token = models.CharField(max_length=128, blank=True, default='', help_text="Токен L2")
    license_data = models.CharField(max_length=128, blank=True, default='', help_text="Лицензия")
    client = models.ForeignKey(Card, default=None, blank=True, null=True, db_index=True, help_text='Суррогатный пациент для мониторинга', on_delete=models.SET_NULL)
    research = models.ManyToManyField(Researches, blank=True, default=None, help_text="Обязательные мониторинги")
    current_manager = models.CharField(max_length=128, blank=True, default='', help_text="Руководитель/ИО учреждения")
    okpo = models.CharField(max_length=10, blank=True, default='', help_text="ОКПО")
    okato = models.CharField(max_length=11, blank=True, default='', help_text="ОКАТО")
    n3_id = models.CharField(max_length=40, help_text='N3_ID', blank=True, default="")
    ecp_id = models.CharField(max_length=16, default="", blank=True, verbose_name="Код для ECP")
    legal_auth_doc_id = models.CharField(max_length=9, default="", blank=True, verbose_name="Код для кто заверил")
    oktmo = models.CharField(max_length=8, default="", blank=True, verbose_name="ОКТМО")
    need_send_result = models.BooleanField(default=False, blank=True, help_text='Требуется email-отправка результатов', db_index=True)
    json_result_auto_export = models.BooleanField(default=False, blank=True, db_index=True, help_text='Автоматически формировать JSON-результат для заявок этой организации')
    is_external_performing_organization = models.BooleanField(default=False, blank=True, help_text='Внешняя исполняющая организация', db_index=True)
    not_has_price = models.BooleanField(default=False, blank=True, help_text='Без прайса - не выводить в картотеке при выборе услуг', db_index=True)
    only_services_with_hospital_synonym = models.BooleanField(
        default=False, blank=True, db_index=True, help_text='Создание заявки: только услуги действующего прайса; без синонима — полное название'
    )
    # добавить каталог для переноса заказа
    orders_pull_by_numbers = models.CharField(
        max_length=256, blank=True, default=None, null=True, help_text='URL для FTP директории получения заказов (ftp://user:password@host.example.com/path)'
    )
    orders_push_by_numbers = models.CharField(
        max_length=256, blank=True, default=None, null=True, help_text='URL для FTP директории отправки заказов (ftp://user:password@host.example.com/path)'
    )
    result_pull_by_numbers = models.CharField(
        max_length=256, blank=True, default=None, null=True, help_text='URL для FTP директории получения результатов (ftp://user:password@host.example.com/path)'
    )
    result_push_by_numbers = models.CharField(
        max_length=256, blank=True, default=None, null=True, help_text='URL для FTP директории отрпавки результатов (ftp://user:password@host.example.com/path)'
    )
    result_push_by_numbers_for_rest = models.CharField(
        max_length=256, blank=True, default=None, null=True, help_text='URL для FTP директории отрпавки результатов 2 (ftp://user:password@host.example.com/path)'
    )
    hl7_sender_application = models.CharField(max_length=55, blank=True, default=None, null=True, help_text='HL7 приложение отправитель')
    hl7_sender_org = models.CharField(max_length=55, blank=True, default=None, null=True, help_text='HL7 организация отправитель')
    hl7_receiver_appplication = models.CharField(max_length=55, blank=True, default=None, null=True, help_text='HL7 приложение получатель')
    hl7_rule_file = models.CharField(max_length=60, null=True, blank=True, default="default.json", help_text="Название ф-ла правил HL7")
    is_auto_transfer_hl7_file = models.BooleanField(default=False, blank=True, help_text='Автоматическая отправка файла в каталог', db_index=True)
    title_stamp_executor = models.CharField(max_length=255, blank=True, null=True, default=None, help_text="Ссылка на заголовок Исполнителя - клеше")
    title_stamp_customer = models.CharField(max_length=255, blank=True, null=True, default=None, help_text="Ссылка на заголовок Закачика - клеше")
    acronym_title = models.CharField(max_length=128, blank=True, default='', help_text="Акроним (Аббревиатура) наименование", db_index=True)
    send_result_after_time_min = models.PositiveSmallIntegerField(default=0, blank=True, null=True, verbose_name="Время (мин) отправки результатов")
    use_self_generate_tube = models.BooleanField(default=False, blank=True, help_text='Приоритет собственного генератора')
    use_internal_code_api_integration = models.BooleanField(default=True, blank=True, help_text='Использовать внутренний код для интеграции')
    auth_data_for_rest = models.CharField(max_length=255, blank=True, null=True, default=None, help_text="Авторизация для rest-api текстом в {} для json")
    height_stamp_jpg = models.PositiveSmallIntegerField(blank=True, null=True, default=0, help_text="Высота заголовка-логотипа 50")
    width_stamp_jpg = models.PositiveSmallIntegerField(blank=True, null=True, default=0, help_text="Ширина заголовка-логотипа 200")
    x_offset = models.SmallIntegerField(blank=True, null=True, default=0, help_text="Смещение по оси Х -10 ")
    y_offset = models.SmallIntegerField(blank=True, null=True, default=0, help_text="Смещение по оси Y 2 ")
    time_zone = models.CharField(max_length=100, blank=True, null=True, default="Asia/Irkutsk", help_text="Europe/Moscow")
    schema_docx = models.FileField(upload_to=get_file_path_to_schemas, default=None, null=True, blank=True)
    schema_docx_result_created_direction_hospital = models.FileField(upload_to=get_file_path_to_schemas, default=None, null=True, blank=True)
    append_paraclinic_file_images_to_result_pdf = models.BooleanField(
        default=False,
        blank=True,
        help_text="При печати PDF из DOCX-шаблона доклеивать JPEG/PNG из полей «Файл» протокола отдельными страницами A4 в конец PDF",
        db_index=True,
    )
    smtp_address = models.CharField(max_length=100, blank=True, null=True, default=None, help_text="SMTP=address")
    smtp_login = models.CharField(max_length=100, blank=True, null=True, default=None, help_text="SMTP_login")
    smtp_password = models.CharField(max_length=100, blank=True, null=True, default=None, help_text="SMTP_pass")
    smtp_port = models.CharField(max_length=5, blank=True, null=True, default=None, help_text="SMTP_port")
    dicom_ip_address = models.CharField(max_length=255, blank=True, null=True, default=None, help_text="ip-address dicom")
    dicom_port = models.CharField(max_length=255, blank=True, null=True, default=None, help_text="port dicom")
    dicom_auth = models.CharField(max_length=255, blank=True, null=True, default=None, help_text="auth dicom")
    remote_dicom_server = models.CharField(max_length=255, blank=True, null=True, default=None, help_text="dicom-данные одной строкой")
    web_plugin_link_study = models.CharField(max_length=255, blank=True, null=True, default=None, help_text="plugin")
    qr_code_link = models.CharField(max_length=255, blank=True, default='', help_text="Ссылка QR-кода")
    work_schedule = models.JSONField(default=dict, blank=True, help_text="Режим работы по дням недели: mon..sun, from/to")
    default_fin_source = models.ForeignKey(
        "directions.IstochnikiFinansirovaniya",
        blank=True,
        null=True,
        default=None,
        on_delete=models.SET_NULL,
        related_name="hospitals_with_default",
        verbose_name="Источник финансирования по умолчанию",
        help_text="Для создания заявки, если этот источник доступен пациенту",
    )
    request_allow_cito = models.BooleanField(default=True, blank=True, help_text="Создание заявки: показывать Cito")
    request_allow_dynamic = models.BooleanField(default=True, blank=True, help_text="Создание заявки: показывать Динамика")
    request_allow_express = models.BooleanField(default=True, blank=True, help_text="Создание заявки: показывать Экспресс")
    can_send_remd = models.BooleanField(
        default=False, blank=True, help_text='Можно ставить направления этой больницы-создателя в очередь на отправку в РЭМД'
    )
    pdf_confirm_profile = models.ForeignKey(
        "users.DoctorProfile",
        blank=True,
        null=True,
        default=None,
        on_delete=models.SET_NULL,
        related_name="hospitals_pdf_confirm",
        verbose_name="Профиль в печатной форме",
        help_text="Для направлений этой больницы-заказчика PDF печатает этого врача вместо подтвердившего. Можно указать любого врача",
    )

    @staticmethod
    def get_default_hospital() -> Optional['Hospitals']:
        hosp = Hospitals.objects.filter(hide=False, is_default=True).first()

        if not hosp:
            hosp = Hospitals.objects.filter(hide=False, code_tfoms=SettingManager.get("org_id", default='', default_type='s')).first()
            if hosp:
                hosp.is_default = True
                hosp.save()

        return hosp

    @staticmethod
    def get_hospitals_pull_results_from_external_system():
        hospitals = Hospitals.objects.filter(auth_data_for_rest__isnull=False, hide=False)
        return hospitals

    @property
    def safe_full_title(self):
        return self.title or self.short_title

    @property
    def safe_short_title(self):
        return self.short_title or self.title

    @property
    def safe_address(self):
        return self.address or SettingManager.get("org_address")

    @property
    def safe_phones(self):
        return self.phones or SettingManager.get("org_phones")

    @property
    def safe_ogrn(self):
        return self.ogrn or SettingManager.get("org_ogrn")

    @property
    def safe_inn(self):
        return self.inn or SettingManager.get("org_inn")

    @property
    def safe_www(self):
        return self.www or SettingManager.get("org_www")

    @property
    def safe_email(self):
        # если отсутствует email, то адрес сайта
        return self.email or SettingManager.get("org_www")

    def send_email_with_pdf_file(self, subject, message, file, to=None):
        email = EmailMessage(
            subject,
            message,
            from_email=f"{self.safe_short_title} <{EMAIL_HOST_USER}>",
            to=[to or self.email],
        )
        email.attach(file.name, file.read(), 'application/pdf')
        email.send()

    @staticmethod
    def hospitals_need_send_result_mail():
        return [
            {"id": i.pk, "mail": i.email, "send_after_time_min": i.send_result_after_time_min} for i in Hospitals.objects.filter(need_send_result=True, email__isnull=False).exclude(email="")
        ]

    def __str__(self):
        return f"{self.short_title} – {self.code_tfoms}"

    @staticmethod
    def search_hospital(query):
        if not query:
            return []
        hospital_query = search_hospitals(hospital_title=query)
        return [{"id": d.id, "title": d.title} for d in hospital_query]

    @staticmethod
    def get_is_external_performing_organization():
        hosp = Hospitals.objects.filter(hide=False, is_external_performing_organization=True)
        return [{"id": h.id, "label": h.title} for h in hosp]

    def get_title_stamp_executor_pdf(self):
        if self.title_stamp_executor:
            return os.path.join(MEDIA_ROOT, 'title_stamp_executor_pdf', self.title_stamp_executor)
        return None

    def get_title_stamp_customer_pdf(self):
        if self.title_stamp_customer:
            return os.path.join(MEDIA_ROOT, 'title_stamp_customer_pdf', self.title_stamp_customer)
        return None

    @staticmethod
    def get_hospitals(hospital_id: int = None):
        if hospital_id:
            hospitals = Hospitals.objects.filter(pk=hospital_id)
        else:
            hospitals = Hospitals.objects.filter(hide=False).order_by('title')
        result = [{"id": -1, "label": "Все"}, *[{"id": hospital.pk, "label": hospital.title} for hospital in hospitals]]
        return result

    class Meta:
        verbose_name = 'Больница'
        verbose_name_plural = 'Больницы'


class HospitalsGroup(models.Model):
    REQUIREMENT_MONITORING_HOSP = 'REQUIREMENT_MONITORING_HOSP'
    REGION_HOSP = 'REGION_HOSP'
    CHILD_HOSP = 'CHILD_HOSP'

    HOSPITAL_TYPES = (
        (REQUIREMENT_MONITORING_HOSP, 'Обязательные мониторинги'),
        (REGION_HOSP, 'По районам'),
        (CHILD_HOSP, 'Детские'),
    )

    title = models.CharField(max_length=255, help_text="Наименование")
    hospital = models.ManyToManyField(Hospitals, blank=True, default=None, help_text="Какие больница")
    research = models.ManyToManyField(Researches, blank=True, default=None, help_text="Обязательные мониторинги")
    type_hospital = models.CharField(default=None, blank=True, null=True, max_length=100, db_index=True, choices=HOSPITAL_TYPES, help_text="Тип группы")
    access_black_list_edit_monitoring = models.ManyToManyField(Researches, blank=True, default=None, help_text="Запрещенные мониторинги(Черный список)", related_name='ResearchesBlackList')
    access_white_list_edit_monitoring = models.ManyToManyField(Researches, blank=True, default=None, help_text="Разрешенные мониторинги(Белый список)", related_name='ResearchesWhiteList')

    def __str__(self):
        return f"{self.title}"

    class Meta:
        verbose_name = 'Группа больница'
        verbose_name_plural = 'Группы больницы'


class DisableIstochnikiFinansirovaniya(models.Model):
    hospital = models.ForeignKey(Hospitals, blank=False, null=False, help_text="Больница", on_delete=models.CASCADE)
    fin_source = models.ForeignKey("directions.IstochnikiFinansirovaniya", blank=False, null=False, help_text="Больница", on_delete=models.CASCADE)

    def __str__(self):
        return f"{self.hospital.title}-{self.fin_source}"

    class Meta:
        verbose_name = 'Запрещенные источники оплаты для Больницы'
        verbose_name_plural = 'Запрещенные источники оплаты для Больницы'


class HospitalParams(models.Model):
    hospital = models.ForeignKey(Hospitals, blank=False, null=False, help_text="Больница", on_delete=models.CASCADE)
    param_title = models.CharField(max_length=255, help_text="Наименование параметра")
    param_value = models.CharField(max_length=255, help_text="Значение параметра")

    def __str__(self):
        return f"{self.hospital.title}-{self.param_value}"

    class Meta:
        verbose_name = 'Параметр больницы произвольный'
        verbose_name_plural = 'Параметры больницы произвольные'


class TitleResearchHospital(models.Model):
    title = models.CharField(max_length=255, help_text="Синоним услуги")
    hospital = models.ManyToManyField(Hospitals, blank=True, default=None, help_text="Больница")
    research = models.ManyToManyField(Researches, blank=True, default=None, help_text="Основная услуга из справочника")

    def __str__(self):
        return f"{self.title}"

    class Meta:
        verbose_name = 'Синоним услуги для больницы'
        verbose_name_plural = 'Синонимы услуг для больниц'

    @staticmethod
    def get_titles_for_hospital(hospital_id, research_ids):
        if not hospital_id or not research_ids:
            return {}
        rows = TitleResearchHospital.objects.filter(hospital__id=hospital_id, research__id__in=research_ids).prefetch_related("research")
        research_ids_set = set(research_ids)
        result = {}
        for row in rows:
            for research in row.research.all():
                if research.id in research_ids_set:
                    result[research.id] = row.title
        return result

    @staticmethod
    def hospital_id_from_user(user):
        if user and getattr(user, "is_authenticated", False) and getattr(user, "doctorprofile", None):
            return user.doctorprofile.get_hospital_id()
        return None

    @staticmethod
    def get_display_title(hospital_id, research, fallback=None):
        if research is None:
            return fallback or ""
        if fallback is None:
            fallback = research.short_title or research.title or ""
        if not hospital_id:
            return fallback
        synonym = TitleResearchHospital.get_titles_for_hospital(hospital_id, [research.pk]).get(research.pk)
        return synonym or fallback

    @staticmethod
    def apply_to_researches_map(hospital_id, researches_map):
        if not hospital_id or not researches_map:
            return
        items = []
        for group in researches_map.values():
            items.extend(group)
        research_ids = []
        for item in items:
            if item.get("auto_deselect"):
                continue
            pk = item.get("pk")
            try:
                research_ids.append(int(pk))
            except (TypeError, ValueError):
                continue
        synonyms = TitleResearchHospital.get_titles_for_hospital(hospital_id, research_ids)
        if not synonyms:
            return
        for item in items:
            if item.get("auto_deselect"):
                continue
            try:
                pk = int(item.get("pk"))
            except (TypeError, ValueError):
                continue
            synonym = synonyms.get(pk)
            if synonym:
                item["hospitalTitle"] = synonym

    @staticmethod
    def priced_services_cache_key(hospital_id, doctor_id=None):
        from django.core.cache import cache

        from laboratory.settings import RESEARCHES_CACHE_PER_USER

        version = cache.get(f"hospital_priced_services_ver:{hospital_id}") or 0
        user_part = f":{int(doctor_id)}" if RESEARCHES_CACHE_PER_USER and doctor_id else ""
        return f"hospital_priced_services:{hospital_id}:{version}{user_part}"

    @staticmethod
    def invalidate_priced_services_cache(hospital_id):
        from django.core.cache import cache

        if not hospital_id:
            return
        ver_key = f"hospital_priced_services_ver:{hospital_id}"
        if cache.add(ver_key, 1, 60 * 60 * 24 * 30):
            return
        try:
            cache.incr(ver_key)
        except ValueError:
            cache.set(ver_key, 1, 60 * 60 * 24 * 30)

    @staticmethod
    def priced_synonyms_for_hospital(hospital_id, doctor_id=None):
        from django.core.cache import cache
        from django.utils import timezone

        from contracts.models import PriceCoast

        if not hospital_id:
            return {}
        key = TitleResearchHospital.priced_services_cache_key(hospital_id, doctor_id)
        cached = cache.get(key)
        if isinstance(cached, str):
            loaded = json.loads(cached)
            return {int(pk): (title or "") for pk, title in loaded.items()}
        today = timezone.localdate()
        research_ids = (
            PriceCoast.objects.filter(
                price_name__hospital_id=hospital_id,
                price_name__subcontract=True,
                price_name__external_performer=False,
                price_name__doctor__isnull=True,
                price_name__active_status=True,
                price_name__date_start__lte=today,
                price_name__date_end__gte=today,
            )
            .values_list("research_id", flat=True)
            .distinct()
        )
        result = {int(research_id): "" for research_id in research_ids if research_id}
        if result:
            rows = TitleResearchHospital.objects.filter(hospital__id=hospital_id, research__id__in=result.keys()).exclude(title="").values_list("research__id", "title")
            for research_id, title in rows:
                title = (title or "").strip()
                if research_id and title and int(research_id) in result:
                    result[int(research_id)] = title
        cache.set(key, json.dumps({str(pk): title for pk, title in result.items()}), 3600)
        return result

    @staticmethod
    def apply_priced_synonyms(researches_map, synonyms):
        if not researches_map:
            return
        allowed = {int(pk) for pk in (synonyms or {})}
        for key, group in list(researches_map.items()):
            kept = []
            for item in group or []:
                if item.get("auto_deselect"):
                    continue
                try:
                    pk = int(item.get("pk"))
                except (TypeError, ValueError):
                    continue
                if pk not in allowed:
                    continue
                title = str((synonyms or {}).get(pk) or "").strip()
                if not title:
                    title = str(item.get("full_title") or item.get("title") or "").strip()
                if not title:
                    continue
                item["hospitalTitle"] = title
                kept.append(item)
            researches_map[key] = kept

    @staticmethod
    def _link_pair(hospital, research, title):
        existing = TitleResearchHospital.objects.filter(hospital=hospital, research=research, title=title).first()
        if existing:
            return existing
        obj = TitleResearchHospital.objects.create(title=title)
        obj.hospital.add(hospital)
        obj.research.add(research)
        return obj

    @staticmethod
    def _detach_pair(obj, hospital, research):
        other_hospitals = list(obj.hospital.exclude(pk=hospital.pk))
        other_researches = list(obj.research.exclude(pk=research.pk))
        old_title = obj.title
        if not other_hospitals and not other_researches:
            obj.delete()
            return
        if other_hospitals and not other_researches:
            obj.hospital.remove(hospital)
            return
        if not other_hospitals and other_researches:
            obj.research.remove(research)
            return
        if len(other_hospitals) <= len(other_researches):
            obj.hospital.remove(hospital)
            for other_research in other_researches:
                TitleResearchHospital._link_pair(hospital, other_research, old_title)
        else:
            obj.research.remove(research)
            for other_hospital in other_hospitals:
                TitleResearchHospital._link_pair(other_hospital, research, old_title)

    @staticmethod
    def set_title_for_research(hospital, research, title):
        if not hospital or not research:
            return
        synonym = str(title or "").strip()
        if synonym == "None":
            synonym = ""
        rows = list(TitleResearchHospital.objects.filter(hospital=hospital, research=research).distinct())
        kept = None
        changed = False
        for obj in rows:
            if synonym and (obj.title or "").strip() == synonym and kept is None:
                kept = obj
                continue
            TitleResearchHospital._detach_pair(obj, hospital, research)
            changed = True
        if synonym and kept is None:
            TitleResearchHospital._link_pair(hospital, research, synonym)
            changed = True
        if changed:
            TitleResearchHospital.invalidate_priced_services_cache(hospital.pk)
