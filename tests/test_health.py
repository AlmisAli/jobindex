from unittest.mock import patch

from django.db import OperationalError
from django.test import SimpleTestCase


class ReadinessFailureTests(SimpleTestCase):
    def test_database_failure_is_unavailable_without_backend_details(self):
        with patch("jobindex.health.connection") as database:
            database.cursor.side_effect = OperationalError(
                "synthetic private backend diagnostic"
            )
            response = self.client.get("/health/ready/")

        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json(), {"status": "unavailable"})
        self.assertNotContains(
            response, "synthetic private backend diagnostic", status_code=503
        )
        self.assertIn("no-store", response.headers["Cache-Control"])
