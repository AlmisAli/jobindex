"""Process credentials are capabilities, not a shared application environment."""
import os

from django.core.exceptions import ImproperlyConfigured


_DATABASE_SECRETS = {
    "runtime": "JOBINDEX_DB_PASSWORD",
    "migrate": "JOBINDEX_MIGRATION_PASSWORD",
    "ingest": "JOBINDEX_INGEST_PASSWORD",
    "demo": "JOBINDEX_DEMO_PASSWORD",
    "web": "JOBINDEX_WEB_PASSWORD",
    "notify": "JOBINDEX_NOTIFY_PASSWORD",
    "ops": "JOBINDEX_OPS_PASSWORD",
    "worker": "JOBINDEX_WORKER_PASSWORD",
    "backup": "JOBINDEX_BACKUP_PASSWORD",
    "bootstrap": "JOBINDEX_POSTGRES_PASSWORD",
}
_DELIVERY_SECRETS = frozenset({"RESEND_API_KEY", "JOBINDEX_SMTP_PASSWORD", "JOBINDEX_SMTP_USERNAME"})
_SERVICE_SIGNING_SECRETS = {
    "web": frozenset({"DJANGO_SECRET_KEY", "JOBINDEX_UNSUBSCRIBE_SIGNING_KEY"}),
    "notify": frozenset({"DJANGO_SECRET_KEY", "JOBINDEX_NOTIFY_SECRET_KEY", "JOBINDEX_UNSUBSCRIBE_SIGNING_KEY"}),
    "worker": frozenset({"DJANGO_SECRET_KEY", "JOBINDEX_WORKER_SECRET_KEY"}),
    "ops": frozenset({"DJANGO_SECRET_KEY", "JOBINDEX_OPS_SECRET_KEY"}),
    "migrate": frozenset({"DJANGO_SECRET_KEY", "JOBINDEX_MIGRATION_SECRET_KEY"}),
}
_ALL_SIGNING_SECRETS = frozenset().union(*_SERVICE_SIGNING_SECRETS.values())


def require_isolated_environment(capability):
    own = _DATABASE_SECRETS[capability]
    forbidden = {name for name in _DATABASE_SECRETS.values() if name != own}
    if capability != "notify":
        forbidden |= _DELIVERY_SECRETS
    if capability != "worker":
        forbidden.update(name for name in os.environ if name.startswith("JOBINDEX_SOURCE_"))
    allowed_signing = _SERVICE_SIGNING_SECRETS.get(capability, {"DJANGO_SECRET_KEY"})
    forbidden |= _ALL_SIGNING_SECRETS - allowed_signing
    if capability != "worker":
        forbidden.add("JOBINDEX_WORKER_USER")
    if any(os.environ.get(name) for name in forbidden):
        raise ImproperlyConfigured("Run this capability with only its own credentials.")
