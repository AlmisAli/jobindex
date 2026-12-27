"""Public product entry point; cannot run with an ingestion or owner credential."""
import os

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.core.wsgi import get_wsgi_application

from .capabilities import require_isolated_environment

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "jobindex.settings_web")
require_isolated_environment("web")
if (settings.DATABASES["default"]["USER"] != "jobindex_web"
        or settings.ROOT_URLCONF != "jobindex.web_urls"):
    raise ImproperlyConfigured("Product serving requires the isolated web profile.")
application = get_wsgi_application()
