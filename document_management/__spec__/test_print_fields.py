import unittest
from datetime import date
from types import SimpleNamespace

from document_management.print_fields import (
    curator_context,
    curator_names_for_print,
    curator_print_key,
    doctor_short_fio,
    field_print_key,
    merge_curator_names,
    monitoring_period_text,
    gost_signature_stamp_lines,
    signature_stamp_lines,
)


def period(**kwargs):
    defaults = {
        "type_period": "",
        "period_param_year": None,
        "period_param_month": None,
        "period_param_quarter": None,
        "period_param_halfyear": None,
        "period_param_week_date_start": None,
        "period_param_week_date_end": None,
        "period_date": None,
    }
    defaults.update(kwargs)
    return SimpleNamespace(**defaults)


class PrintFieldsTest(unittest.TestCase):
    def test_month_period_is_a_word_and_a_year(self):
        self.assertEqual(monitoring_period_text(period(type_period="PERIOD_MONTH", period_param_month=12, period_param_year=2026)), "декабрь 2026 года")

    def test_quarter_period_matches_the_form_heading(self):
        self.assertEqual(monitoring_period_text(period(type_period="PERIOD_QURTER", period_param_quarter=1, period_param_year=2026)), "1 квартал 2026 года")

    def test_half_year_and_year(self):
        self.assertEqual(monitoring_period_text(period(type_period="PERIOD_HALFYEAR", period_param_halfyear=2, period_param_year=2026)), "2 полугодие 2026 года")
        self.assertEqual(monitoring_period_text(period(type_period="PERIOD_YEAR", period_param_year=2026)), "2026 год")

    def test_week_period_uses_the_stored_dates(self):
        text = monitoring_period_text(period(type_period="PERIOD_WEEK", period_param_week_date_start=date(2026, 3, 2), period_param_week_date_end=date(2026, 3, 8)))
        self.assertEqual(text, "02.03.2026–08.03.2026")

    def test_empty_period_stays_blank(self):
        self.assertEqual(monitoring_period_text(None), "")

    def test_short_fio_has_no_space_between_initials(self):
        self.assertEqual(doctor_short_fio("Дугина", "Надежда", "Юрьевна"), "Дугина Н.Ю.")

    def test_field_name_uses_the_indicator_number(self):
        group = "1.1 Достижение плановых объемов"
        self.assertEqual(field_print_key(group, "Значение, %"), "значение_1_1")
        self.assertEqual(field_print_key(group, "Балл"), "балл_1_1")
        self.assertEqual(curator_print_key(group), "куратор_1_1")
        self.assertEqual(field_print_key("2.15 Показатель выполненных медицинских абортов", "Значение"), "значение_2_15")

    def test_block_and_total_names(self):
        self.assertEqual(field_print_key("БЛОК 1 Выполнение объемов", "Сумма баллов"), "сумма_блок_1")
        self.assertEqual(field_print_key("БЛОК 1 Выполнение объемов", "Вес блока"), "вес_блок_1")
        self.assertEqual(field_print_key("Итог", "Итоговый результат, баллы"), "итог_баллы")
        self.assertEqual(field_print_key("Итог", "Итоговый результат, %"), "итог_процент")

    def test_copy_keeps_the_parent_curator_until_it_has_its_own(self):
        merged = merge_curator_names({"куратор_1_1": "Дугина Н.Ю."}, {})
        self.assertEqual(curator_context(merged), {"куратор_1_1": "Дугина Н.Ю."})
        replaced = merge_curator_names({"куратор_1_1": "Дугина Н.Ю."}, {"куратор_1_1": "Иванова А.Ю."})
        self.assertEqual(curator_context(replaced)["куратор_1_1"], "Иванова А.Ю.")

    def test_curator_is_printed_only_on_the_journal_copy(self):
        parent = {"куратор_1_1": "Дугина Н.Ю."}
        self.assertEqual(curator_names_for_print(True, parent), {"куратор_1_1": "Дугина Н.Ю."})
        self.assertEqual(curator_names_for_print(False, parent), {})

    def test_signature_stamp_names_the_signer(self):
        lines = signature_stamp_lines("Дугина Надежда Юрьевна", "01.12.2026 15:40", "AABB", "01.01.2026", "01.01.2027")
        self.assertEqual(lines[0], "ДОКУМЕНТ ПОДПИСАН ЭЛЕКТРОННОЙ ПОДПИСЬЮ")
        self.assertIn("Дугина Надежда Юрьевна", lines)
        self.assertIn("01.12.2026 15:40", lines)
        self.assertIn("Сертификат: AABB", lines)
        self.assertIn("Действителен с 01.01.2026 по 01.01.2027", lines)

    def test_gost_stamp_names_the_certificate_owner(self):
        lines = gost_signature_stamp_lines("Дугина Надежда Юрьевна", "AABB", "01.01.2026", "01.01.2027")
        self.assertEqual(
            lines,
            [
                "ДОКУМЕНТ ПОДПИСАН ЭЛЕКТРОННОЙ ПОДПИСЬЮ",
                "Сертификат: AABB",
                "Владелец: Дугина Надежда Юрьевна",
                "Действителен с 01.01.2026 по 01.01.2027",
            ],
        )

    def test_unapproved_name_is_left_out(self):
        self.assertEqual(curator_context({"куратор_1_1": ""}), {})
        self.assertEqual(doctor_short_fio("", "Надежда", "Юрьевна"), "")


if __name__ == "__main__":
    unittest.main()
