from openpyxl.styles import Border, Side, Alignment, Font, NamedStyle
from openpyxl.utils import get_column_letter


def registry_price_parts(row):
    return {
        "coast": getattr(row, "coast", None),
        "coast_cito": getattr(row, "coast_cito", None),
        "coast_express": getattr(row, "coast_express", None),
        "coast_dynamics": getattr(row, "coast_dynamics", None),
        "coast_night": getattr(row, "coast_night", None),
    }


def _clock_minutes(value):
    pieces = str(value or "").strip().split(":")
    if len(pieces) < 2:
        return None
    try:
        return int(pieces[0]) * 60 + int(pieces[1])
    except ValueError:
        return None


def registry_hospital_clock(created_at, hospital_zone, fallback_zone=None):
    if created_at is None:
        return None
    import pytz
    from django.utils import timezone
    from laboratory.settings import TIME_ZONE

    if fallback_zone is None:
        fallback_zone = TIME_ZONE
    zone_name = (hospital_zone or "").strip() or fallback_zone
    try:
        zone = pytz.timezone(zone_name)
    except pytz.UnknownTimeZoneError:
        zone = pytz.timezone(fallback_zone)
    if timezone.is_naive(created_at):
        created_at = timezone.make_aware(created_at, pytz.timezone(fallback_zone))
    return created_at.astimezone(zone).strftime("%H:%M")


def registry_is_night(time_value, intervals=None):
    if intervals is None:
        from laboratory.settings import PRICE_NIGHT_HOURS

        intervals = PRICE_NIGHT_HOURS
    current = _clock_minutes(time_value)
    if current is None or not intervals:
        return False
    for start, end in intervals:
        start_minutes = _clock_minutes(start)
        end_minutes = _clock_minutes(end)
        if start_minutes is None or end_minutes is None:
            continue
        if start_minutes <= current <= end_minutes:
            return True
    return False


def _money(value):
    if value is None or value == "":
        return 0
    return float(value)


def registry_mode_amounts(parts, is_cito, is_express, is_dynamic, created_time):
    parts = parts or {}
    base = _money(parts.get("coast"))
    cito = _money(parts.get("coast_cito")) if is_cito else 0
    express = _money(parts.get("coast_express")) if is_express else 0
    dynamic = _money(parts.get("coast_dynamics")) if is_dynamic else 0
    night = _money(parts.get("coast_night")) if registry_is_night(created_time) else 0
    return {
        "tarif_coast": base,
        "tarif_contrast": 0,
        "tarif_cito": cito,
        "tarif_express": express,
        "tarif_dynamic": dynamic,
        "tarif_night": night,
        "total": base + cito + express + dynamic + night,
    }


def add_summary_total(bucket, title, total):
    title = title or ""
    row = bucket.get(title)
    if row is None:
        bucket[title] = {"count": 1, "coast": total}
    else:
        row["count"] += 1
        row["coast"] += total


# Порядок колонок отчёта: Цито, Экспресс, Динамика, Ночные.
REGISTRY_MODE_SUMMARY = (
    ("Цито", "tarif_cito"),
    ("Экспресс", "tarif_express"),
    ("Динамика", "tarif_dynamic"),
    ("Ночные", "tarif_night"),
)


def empty_mode_totals():
    return {title: {"count": 0, "coast": 0} for title, _amount_key in REGISTRY_MODE_SUMMARY}


def add_mode_totals(bucket, amounts, is_cito, is_express, is_dynamic, is_night):
    flags = {
        "Цито": bool(is_cito),
        "Экспресс": bool(is_express),
        "Динамика": bool(is_dynamic),
        "Ночные": bool(is_night),
    }
    for title, amount_key in REGISTRY_MODE_SUMMARY:
        if not flags[title]:
            continue
        row = bucket[title]
        row["count"] += 1
        row["coast"] += _money((amounts or {}).get(amount_key))


def registry_egisz_status(patient_snils, has_cda, doctor_signed, mo_signed):
    if not str(patient_snils or "").strip():
        return "нет снилс у пациента"
    if mo_signed:
        return "отправлено"
    if doctor_signed:
        return "не подписано от МО"
    if has_cda:
        return "Не подписано Врачом"
    return ""


def reestr_hospital_base(ws1, d1, d2, title, with_fin_source=False, with_summary=False, with_mode_prices=False, with_comment=False, with_egisz=False):
    style_border = NamedStyle(name="style_border_ca5")
    bd = Side(style='thin', color="000000")
    style_border.border = Border(left=bd, top=bd, right=bd, bottom=bd)
    style_border.font = Font(bold=True, size=11)
    style_border.alignment = Alignment(wrap_text=True, horizontal='center', vertical='center')

    ws1.cell(row=1, column=1).value = title
    ws1.cell(row=2, column=1).value = 'Период:'
    ws1.cell(row=3, column=1).value = f'c {d1} по {d2}'

    columns = [
        ('Клиника', 25),
        ('ID заявки/номер заявки', 10),
        ('Дата создания (МСК)', 15),
        ('Время создания (МСК)', 15),
        ('Дата подтверждения (МСК)', 15),
        ('Время подтверждения (МСК)', 15),
        ('№ карты', 15),
        ('ФИО пациента', 30),
        ('Код ОКМУ', 20),
        ('Область исследования/ Услуга', 25),
        ('Второе название', 25),
        ('Модальность', 10),
        ('Обобщение', 25),
        ('ФИО Врача', 30),
        ('Источник финансирования', 25),
        ('Тариф услуги', 8),
        ('Тариф контраста', 8),
        ('Цито', 8),
        ('Экспресс', 8),
        ('Динамика', 8),
        ('Ночные', 8),
        ('Итого сумма', 16),
    ]
    if not with_mode_prices:
        columns = [column for column in columns if column[0] not in ('Цито', 'Экспресс', 'Динамика', 'Ночные')]
        total_index = next(index for index, column in enumerate(columns) if column[0] == 'Итого сумма')
        columns[total_index:total_index] = [
            ('Тариф Срочные', 8),
            ('Тариф Динамика', 8),
            ('Тариф Расширенные', 8),
        ]
    if not with_summary:
        columns = [column for column in columns if column[0] != 'Обобщение']
    if not with_fin_source:
        columns = [column for column in columns if column[0] != 'Источник финансирования']
    if with_comment:
        columns.append(('Комментарий', 40))
    if with_egisz:
        columns.append(('СНИЛС', 18))
        columns.append(('статус ЕГИСЗ', 24))

    row = 5
    for idx, column in enumerate(columns, 1):
        ws1.cell(row=row, column=idx).value = column[0]
        ws1.column_dimensions[get_column_letter(idx)].width = column[1]
        ws1.cell(row=row, column=idx).style = style_border

    return ws1


def reestr_hospital_fill_data(ws1, result_query, by_department_title_sum, with_fin_source=False, with_summary=False, with_mode_prices=False, with_comment=False, mode_totals=None,
                              with_egisz=False):
    style_border1 = NamedStyle(name="style_border1")
    bd = Side(style='thin', color="000000")
    style_border1.border = Border(left=bd, top=bd, right=bd, bottom=bd)
    style_border1.font = Font(bold=False, size=11)
    style_border1.alignment = Alignment(wrap_text=True, horizontal='center', vertical='center')

    style_border2 = NamedStyle(name="style_border1")
    style_border2.font = Font(bold=True, size=11)
    style_border2.alignment = Alignment(wrap_text=True, horizontal='right', vertical='center')

    summary_shift = 1 if with_summary else 0
    tariff_col = (15 if with_fin_source else 14) + summary_shift
    doctor_col = 13 + summary_shift
    price_span = 6 if with_mode_prices else 5
    total_col = tariff_col + price_span
    r = 5
    for v in result_query:
        r += 1
        ws1.cell(row=r, column=1).value = v.get("hospital", "-")
        ws1.cell(row=r, column=2).value = v.get("direction_number", "-")
        ws1.cell(row=r, column=3).value = v.get("date_create", "-")
        ws1.cell(row=r, column=4).value = v.get("time_create", "-")
        ws1.cell(row=r, column=5).value = v.get("date_confirm", "-")
        ws1.cell(row=r, column=6).value = v.get("time_confirm", "-")
        ws1.cell(row=r, column=7).value = v.get("card_number", "-")
        ws1.cell(row=r, column=8).value = f'{v.get("patient_family", "-")} {v.get("patient_name", "-")} {v.get("patient_patronymic", "-")}'
        ws1.cell(row=r, column=9).value = v.get("service_code", "-")
        ws1.cell(row=r, column=10).value = v.get("service", "-")
        ws1.cell(row=r, column=11).value = v.get("service_synonym") or ""
        ws1.cell(row=r, column=12).value = v.get("department", "-")
        if with_summary:
            ws1.cell(row=r, column=13).value = v.get("summary") or ""
        ws1.cell(row=r, column=doctor_col).value = f'{v.get("doctor_family", "-")} {v.get("doctor_name", "-")} {v.get("doctor_patronymic", "-")}'
        if with_fin_source:
            ws1.cell(row=r, column=doctor_col + 1).value = v.get("fin_source") or ""
        if with_mode_prices:
            price_values = [
                v.get("tarif_coast") or 0,
                v.get("tarif_contrast") or 0,
                v.get("tarif_cito") or 0,
                v.get("tarif_express") or 0,
                v.get("tarif_dynamic") or 0,
                v.get("tarif_night") or 0,
            ]
        else:
            price_values = [
                v.get("tarif_coast", "-"),
                v.get("tarif_contrast", "-"),
                v.get("tarif_dynamic", "-"),
                v.get("tarif_extension", "-"),
                v.get("tarif_night", "-"),
            ]
        for offset, price_value in enumerate(price_values):
            ws1.cell(row=r, column=tariff_col + offset).value = price_value
        ws1.cell(row=r, column=total_col).value = f'=SUM({get_column_letter(tariff_col)}{r}:{get_column_letter(tariff_col + price_span - 1)}{r})'
        next_col = total_col + 1
        if with_comment:
            ws1.cell(row=r, column=next_col).value = v.get("comment") or ""
            next_col += 1
        if with_egisz:
            ws1.cell(row=r, column=next_col).value = v.get("snils") or ""
            ws1.cell(row=r, column=next_col + 1).value = v.get("egisz_status") or ""
    r_sum = r
    r += 1
    total_label_col = tariff_col + 1
    ws1.merge_cells(f"{get_column_letter(total_label_col)}{r}:{get_column_letter(total_label_col + 1)}{r}")
    megre_cell = ws1[f"{get_column_letter(total_label_col)}{r}"]
    megre_cell.value = 'ВСЕГО сумма, руб'
    megre_cell.style = style_border2
    ws1.cell(row=r, column=total_col).value = f'=SUM({get_column_letter(total_col)}{6}:{get_column_letter(total_col)}{r_sum})'
    ws1.cell(row=r, column=total_col).style = style_border2

    r += 2
    ws1.cell(row=r, column=1).value = 'Свод'
    r += 1
    ws1.cell(row=r, column=1).value = 'Вид'
    ws1.cell(row=r, column=2).value = 'Кол-во'
    sum_col = 3
    if with_summary:
        ws1.cell(row=r, column=3).value = 'Цена'
        sum_col = 4
    ws1.cell(row=r, column=sum_col).value = 'Сумма'
    r += 1
    summary_rows = by_department_title_sum.items()
    if with_summary:
        summary_rows = sorted(summary_rows, key=lambda item: (item[0] in ("", None), (item[0] or "").casefold()))
    for k, v in summary_rows:
        ws1.cell(row=r, column=1).value = k
        ws1.cell(row=r, column=2).value = v.get("count", "0")
        if with_summary:
            count_letter = get_column_letter(2)
            sum_letter = get_column_letter(sum_col)
            ws1.cell(row=r, column=3).value = f'=IF({count_letter}{r}=0,0,{sum_letter}{r}/{count_letter}{r})'
        ws1.cell(row=r, column=sum_col).value = v.get("coast", "0")
        r += 1

    if mode_totals is not None:
        for title, _amount_key in REGISTRY_MODE_SUMMARY:
            stat = mode_totals.get(title) or {"count": 0, "coast": 0}
            ws1.cell(row=r, column=1).value = title
            ws1.cell(row=r, column=2).value = stat.get("count", 0)
            if with_summary:
                count_letter = get_column_letter(2)
                sum_letter = get_column_letter(sum_col)
                ws1.cell(row=r, column=3).value = f'=IF({count_letter}{r}=0,0,{sum_letter}{r}/{count_letter}{r})'
            ws1.cell(row=r, column=sum_col).value = stat.get("coast", 0)
            r += 1

    return ws1
