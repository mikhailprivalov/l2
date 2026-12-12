"""Use Django's test-only schema creation for L2 apps without migration files."""

from laboratory.settings import *  # noqa: F403,F401
from laboratory.settings import DATABASES as databases

ROOT_URLCONF = 'api.request_areas.root_urls'
DATABASES = {**databases, 'default': {**databases['default'], 'TEST': {**databases['default'].get('TEST', {}), 'MIGRATE': False}}}
