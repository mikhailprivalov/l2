import simplejson
import simplejson as json

from django.core.cache import cache
import clients.models as Clients
import hospitals.models as Hospitals
from appconf.manager import SettingManager
from laboratory import settings
from laboratory.settings import (
    PROTOCOL_PLAIN_TEXT,
    SPLIT_PRINT_RESULT,
    HIDE_TITLE_BUTTONS_MAIN_MENU,
    USE_COMBO_ROLE,
    ALLOW_DIGITS_IN_FAMILY,
    DOCUMENT_MANAGER_FOR_ALL,
    DOCUMENT_MANAGER_VIEW_GROUP,
    DOCUMENT_REGISTRAR_VIEW_GROUP,
    HIDE_DOCUMENT_MANAGER,
)
from rmis_integration.client import get_md5
from utils.common import get_system_name


def card_bases(request):
    card_bases_vars = []
    for b in Clients.CardBase.objects.filter(hide=False).order_by("pk"):
        card_bases_vars.append(dict(title=b.title, code=b.short_title, pk=b.pk, history_number=b.history_number))
    return {"card_bases": json.dumps(card_bases_vars)}


def local_settings(request):
    return {
        "SYSTEM_AS_VI": settings.SYSTEM_AS_VI,
        "PROTOCOL_PLAIN_TEXT": PROTOCOL_PLAIN_TEXT,
        "SPLIT_PRINT_RESULT": SPLIT_PRINT_RESULT,
        "FRONTEND_HMR": settings.FRONTEND_HMR,
        "ALLOW_DIGITS_IN_FAMILY": ALLOW_DIGITS_IN_FAMILY,
    }


def menu(request):
    from laboratory import VERSION

    data = []
    if request.user.is_authenticated and request.headers.get('X-Requested-With') != 'XMLHttpRequest':
        groups = [str(x) for x in request.user.groups.all()] if hasattr(request.user, 'groups') else []

        k = f'menu:{VERSION}:{get_md5(";".join(groups))}:{SettingManager.l2_modules_md5_of_values()}:{int(bool(HIDE_DOCUMENT_MANAGER))}:employees-mgmt-dou-r-appeals-journal-xray-journal'
        data = cache.get(k)
        if not data:
            pages = [
                {"url": "/ui/menu", "title": f"Меню {get_system_name()}", "nt": False, "access": ["*"], "not_show_home": True},
                {"url": "/logout", "title": "Выход из профиля", "nt": False, "access": ["*"], "not_show_home": True, "metrics": "logout"},
                {"hr": True, "access": ["*"]},
                {
                    "url": "/ui/directions",
                    "title": "Направления и картотека",
                    "nt": False,
                    "access": ["Лечащий врач", "Врач-лаборант", "Оператор лечащего врача", "Оператор Контакт-центра", "Свидетельство о смерти-доступ"],
                },
                {
                    "url": "/ui/direction/history",
                    "title": "История направления",
                    "nt": False,
                    "access": ["Лечащий врач", "Врач-лаборант", "Оператор лечащего врача", "Лаборант", "Врач-лаборант", "Просмотр журнала", "Свидетельство о смерти-доступ"],
                },
                {"url": "/ui/directions/print", "title": "Печать направлений", "nt": False, "access": ["Лечащий врач", "Врач-лаборант", "Оператор лечащего врача"]},
                {
                    "url": "/ui/transfer-card",
                    "title": "Движение карт",
                    "nt": False,
                    "access": ["Лечащий врач", "Врач-лаборант", "Оператор лечащего врача"],
                    "module": "l2_transfer_card",
                },
                {"url": "/ui/results-by-department-or-doctor", "title": "Печать по отделению или врачу", "nt": False, "access": ["Лечащий врач", "Оператор лечащего врача"]},
                {"url": "/ui/biomaterial/get", "title": "Забор биоматериала", "nt": False, "access": ["Заборщик биоматериала"]},
                {"url": "/mainmenu/receive", "title": "Приём биоматериала", "nt": False, "access": ["Получатель биоматериала"]},
                {"url": "/ui/statistics-tickets", "title": "Статталоны", "nt": False, "access": ["Оформление статталонов", "Лечащий врач", "Оператор лечащего врача"]},
                {"url": "/ui/receive/one-by-one", "title": "Приём биоматериала по одному", "nt": False, "access": ["Получатель биоматериала"]},
                {"url": "/ui/receive/by-direction", "title": "Поступление материала", "nt": False, "access": ["Поступление материала"]},
                {"url": "/ui/receive/journal", "title": "Журнал приёма", "nt": False, "access": ["Получатель биоматериала"]},
                {"url": "/ui/laboratory/results", "title": "Лабораторные результаты", "nt": False, "access": ["Врач-лаборант", "Лаборант", "Сброс подтверждений результатов"]},
                {
                    "url": "/ui/employee-jobs",
                    "title": "Учёт косвенных услуг по лаборатории",
                    "nt": False,
                    "access": ["Врач-лаборант", "Лаборант", "Зав. лабораторией"],
                    "module": "l2_employee_job",
                },
                {
                    "url": "/ui/construct/menu",
                    "title": "Конструктор справочника",
                    "nt": False,
                    "access": [
                        "Конструктор: Лабораторные исследования",
                        "Конструктор: Параклинические (описательные) исследования",
                        "Конструктор: Консультации",
                        "Конструктор: Ёмкости для биоматериала",
                        "Конструктор: Настройка УЕТов",
                        "Конструктор: Группировка исследований по направлениям",
                        "Конструктор: Настройка скрининга",
                        "Конструктор: Настройка организации",
                        "Конструктор: ДОУ",
                    ],
                },
                {
                    "url": "/ui/statistic",
                    "title": "Статистика",
                    "nt": False,
                    "access": ["Просмотр статистики", "Врач-лаборант", 'Статистика скрининга', 'Статистика-моя нагрузка', 'Бактериологический отчёт'],
                },
                {
                    "url": "/mainmenu/results_history",
                    "title": "Поиск",
                    "nt": False,
                    "access": ["Лечащий врач", "Оператор лечащего врача", "Врач-лаборант", "Лаборант", "Врач параклиники", "Врач консультаций"],
                },
                {
                    "url": "/ui/results-report",
                    "title": "Отчёт по результатам",
                    "nt": False,
                    "access": ["Лечащий врач", "Оператор лечащего врача", "Врач-лаборант", "Лаборант", "Врач параклиники", "Врач консультаций"],
                },
                {"url": "/ui/departments", "title": "Управление подразделениями", "nt": False, "access": ["Создание и редактирование пользователей"]},
                {"url": "/ui/profiles", "title": "Профили пользователей", "nt": False, "access": ["Создание и редактирование пользователей"]},
                {"url": "/ui/construct/employees", "title": "Управление сотрудниками", "nt": False, "access": ["Управление сотрудниками"]},
                {"url": "/ui/logs", "title": "Просмотр журнала", "nt": False, "access": ["Просмотр журнала"]},
                {"url": "/admin", "title": "Администрирование L2", "nt": False, "access": []},
                {
                    "url": "/ui/direction-visit",
                    "title": "Регистрация направлений",
                    "nt": False,
                    "access": ["Посещения по направлениям", "Врач параклиники", "Врач консультаций", "Заборщик биоматериала микробиологии", "Получатель биоматериала микробиологии"],
                    "module": "paraclinic_module",
                },
                {
                    "url": "/ui/results/descriptive",
                    "title": "Ввод описательных результатов",
                    "nt": False,
                    "access": ["Врач параклиники", "Врач консультаций", "Свидетельство о смерти-доступ"],
                    "module": "paraclinic_module",
                },
                {
                    "url": "/ui/case-control",
                    "title": "Случаи обслуживания",
                    "nt": False,
                    "access": ['Врач параклиники', 'Врач консультаций'],
                    "module": "l2_case",
                },
                {"url": '/ui/stationar', "title": "Стационар", "nt": False, "access": ["Врач стационара", "Оператор стационара", "t, ad, p"], "module": "l2_hosp"},
                {
                    "url": '/ui/plan-operations',
                    "title": "План операций",
                    "nt": False,
                    "access": ["Врач стационара", "Лечащий врач", "Оператор лечащего врача", "Врач консультаций", "План операций"],
                    "module": "l2_hosp",
                },
                {
                    "url": "/ui/search",
                    "title": "Поиск описательных результатов",
                    "nt": False,
                    "access": ["Лечащий врач", "Оператор лечащего врача", "Врач консультаций", "Врач стационара"],
                },
                {
                    "url": "/ui/analyzers",
                    "title": "Управление анализаторами",
                    "nt": False,
                    "access": ["Управление анализаторами"],
                },
                {"url": "/ui/chambers", "title": "Палаты", "nt": False, "access": ["Оператор лечащего врача", "Лечащий врач"], "module": "l2_hosp"},
                {"url": "/ui/hospitalization-board", "title": "Движение пациентов", "nt": False, "access": ["Оператор лечащего врача", "Лечащий врач"], "module": "l2_hosp"},
                {"url": '/ui/list-wait', "title": "Листы ожидания", "nt": False, "access": ["Лечащий врач", "Оператор лечащего врача"], "module": "l2_list_wait"},
                {"url": '/ui/doc-call', "title": "Вызовы врача и заявки", "nt": False, "access": ["Лечащий врач", "Оператор лечащего врача", "Вызов врача"], "module": "l2_doc_call"},
                {
                    "url": '/ui/request-creation',
                    "title": "Создание и исполнение заявок",
                    "nt": False,
                    "access": ["Создание и исполнение заявок"],
                },
                {
                    "url": '/ui/requests-fill',
                    "title": "Заполнение заявок",
                    "nt": False,
                    "access": ["Заполнение заявок"],
                },
                {
                    "url": '/ui/requests-journal',
                    "title": "Журнал заявок",
                    "nt": False,
                    "access": ["Журнал заявок"],
                },
                {
                    "url": '/ui/appeals-journal',
                    "title": "Журнал обращений",
                    "nt": False,
                    "access": ["Журнал обращений"],
                },
                {
                    "url": '/ui/xray-journal',
                    "title": "Журнал рентгензаписи",
                    "nt": False,
                    "access": ["Журнал рентгензаписи"],
                },
                {
                    "url": '/ui/extra-notification',
                    "title": "Экстренные извещения",
                    "nt": False,
                    "access": ["Лечащий врач", "Оператор лечащего врача", "Вызов врача", "Заполнение экстренных извещений"],
                    "module": "l2_extra_notifications",
                },
                {
                    "url": '/ui/indicator-curator',
                    "title": "Показатели куратора",
                    "nt": False,
                    "access": ["Показатели куратора", "Лечащий врач", "Оператор лечащего врача", "Вызов врача", "Заполнение экстренных извещений"],
                    "module": "l2_indicator_curator",
                },
                {
                    "url": '/ui/indicator-approval-journal',
                    "title": "Журнал утверждения",
                    "nt": False,
                    "access": ["Журнал утверждения"],
                    "module": "l2_indicator_curator",
                },
                {"url": '/ui/plan-pharmacotherapy', "title": "Процедурный лист", "nt": False, "access": ["Лечащий врач", "Оператор лечащего врача"]},
                {"url": '/ui/monitorings/enter', "title": "Заполнение мониторингов", "nt": False, "access": ["Заполнение мониторингов"], "module": "l2_monitorings"},
                {"url": '/ui/monitorings/report', "title": "Просмотр мониторингов", "nt": False, "access": ["Просмотр мониторингов"], "module": "l2_monitorings"},
                {"url": '/ui/statistics/report', "title": "Просмотр графиков статистики", "nt": False, "access": ["Просмотр графиков статистики"], "module": "l2_statistics"},
                {
                    "url": '/ui/schedule',
                    "title": "Расписание",
                    "nt": False,
                    "access": [
                        'Лечащий врач',
                        'Оператор лечащего врача',
                        'Врач консультаций',
                        'Врач стационара',
                        'Врач параклиники',
                        'Управление расписанием',
                        'Создание и редактирование пользователей',
                    ],
                    "module": "l2_schedule",
                },
                {
                    "url": '/ui/eds',
                    "title": "Подпись документов",
                    "nt": False,
                    "access": ["Подпись документов", "Врач параклиники", "Врач консультаций", "Врач-лаборант", "ЭЦП Медицинской организации", "Свидетельство о смерти-доступ"],
                    "module": "l2_eds",
                },
                {
                    "url": '/ui/upload-directions',
                    "title": "Выгрузка",
                    "nt": False,
                    "access": ["Врач параклиники", "Врач консультаций", "Врач-лаборант"],
                },
                {
                    "url": '/ui/plan-hospitalization',
                    "title": "План госпитализации",
                    "nt": False,
                    "access": [
                        "Лечащий врач",
                        "Оператор лечащего врача",
                        "Вызов врача",
                    ],
                },
                {
                    "url": '/ui/working-time',
                    "title": "График рабочего времени",
                    "nt": False,
                    "access": [
                        "График рабочего времени",
                    ],
                },
                {
                    "url": '/ui/some-links',
                    "title": "Ccылки",
                    "nt": False,
                    "access": ["*"],
                    "module": "l2_some_links",
                },
                {
                    "url": '/ui/directories',
                    "title": "Справочники",
                    "nt": False,
                    "access": ["*"],
                    "module": "l2_dynamic_directories",
                },
                {
                    "url": '/ui/email-org',
                    "title": "Отправка результатов в организации",
                    "nt": False,
                    "access": ["Отправка результатов в организации"],
                    "module": "l2_send_orgs_email_results",
                },
                {
                    "url": '/ui/turnovers',
                    "title": "Обороты",
                    "nt": False,
                    "access": ["Обороты"],
                },
                {
                    "url": '/ui/billing',
                    "title": "Счета на оплату",
                    "nt": True,
                    "access": ["Счет: проект", "Счет: закрытие"],
                },
                {"url": "/ui/employees", "title": "Работники", "access": ["Конструктор: Настройка организации"], "module": None},
                {"url": "/ui/utils", "title": "Инструменты", "nt": False, "access": ["Инструменты"]},
                {"url": "/ui/document-manager-2", "title": "ДОУ-2", "nt": False, "access": ["*"] if DOCUMENT_MANAGER_FOR_ALL else [DOCUMENT_MANAGER_VIEW_GROUP]},
                {"url": "/ui/document-registrar", "title": "ДОУ-Р", "nt": False, "access": [DOCUMENT_REGISTRAR_VIEW_GROUP]},
                {"url": "/ui/document-history", "title": "История документов", "nt": False, "access": ["История документа"]},
                {"url": "/ui/gardening", "title": "Садоводство", "nt": False, "access": ["Бухгалтер садоводства"]},
            ]

            hp = SettingManager.get(key="home_page", default="false")
            if hp not in ['', 'false']:
                if not hp.startswith('http'):
                    hp = f"http://{hp}"
                pages.append({"url": hp, "title": "Домашняя страница", "nt": True, "access": ["*"]})

            sp = SettingManager.get("support", default="false")
            if sp not in ['', 'false']:
                if not sp.startswith('http'):
                    sp = f"http://{sp}"
                pages.append({"url": sp, "title": "Техническая поддержка", "nt": True, "access": ["*"]})

            vp = SettingManager.get("share_link", default="false")
            if vp not in ['', 'false']:
                if not vp.startswith('http'):
                    vp = f"http://{vp}"
                pages.append({"url": vp, "title": "Общие файлы", "nt": True, "access": ["*"]})

            data = make_menu(pages, groups, request.user.is_superuser, request.path)
            cache.set(k, simplejson.dumps(data), 300)
        else:
            data = simplejson.loads(data)
    return {"mainmenu": data, "version": VERSION}


def make_menu(pages, groups, superuser, current_path=None):
    menu = []
    additional_role = []
    for k, v in USE_COMBO_ROLE.items():
        if k in groups:
            additional_role.extend(USE_COMBO_ROLE.get(k))
    groups.extend(additional_role)
    groups_set = set(groups)
    hide_buttons = []

    for k, v in HIDE_TITLE_BUTTONS_MAIN_MENU.items():
        if k in groups:
            hide_buttons.extend(v)
    for page in pages:
        is_hide_button = False
        if page.get("title", "Нет такой кнопки") in hide_buttons:
            is_hide_button = True
        if (not superuser and "*" not in page["access"] and len(groups_set & set(page["access"])) == 0) or (
            page.get("module") and not SettingManager.get(page["module"], default='false', default_type='b')
        ):
            continue
        if is_hide_button and not superuser:
            continue

        page["active"] = current_path == page.get("url")
        menu.append(page)
    return menu


def profile(request):
    if not request.user.is_authenticated or not hasattr(request.user, 'doctorprofile'):
        return {}
    specialities = request.user.doctorprofile.specialities
    # return {"specialities": [x.title for x in request.user.doctorprofile.specialities.all() if not x.hide]}
    return {"specialities": [] if not specialities else [specialities.title]}


def default_org(request):
    if not request.user.is_authenticated or not hasattr(request.user, 'doctorprofile'):
        return {"default_org": Hospitals.Hospitals.get_default_hospital()}
    return {"default_org": request.user.doctorprofile.get_hospital()}
