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
        fields = ParaclinicInputField.objects.filter(group__research__is_gistology=True, for_talon=False).select_related("group__research")
        matched = [field for field in fields if title_starts_with_code(field.title)]
        templates = {}
        for field in matched:
            research = field.group.research
            templates.setdefault(research.id, {"title": research.title, "fields": []})
            templates[research.id]["fields"].append(field.title)
        for research_id, template in templates.items():
            self.stdout.write(f"Шаблон {research_id}: {template['title']}")
            for title in template["fields"]:
                self.stdout.write(f"  {title}")
        updated = ParaclinicInputField.objects.filter(id__in=[field.id for field in matched]).update(for_talon=True)
        self.stdout.write(f"Обновлено полей: {updated}")
