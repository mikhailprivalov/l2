"""Read-only additions for the optional pages. All visibility decisions stay in L2."""

import json
from collections import defaultdict
from types import SimpleNamespace

from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from api.requests.views import get_request_by_number, get_requests_by_status
from api.researches.views import get_researches
from directions.models import Issledovaniya
from directory.models import Researches
from laboratory.decorators import group_required
from podrazdeleniya.models import Podrazdeleniya

from .directory import associations


@never_cache
@require_POST
@login_required
@group_required('Создание и исполнение заявок', 'Лаборант-диагностики')
def catalog(request):
    # Use the same hospital and role filters as the picker. Section IDs from
    # document management are not research IDs even if the numbers coincide.
    context = SimpleNamespace(user=request.user, GET={'withHospitalSynonym': 'true'}, plain_response=True)
    departments = get_researches(context)['researches']
    ids = {row['pk'] for key, rows in departments.items() if str(key) != str(2 - Podrazdeleniya.DOU) for row in rows if not row.get('auto_deselect')}
    pairs = Researches.objects.filter(pk__in=ids).values_list('pk', 'nsi_id')
    return JsonResponse({'directory': dict(associations(pairs))})


def _with_areas(response):
    # Only enrich directions returned by the decorated stock view. Do not query
    # arbitrary IDs from the caller or duplicate L2 hospital permission logic.
    if not isinstance(response, JsonResponse) or response.status_code != 200:
        return response
    payload = json.loads(response.content)
    rows = payload.get('rows') or ([payload['request']] if payload.get('request') else [])
    if not rows or payload.get('error'):
        return response

    pairs = Issledovaniya.objects.filter(napravleniye_id__in={row['id'] for row in rows}).values_list('napravleniye_id', 'research__nsi_id')
    areas = defaultdict(set)
    for key, data in associations(pairs):
        areas[key].add(data['area'] if data else '')
    for row in rows:
        row['areas'] = sorted(areas[row['id']]) or ['']
    return JsonResponse(payload)


@never_cache
@require_POST
def by_status(request):
    return _with_areas(get_requests_by_status(request))


@never_cache
@require_POST
def by_number(request):
    return _with_areas(get_request_by_number(request))
