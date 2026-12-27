"""Offline process-environment boundaries; no database or source access."""
import os
import unittest
from unittest.mock import patch

from django.core.exceptions import ImproperlyConfigured

from jobindex.capabilities import require_isolated_environment


class CapabilityIsolationTests(unittest.TestCase):
    def test_source_secrets_are_worker_only_including_unknown_names(self):
        for capability in ("web", "notify", "ops", "migrate", "runtime", "ingest", "demo"):
            for name in ("JOBINDEX_SOURCE_TOKEN", "JOBINDEX_SOURCE_FUTURE_SECRET"):
                with self.subTest(capability=capability, name=name):
                    with patch.dict(os.environ, {name: "private"}, clear=True):
                        with self.assertRaises(ImproperlyConfigured):
                            require_isolated_environment(capability)

    def test_worker_accepts_only_its_database_and_source_credentials(self):
        environment = {
            "DJANGO_SECRET_KEY": "worker-process-key",
            "JOBINDEX_WORKER_USER": "jobindex_source_1",
            "JOBINDEX_WORKER_PASSWORD": "worker-password",
            "JOBINDEX_SOURCE_FUTURE_SECRET": "source-token",
        }
        with patch.dict(os.environ, environment, clear=True):
            require_isolated_environment("worker")
            for name in ("JOBINDEX_WEB_PASSWORD", "JOBINDEX_NOTIFY_PASSWORD", "RESEND_API_KEY",
                         "JOBINDEX_UNSUBSCRIBE_SIGNING_KEY", "JOBINDEX_NOTIFY_SECRET_KEY"):
                with self.subTest(name=name), patch.dict(os.environ, {name: "foreign"}):
                    with self.assertRaises(ImproperlyConfigured):
                        require_isolated_environment("worker")

    def test_web_and_notify_share_only_the_unsubscribe_key(self):
        for capability, password in (("web", "JOBINDEX_WEB_PASSWORD"),
                                     ("notify", "JOBINDEX_NOTIFY_PASSWORD")):
            environment = {"DJANGO_SECRET_KEY": capability + "-process-key",
                           "JOBINDEX_UNSUBSCRIBE_SIGNING_KEY": "dedicated-key", password: "own"}
            with self.subTest(capability=capability), patch.dict(os.environ, environment, clear=True):
                require_isolated_environment(capability)
                for name in ("JOBINDEX_WORKER_PASSWORD", "JOBINDEX_OPS_PASSWORD",
                             "JOBINDEX_MIGRATION_PASSWORD", "JOBINDEX_WORKER_USER"):
                    with self.subTest(name=name), patch.dict(os.environ, {name: "foreign"}):
                        with self.assertRaises(ImproperlyConfigured):
                            require_isolated_environment(capability)
        with patch.dict(os.environ, {"RESEND_API_KEY": "provider-secret"}, clear=True):
            with self.assertRaises(ImproperlyConfigured):
                require_isolated_environment("web")
            require_isolated_environment("notify")

    def test_empty_optional_environment_values_are_not_credentials(self):
        with patch.dict(os.environ, {"JOBINDEX_SOURCE_TOKEN": "", "RESEND_API_KEY": "",
                                     "JOBINDEX_WORKER_PASSWORD": ""}, clear=True):
            require_isolated_environment("web")


if __name__ == "__main__":
    unittest.main()
