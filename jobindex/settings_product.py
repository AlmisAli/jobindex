"""Shared product configuration; identity selection remains profile-specific."""
from pathlib import Path
from urllib.parse import urlsplit

from django.http.request import split_domain_port

from .settings_common import *


JOBINDEX_ENV = os.environ.get("JOBINDEX_ENV", "local")
if JOBINDEX_ENV not in {"local", "production"}:
    raise ImproperlyConfigured("JOBINDEX_ENV must be local or production.")
SITE_URL = (required_environment("JOBINDEX_SITE_URL") if JOBINDEX_ENV == "production"
            else os.environ.get("JOBINDEX_SITE_URL", "http://127.0.0.1:8000")).rstrip("/")
try:
    _site = urlsplit(SITE_URL)
    _site.port
except ValueError:
    raise ImproperlyConfigured("JOBINDEX_SITE_URL must be a canonical site origin.") from None
if (_site.scheme not in {"http", "https"} or not _site.hostname
        or _site.username is not None or _site.password is not None
        or _site.path or _site.query or _site.fragment
        or (JOBINDEX_ENV == "production" and _site.scheme != "https")):
    raise ImproperlyConfigured("JOBINDEX_SITE_URL must be a canonical site origin; production requires HTTPS.")
_site_host = f"[{_site.hostname}]" if ":" in _site.hostname else _site.hostname
_allowed_hosts = (required_environment("JOBINDEX_ALLOWED_HOSTS") if JOBINDEX_ENV == "production"
                  else os.environ.get("JOBINDEX_ALLOWED_HOSTS", _site_host))
ALLOWED_HOSTS = [value.strip().lower() for value in _allowed_hosts.split(",") if value.strip()]
if not ALLOWED_HOSTS or any(
        host.startswith(".") or split_domain_port(host) != (host, "") for host in ALLOWED_HOSTS):
    raise ImproperlyConfigured("Configure explicit JOBINDEX_ALLOWED_HOSTS without wildcards, ports or subdomain patterns.")
if _site_host.lower() not in ALLOWED_HOSTS:
    raise ImproperlyConfigured("JOBINDEX_ALLOWED_HOSTS must include the canonical site hostname.")
# Only web, notifier and the complete-product test profile import this module.
# This scoped key never signs sessions, verification or password-reset tokens.
UNSUBSCRIBE_SIGNING_KEY = (
    required_environment("JOBINDEX_UNSUBSCRIBE_SIGNING_KEY") if JOBINDEX_ENV == "production"
    else os.environ.get("JOBINDEX_UNSUBSCRIBE_SIGNING_KEY", "local-only-unsubscribe-development-key")
)
if UNSUBSCRIBE_SIGNING_KEY == SECRET_KEY:
    raise ImproperlyConfigured("Use a dedicated unsubscribe signing key, never the process signing key.")
ROOT_URLCONF = "jobindex.web_urls"
WSGI_APPLICATION = "jobindex.web_wsgi.application"
MIDDLEWARE = [
    "jobindex.web_middleware.ProductHeadersMiddleware",
    "jobindex.web_middleware.TrustedProxyMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "jobindex.web_middleware.RequestLimitMiddleware",
]
TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "DIRS": [], "APP_DIRS": True,
    "OPTIONS": {"context_processors": [
        "django.template.context_processors.request",
        "django.contrib.auth.context_processors.auth",
        "django.contrib.messages.context_processors.messages",
    ]},
}]
BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"
                    if JOBINDEX_ENV == "production" else "django.contrib.staticfiles.storage.StaticFilesStorage"},
}
WHITENOISE_USE_FINDERS = JOBINDEX_ENV == "local"
WHITENOISE_AUTOREFRESH = JOBINDEX_ENV == "local"
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 12}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
LOGIN_URL = "accounts:login"
LOGIN_REDIRECT_URL = "catalog:search"
LOGOUT_REDIRECT_URL = "catalog:search"
PASSWORD_RESET_TIMEOUT = 3600
SESSION_COOKIE_SECURE = JOBINDEX_ENV == "production"
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SECURE = JOBINDEX_ENV == "production"
CSRF_COOKIE_HTTPONLY = True
CSRF_COOKIE_SAMESITE = "Lax"
CSRF_TRUSTED_ORIGINS = [SITE_URL]
SECURE_SSL_REDIRECT = JOBINDEX_ENV == "production"
SECURE_REDIRECT_EXEMPT = [r"^health/ready/$"]
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
USE_X_FORWARDED_HOST = False
SECURE_HSTS_SECONDS = 31536000 if JOBINDEX_ENV == "production" else 0
SECURE_HSTS_INCLUDE_SUBDOMAINS = False
SECURE_HSTS_PRELOAD = False
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"
JOBINDEX_TRUSTED_PROXY_CIDRS = [value.strip() for value in os.environ.get(
    "JOBINDEX_TRUSTED_PROXY_CIDRS", "").split(",") if value.strip()]
JOBINDEX_EMAIL_PROVIDER = os.environ.get("JOBINDEX_EMAIL_PROVIDER", "smtp" if JOBINDEX_ENV == "local" else "resend")
DEFAULT_FROM_EMAIL = os.environ.get("JOBINDEX_FROM_EMAIL", "jobindex@localhost" if JOBINDEX_ENV == "local" else "")
EMAIL_HOST = os.environ.get("JOBINDEX_SMTP_HOST", "127.0.0.1")
EMAIL_PORT = int(os.environ.get("JOBINDEX_SMTP_PORT", "1025"))
EMAIL_HOST_USER = os.environ.get("JOBINDEX_SMTP_USERNAME", "")
EMAIL_HOST_PASSWORD = os.environ.get("JOBINDEX_SMTP_PASSWORD", "")
EMAIL_USE_TLS = os.environ.get("JOBINDEX_SMTP_USE_TLS", "false").lower() == "true"
EMAIL_TIMEOUT = 10
RESEND_API_KEY = os.environ.get("RESEND_API_KEY", "")
NOTIFICATION_MAX_ATTEMPTS = 5
NOTIFICATION_LEASE_SECONDS = 120
NOTIFICATION_POLL_SECONDS = 5
LOGGING = {
    "version": 1, "disable_existing_loggers": False,
    "formatters": {"safe": {"()": "jobindex.web_middleware.SafeEventFormatter"}},
    "handlers": {"safe": {"class": "logging.StreamHandler", "formatter": "safe"}},
    "root": {"handlers": ["safe"], "level": "INFO"},
    "loggers": {"django": {"handlers": ["safe"], "propagate": False, "level": "WARNING"}},
}
