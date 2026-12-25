"""Local synthetic-dataset ingestion, not a live-source worker profile."""

from .settings_common import *

DATABASES = {
    "default": database_configuration("jobindex_ingest", "JOBINDEX_INGEST_PASSWORD")
}
