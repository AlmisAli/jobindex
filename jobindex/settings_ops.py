"""Private source configuration/grouping capability, not a web server."""
from .capabilities import require_isolated_environment

require_isolated_environment("ops")

from .settings_common import *

DATABASES = {"default": database_configuration("jobindex_ops", "JOBINDEX_OPS_PASSWORD")}
