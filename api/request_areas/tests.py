import json
from datetime import date

from django.contrib.auth.models import AnonymousUser, Group, User
from django.test import RequestFactory, TestCase, override_settings
from django.urls import resolve
from django.utils import timezone

from clients.models import Card, CardBase, Individual
from contracts.models import PriceCoast, PriceName
from directions.models import Issledovaniya, Napravleniya
from directory.models import Researches
from external_system.models import InstrumentalResearchRefbook
from hospitals.models import Hospitals, TitleResearchHospital
from podrazdeleniya.models import Podrazdeleniya
from users.models import DoctorProfile, PermissionHospitalProtocolDoctorProfile

from . import views
from .directory import associations


@override_settings(CACHES={'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache', 'LOCATION': 'area-tests'}})
class RequestAreasTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.hospital = Hospitals.objects.create(title='A')
        cls.user = User.objects.create(username='area_test')
        cls.user.groups.add(Group.objects.get_or_create(name='Заполнение заявок')[0], Group.objects.get_or_create(name='Создание и исполнение заявок')[0])
        doctor = DoctorProfile.objects.create(user=cls.user, hospital=cls.hospital)
        PermissionHospitalProtocolDoctorProfile.objects.create(doctor_profile=doctor, hospital=cls.hospital)
        patient = Individual.objects.create(family='Тест', name='Пример', patronymic='Учебный', birthday=date(2000, 1, 1))
        card = Card.objects.create(individual=patient, base=CardBase.objects.create())
        cls.order = Napravleniya.objects.create(client=card, hospital=cls.hospital, is_request=True, data_sozdaniya=timezone.now())
        cls.other = Napravleniya.objects.create(client=card, hospital=Hospitals.objects.create(title='B'), is_request=True, data_sozdaniya=timezone.now())
        department = Podrazdeleniya.objects.create(title='Тест', p_type=3)
        cls.services = []
        for code, area in [('a', 'Первая'), ('b', 'Вторая')]:
            InstrumentalResearchRefbook.objects.create(code_nsi=code, area=area, localization='Подгруппа')
            service = Researches.objects.create(title='Одинаковое название', internal_code='same', nsi_id=code, podrazdeleniye=department, is_paraclinic=True)
            cls.services.append(service)
            Issledovaniya.objects.create(napravleniye=cls.order, research=service)

    def post(self, **params):
        request = RequestFactory().post('/', params, content_type='application/json')
        request.user = self.user
        return request

    @override_settings(ROOT_URLCONF='api.request_areas.root_urls')
    def test_routes_are_additive(self):
        self.assertIs(resolve('/api/request-areas/by-status').func, views.by_status)
        self.assertIs(resolve('/api/request-areas/by-number').func, views.by_number)
        self.assertIs(resolve('/api/request-areas/catalog').func, views.catalog)
        self.assertIs(resolve('/api/requests/by-status').func, views.get_requests_by_status)
        self.assertIs(resolve('/api/requests/by-number').func, views.get_request_by_number)
        self.assertIs(resolve('/api/researches/all').func, views.get_researches)

    def test_no_access_without_role(self):
        for user in (AnonymousUser(), User.objects.create(username='without_role')):
            request = self.post()
            request.user = user
            for view in (views.catalog, views.by_number, views.by_status):
                self.assertEqual(view(request).status_code, 302)

    def test_catalog_uses_live_hospital_prices_and_directory(self):
        today = timezone.localdate()
        for index, service in enumerate(self.services):
            hospital = Hospitals.objects.create(title=f'Test {index}', only_services_with_hospital_synonym=True)
            user = User.objects.create(username=f'picker_{index}')
            user.groups.add(Group.objects.get(name='Создание и исполнение заявок'))
            DoctorProfile.objects.create(user=user, hospital=hospital)
            price = PriceName.objects.create(title=hospital.title, hospital=hospital, subcontract=True, date_start=today, date_end=today)
            PriceCoast.objects.create(price_name=price, research=service, coast=1)
            alias = TitleResearchHospital.objects.create(title='Общий синоним')
            alias.hospital.add(hospital)
            alias.research.add(service)
            request = self.post(ids=[item.pk for item in self.services])
            request.user = user
            data = json.loads(views.catalog(request).content)['directory']
            self.assertEqual(list(data), [str(service.pk)])
            self.assertEqual(data[str(service.pk)]['area'], ['Первая', 'Вторая'][index])
            self.assertEqual(data[str(service.pk)]['localization'], 'Подгруппа')
            InstrumentalResearchRefbook.objects.filter(code_nsi=service.nsi_id).update(area='Новая')
            updated = json.loads(views.catalog(request).content)['directory']
            self.assertEqual(updated[str(service.pk)]['area'], 'Новая')

    def test_unknown_and_conflicting_links_stay_unclassified(self):
        InstrumentalResearchRefbook.objects.create(code_nsi='a', area='Конфликт')
        with self.assertNumQueries(1):
            values = dict(associations(enumerate(['a', '-1', None, 'missing', ' b '])))
        self.assertEqual(list(values.values())[:4], [None] * 4)
        self.assertEqual(values[4]['area'], 'Вторая')

    def test_empty_spreadsheet_cells(self):
        InstrumentalResearchRefbook.objects.create(code_nsi='empty', area=' None ', localization='  ')
        data = dict(associations([(1, 'empty')]))[1]
        self.assertEqual((data['area'], data['localization']), ('', ''))

    def test_doctor_list_and_number_preserve_stock_payload_and_hospital_access(self):
        Issledovaniya.objects.create(napravleniye=self.order, research=Researches.objects.create(title='Без связи'))
        rows = json.loads(views.by_status(self.post()).content)['rows']
        self.assertEqual([row['id'] for row in rows], [self.order.pk])
        result = json.loads(views.by_number(self.post(number=self.order.pk)).content)['request']
        self.assertEqual(result.pop('areas'), ['', 'Вторая', 'Первая'])
        self.assertEqual(rows[0].pop('areas'), ['', 'Вторая', 'Первая'])
        self.assertEqual(result, json.loads(views.get_request_by_number(self.post(number=self.order.pk)).content)['request'])
        self.assertEqual(rows[0], json.loads(views.get_requests_by_status(self.post()).content)['rows'][0])
        denied = json.loads(views.by_number(self.post(number=self.other.pk)).content)
        self.assertIsNone(denied['request'])
        self.assertIn('error', denied)
