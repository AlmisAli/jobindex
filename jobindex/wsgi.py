import os

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "jobindex.settings")
if settings.DATABASES["default"]["USER"] != "jobindex_runtime":
    raise ImproperlyConfigured("Web serving requires the restricted runtime profile.")
application = get_wsgi_application()
