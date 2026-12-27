"""One actual database login bound to one approved source by PostgreSQL RLS."""
import re

from .capabilities import require_isolated_environment

require_isolated_environment("worker")

from .settings_common import *

_worker_user = required_environment("JOBINDEX_WORKER_USER")
if re.fullmatch(r"jobindex_source_[0-9]+", _worker_user) is None:
    raise ImproperlyConfigured("JOBINDEX_WORKER_USER must be a provisioned source login.")
DATABASES = {"default": database_configuration(_worker_user, "JOBINDEX_WORKER_PASSWORD")}
DATABASES["default"]["OPTIONS"]["options"] += " -c lock_timeout=2000"
