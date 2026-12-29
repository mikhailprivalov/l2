from dateutil.relativedelta import relativedelta
from brokers_queue.rmq.publisher import broker_publish_msg
from laboratory.settings import RMQ_AUTH_PARAM, PERIOD_DAYS_SEND_RESULT_ECP
from laboratory.utils import current_time
from django.core.management.base import BaseCommand
from directions.models import Napravleniya, Issledovaniya


class Command(BaseCommand):
    help = "Отправить параклиник результаты в N3 очередь"

    def add_arguments(self, parser):
        parser.add_argument('dirs', type=str)

    def handle(self, *args, **kwargs):
        if kwargs["dirs"]:
            dirs = kwargs["dirs"]
        else:
            dirs = ''
        if len(dirs) > 0:
            dirs = [int(i) for i in dirs.split(",")]
            d_qs = Napravleniya.objects.filter(pk__in=dirs)
        else:
            date = current_time() + relativedelta(days=PERIOD_DAYS_SEND_RESULT_ECP)
            d_qs = Napravleniya.objects.filter(total_confirmed=True, n3_iemk_ok=False, last_confirmed_at__gte=date, need_resend_n3=True)
        use_exchange_name = RMQ_AUTH_PARAM.get("n3_iemk_exchange_name")
        use_routing_key = RMQ_AUTH_PARAM.get("n3_iemk_routing_key")
        for i in d_qs:
            iss = Issledovaniya.objects.filter(napravleniye_id=i.pk).first()
            if not iss.research.podrazdeleniye:
                continue
            if iss.research.podrazdeleniye.p_type != 3:
                continue
            broker_publish_msg(i.pk, use_exchange_name=use_exchange_name, use_routing_key=use_routing_key)
            i.received_by_rmq = False
            i.need_resend_n3 = False
            i.save()
