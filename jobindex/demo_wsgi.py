"""Separate local-only synthetic serving profile; no privileged child secrets."""
import os

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "jobindex.settings_demo")
if (settings.DATABASES["default"]["USER"] != "jobindex_demo"
        or settings.ROOT_URLCONF != "jobindex.demo_urls"
        or any(os.environ.get(name) for name in (
            "JOBINDEX_POSTGRES_PASSWORD", "JOBINDEX_MIGRATION_PASSWORD",
            "JOBINDEX_INGEST_PASSWORD", "JOBINDEX_DB_PASSWORD",
        ))):
    raise ImproperlyConfigured("Synthetic serving requires only the isolated demo profile and credential.")
application = get_wsgi_application()
