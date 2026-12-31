"""Credential-free, database-free local visual testing; never a product profile."""
import os
import secrets
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

if os.environ.get("JOBINDEX_ENV") != "local":
    raise ImproperlyConfigured("Visual fixtures require explicit JOBINDEX_ENV=local.")

JOBINDEX_ENV = "local"
LOCAL_VISUAL_FIXTURE = True
SECRET_KEY = secrets.token_urlsafe(48)
DEBUG = False
ALLOWED_HOSTS = ["localhost", "127.0.0.1", "[::1]"]
ROOT_URLCONF = "jobindex.visual_urls"
WSGI_APPLICATION = None
INSTALLED_APPS = ["django.contrib.staticfiles", "catalog"]
DATABASES = {"default": {"ENGINE": "django.db.backends.dummy"}}
MIDDLEWARE = [
    "catalog.visual_boundary.LocalVisualBoundary",
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "DIRS": [], "APP_DIRS": True,
    "OPTIONS": {"context_processors": ["django.template.context_processors.request"]},
}]
STATIC_URL = "/static/"
STATIC_ROOT = Path(__file__).resolve().parent.parent / "staticfiles"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}
WHITENOISE_USE_FINDERS = True
WHITENOISE_AUTOREFRESH = True
LANGUAGE_CODE = "en-ca"
TIME_ZONE = "UTC"
USE_TZ = True
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
X_FRAME_OPTIONS = "DENY"
