"""Public jobs plus narrowly granted personal-feature storage; no source writes."""
from .capabilities import require_isolated_environment

require_isolated_environment("web")

from .settings_product import *

DATABASES = {"default": database_configuration("jobindex_web", "JOBINDEX_WEB_PASSWORD")}
