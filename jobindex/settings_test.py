"""Complete product contract tests on the disposable migration-owned database."""
from .settings_product import *

DATABASES = {"default": database_configuration("jobindex_migrator", "JOBINDEX_MIGRATION_PASSWORD")}
DATABASES["default"]["TEST"] = {"NAME": "jobindex_test"}
ALLOWED_HOSTS = ["testserver", "localhost", "127.0.0.1"]
