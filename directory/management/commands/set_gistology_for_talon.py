from django.core.management.base import BaseCommand

from directory.models import ParaclinicInputField

TITLE_PREFIXES = ("18", "20", "21")


def title_starts_with_code(title):
    text = (title or "").lstrip()
    for prefix in TITLE_PREFIXES:
        if text.startswith(prefix) and (len(text) == len(prefix) or not text[len(prefix)].isdigit()):
            return True
    return False


class Command(BaseCommand):
    help = "Проставить for_talon полям гистологии, у которых название начинается с 18, 20 или 21"

    def handle(self, *args, **options):
        fields = ParaclinicInputField.objects.filter(group__research__is_gistology=True, for_talon=False)
        field_ids = [field.id for field in fields if title_starts_with_code(field.title)]
        updated = ParaclinicInputField.objects.filter(id__in=field_ids).update(for_talon=True)
        self.stdout.write(f"Обновлено полей: {updated}")
