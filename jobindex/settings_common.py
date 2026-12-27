"""Shared configuration for disposable local development capabilities."""

import os

from django.core.exceptions import ImproperlyConfigured


def required_environment(name):
    value = os.environ.get(name)
    if not value:
        raise ImproperlyConfigured(f"Set the required environment variable {name}.")
    return value


def database_configuration(user, password_variable):
    return {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.environ.get("JOBINDEX_DB_NAME", "jobindex_dev"),
        "USER": user,
        "PASSWORD": required_environment(password_variable),
        "HOST": os.environ.get("JOBINDEX_DB_HOST", "127.0.0.1"),
        "PORT": os.environ.get("JOBINDEX_DB_PORT", "55432"),
        "OPTIONS": {
            "connect_timeout": 3,
            "options": "-c statement_timeout=3000",
        },
    }


SECRET_KEY = required_environment("DJANGO_SECRET_KEY")
DEBUG = False
ALLOWED_HOSTS = ["localhost", "127.0.0.1", "[::1]"]
ROOT_URLCONF = "jobindex.urls"
WSGI_APPLICATION = "jobindex.wsgi.application"
INSTALLED_APPS = [
    "django.contrib.auth", "django.contrib.contenttypes", "django.contrib.sessions",
    "django.contrib.messages", "django.contrib.staticfiles",
    "postings", "catalog", "accounts", "notifications", "indexing",
]
AUTH_USER_MODEL = "accounts.User"
STATIC_URL = "/static/"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
LANGUAGE_CODE = "en-ca"
TIME_ZONE = "UTC"
USE_TZ = True
