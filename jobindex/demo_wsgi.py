"""Separate local-only synthetic serving profile; no privileged child secrets."""
import os

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.core.wsgi import get_wsgi_application

from .capabilities import require_isolated_environment

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "jobindex.settings_demo")
require_isolated_environment("demo")
if (settings.DATABASES["default"]["USER"] != "jobindex_demo"
        or settings.ROOT_URLCONF != "jobindex.demo_urls"):
    raise ImproperlyConfigured("Synthetic serving requires only the isolated demo profile and credential.")
application = get_wsgi_application()
