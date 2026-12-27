"""Build-time collectstatic configuration; deliberately imports no runtime settings."""

from pathlib import Path

SECRET_KEY = "build-only-static-assets-not-a-runtime-secret"
DEBUG = False
INSTALLED_APPS = ["django.contrib.staticfiles"]
_ROOT = Path(__file__).resolve().parent.parent
STATICFILES_DIRS = [
    path for app in ("postings", "catalog", "accounts", "notifications")
    if (path := _ROOT / app / "static").is_dir()
]
DATABASES = {}
STATIC_URL = "/static/"
STATIC_ROOT = "/app/staticfiles"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"
    },
}
USE_TZ = True
