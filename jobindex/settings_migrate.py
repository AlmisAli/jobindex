"""Protected local schema commands, never a web-serving capability."""

from .settings_common import *

DATABASES = {
    "default": database_configuration("jobindex_migrator", "JOBINDEX_MIGRATION_PASSWORD")
}
DATABASES["default"]["TEST"] = {"NAME": "jobindex_test"}
