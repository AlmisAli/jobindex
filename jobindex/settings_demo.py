"""Opt-in local synthetic browser capability; never the normal web runtime."""
from .settings_common import *

DATABASES = {
    "default": database_configuration("jobindex_demo", "JOBINDEX_DEMO_PASSWORD")
}
ROOT_URLCONF = "jobindex.demo_urls"
WSGI_APPLICATION = "jobindex.demo_wsgi.application"
ALLOWED_HOSTS = ["localhost", "127.0.0.1"]
MIDDLEWARE = ["jobindex.demo_middleware.SyntheticDemoBoundary", *MIDDLEWARE]
TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "APP_DIRS": True,
    "OPTIONS": {"context_processors": ["django.template.context_processors.request"]},
}]
