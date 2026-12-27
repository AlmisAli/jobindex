"""Notification-only capability; no raw accounts, sessions or source credentials."""
from .capabilities import require_isolated_environment

require_isolated_environment("notify")

from .settings_product import *

DATABASES = {"default": database_configuration("jobindex_notify", "JOBINDEX_NOTIFY_PASSWORD")}
# Transport stages have individual timeouts, not a total wall-clock deadline.
# Keep the permission-lock transaction alive while bounded delivery I/O runs.
DATABASES["default"]["OPTIONS"]["options"] = (
    "-c statement_timeout=15000 -c lock_timeout=2000 -c idle_in_transaction_session_timeout=0"
)
