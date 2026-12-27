from django.core.management.base import BaseCommand, CommandError
from directory.models import Researches


class Command(BaseCommand):
    help = (
        "Прописать всем услугам cda_template_file, например path/cda_v5.xml. "
    )

    def add_arguments(self, parser):
        parser.add_argument("template_name", type=str, help='Путь шаблона, например "path/cda_v5.xml"')

    def handle(self, *args, **kwargs):
        template_name = kwargs["template_name"]

        researches = Researches.objects.filter(is_paraclinic=True)
        for r in researches:
            r.cda_template_file = template_name
            r.save()
