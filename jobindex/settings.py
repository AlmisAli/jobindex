"""Read-only local web capability; no migration or ingestion credentials."""

from .settings_common import *

DATABASES = {
    "default": database_configuration("jobindex_runtime", "JOBINDEX_DB_PASSWORD")
}
