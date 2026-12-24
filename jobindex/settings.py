"""Disposable local development only; not deployment settings."""

import os

from django.core.exceptions import ImproperlyConfigured


def required_environment(name):
    value = os.environ.get(name)
    if not value:
        raise ImproperlyConfigured(f"Set the required environment variable {name}.")
    return value


SECRET_KEY = required_environment("DJANGO_SECRET_KEY")
DEBUG = False
ALLOWED_HOSTS = ["localhost", "127.0.0.1", "[::1]"]
ROOT_URLCONF = "jobindex.urls"
WSGI_APPLICATION = "jobindex.wsgi.application"
INSTALLED_APPS = []
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": "jobindex_dev",
        "USER": "jobindex_runtime",
        "PASSWORD": required_environment("JOBINDEX_DB_PASSWORD"),
        "HOST": "127.0.0.1",
        "PORT": os.environ.get("JOBINDEX_DB_PORT", "55432"),
        "OPTIONS": {
            "connect_timeout": 3,
            "options": "-c statement_timeout=3000",
        },
    }
}
LANGUAGE_CODE = "en-ca"
TIME_ZONE = "UTC"
USE_TZ = True
