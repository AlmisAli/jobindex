"""Database-forbidden regressions for the isolated original visual workspace."""
import os
import runpy
from copy import deepcopy
from unittest.mock import patch

from django.core import signing
from django.core.exceptions import ImproperlyConfigured
from django.core.management import call_command
from django.core.management.base import CommandError
from django.http import HttpResponse
from django.test import RequestFactory, SimpleTestCase, override_settings
from django.urls import Resolver404, resolve

from catalog.visual_boundary import LocalVisualBoundary
from catalog.visual_data import fixture_rows
from catalog.visual_search import fixture_page, matches
from postings.catalog import PAGE_SIZE, parse_search
from postings.validation import FixtureError

_VISUAL_SETTINGS = {
    "JOBINDEX_ENV": "local", "LOCAL_VISUAL_FIXTURE": True,
    "ROOT_URLCONF": "jobindex.visual_urls", "ALLOWED_HOSTS": ["localhost", "127.0.0.1", "[::1]"],
    "DATABASES": {"default": {"ENGINE": "django.db.backends.dummy"}},
    "MIDDLEWARE": ["catalog.visual_boundary.LocalVisualBoundary"],
    "SECRET_KEY": "isolated-fictional-visual-test-key",
}


@override_settings(**_VISUAL_SETTINGS)
class VisualWorkspaceTests(SimpleTestCase):
    def test_original_dataset_has_no_external_destinations_or_permission_claims(self):
        rows = fixture_rows()
        self.assertGreaterEqual(len(rows), 30)
        self.assertEqual(len({row["job_id"] for row in rows}), len(rows))
        for row in rows:
            self.assertIn("fictional", row["employer_name"])
            self.assertIn("FICTIONAL VISUAL TEST FIXTURE", row["description_text"])
            self.assertFalse(row["application_url"])
            self.assertFalse(row["source_url"])
            self.assertTrue(all(office["country_code"] == "CA" for office in row["locations"]))
        rows[0]["locations"][0]["city"] = "Changed"
        self.assertEqual(fixture_rows()[0]["locations"][0]["city"], "Toronto")

    def test_signed_pages_round_trip_without_duplicates_and_bind_filters(self):
        first = fixture_page(fixture_rows(), {})
        self.assertEqual(first["total_count"], 36)
        self.assertEqual(len(first["rows"]), PAGE_SIZE)
        second = fixture_page(fixture_rows(), {}, first["next_cursor"])
        self.assertFalse(second["next_cursor"])
        self.assertEqual(len(second["rows"]), 16)
        self.assertFalse({row["job_id"] for row in first["rows"]} & {row["job_id"] for row in second["rows"]})
        back = fixture_page(fixture_rows(), {}, second["previous_cursor"])
        self.assertEqual([row["job_id"] for row in back["rows"]], [row["job_id"] for row in first["rows"]])
        for token, values in ((first["next_cursor"] + "x", {}), (first["next_cursor"], {"q": "Python"})):
            with self.assertRaises(FixtureError):
                fixture_page(fixture_rows(), values, token)
        with self.assertRaises(FixtureError):
            fixture_page(fixture_rows(), {}, signing.dumps({"parameters": parse_search({}), "offset": True}, salt="catalog.local-visual.page.v1"))
        with self.assertRaises(FixtureError):
            fixture_page(fixture_rows(), {}, signing.dumps({"parameters": parse_search({}), "offset": 20}, salt="catalog.page.v1"))

    def test_search_filter_sort_counts_use_actual_rows(self):
        page = fixture_page(fixture_rows(), {"q": "Python", "work_model": "remote", "sort": "title"})
        self.assertGreater(page["total_count"], 0)
        self.assertTrue(all("python" in row["description_text"].lower() for row in page["rows"]))
        self.assertTrue(all(any(office["work_model"] == "remote" for office in row["locations"]) for row in page["rows"]))
        self.assertEqual([row["title"] for row in page["rows"]], sorted(row["title"] for row in page["rows"]))
        newest = fixture_page(fixture_rows(), {"sort": "newest"})["rows"]
        self.assertEqual([row["first_observed_at"] for row in newest], sorted((row["first_observed_at"] for row in newest), reverse=True))
        self.assertEqual(fixture_page(fixture_rows(), {"q": "not-a-fixture-word"})["total_count"], 0)

    def test_real_templates_and_native_detail_navigation_are_fixture_only(self):
        response = self.client.get("/", HTTP_HOST="localhost")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["local_visual_fixture"])
        self.assertEqual(response.context["total_count"], 36)
        self.assertContains(response, "fictional")
        self.assertNotContains(response, 'href="/accounts/')
        self.assertNotContains(response, 'action="/accounts/')
        row = response.context["postings"][0]
        detail = self.client.get(row["detail_url"], HTTP_HOST="localhost")
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.context["posting"]["job_id"], row["job_id"])
        self.assertTrue(detail.context["local_visual_fixture"])
        self.assertEqual(response["Cache-Control"], "no-store")
        self.assertIn("noindex", response["X-Robots-Tag"])
        self.assertNotIn("Set-Cookie", response)

    def test_fragments_errors_and_locations_stay_local(self):
        response = self.client.get("/", HTTP_HOST="localhost", HTTP_X_JOBINDEX_FRAGMENT="search")
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "catalog/workspace.html")
        detail = self.client.get("/jobs/1/", HTTP_HOST="localhost", HTTP_X_JOBINDEX_FRAGMENT="detail")
        self.assertEqual(detail.status_code, 200)
        self.assertTemplateUsed(detail, "catalog/detail_content.html")
        for url, status in (("/?min_salary=1", 400), ("/?job=-1", 400), ("/?cursor=tampered", 400), ("/jobs/999/", 404), ("/jobs/1/?q=no-matching-word", 404)):
            response = self.client.get(url, HTTP_HOST="localhost")
            self.assertEqual(response.status_code, status)
            self.assertTrue(response.context["local_visual_fixture"])
        response = self.client.get("/locations/?q=Ottawa", HTTP_HOST="localhost")
        self.assertEqual(response.json()["suggestions"], ["Ottawa, Ontario, Canada"])
        self.assertTrue(response.json()["local_visual_fixture"])

    def test_every_mutation_is_rejected_and_accounts_have_no_routes(self):
        for method in ("post", "put", "patch", "delete"):
            self.assertEqual(getattr(self.client, method)("/", HTTP_HOST="localhost").status_code, 405)
        for url in ("/accounts/signup/", "/accounts/saved-jobs/1/save/", "/api/v1/jobs/"):
            with self.assertRaises(Resolver404):
                resolve(url, urlconf="jobindex.visual_urls")

    def test_forwarded_headers_cannot_bypass_remote_peer_boundary(self):
        factory = RequestFactory()
        boundary = LocalVisualBoundary(lambda request: HttpResponse("fixture"))
        for peer in ("192.0.2.1", "", "not-an-ip"):
            response = boundary(factory.get("/", HTTP_HOST="localhost", REMOTE_ADDR=peer, HTTP_X_FORWARDED_FOR="127.0.0.1"))
            self.assertEqual(response.status_code, 403)
        self.assertEqual(boundary(factory.get("/", HTTP_HOST="evil.invalid", REMOTE_ADDR="127.0.0.1")).status_code, 403)
        self.assertEqual(boundary(factory.get("/", HTTP_HOST="[::1]:8001", REMOTE_ADDR="::1")).status_code, 200)

    def test_production_and_wrong_profiles_fail_closed(self):
        with override_settings(JOBINDEX_ENV="production"):
            self.assertEqual(self.client.get("/", HTTP_HOST="localhost").status_code, 403)
            with self.assertRaises(CommandError):
                call_command("run_local_visual")
        with override_settings(ROOT_URLCONF="jobindex.web_urls"):
            with self.assertRaises(CommandError):
                call_command("run_local_visual")
        for value in ("production", ""):
            with patch.dict(os.environ, {"JOBINDEX_ENV": value}):
                with self.assertRaises(ImproperlyConfigured):
                    runpy.run_module("jobindex.settings_visual")
        with self.assertRaises(CommandError):
            call_command("run_local_visual", port=0)

    def test_visual_profile_requires_explicit_local_environment(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(ImproperlyConfigured):
                runpy.run_module("jobindex.settings_visual")


class VisualCompensationTests(SimpleTestCase):
    def setUp(self):
        self.row = deepcopy(fixture_rows()[2])

    def accepts(self, **parameters):
        return matches(self.row, parse_search(parameters))

    def test_office_and_salary_must_match_the_same_location(self):
        common = {"currency": "CAD", "period": "year", "min_salary": "170000"}
        self.assertFalse(self.accepts(location="Montréal", **common))
        self.assertTrue(self.accepts(location="Toronto", **common))
        self.assertFalse(self.accepts(location="Montréal", work_model="remote"))
        self.row["compensation"][1]["scope_kind"] = "posting"
        self.assertTrue(self.accepts(location="Montréal", **common))

    def test_decimal_inclusive_open_bounds_and_unknown_amounts(self):
        self.row["compensation"] = [{"scope_kind": "posting", "lower_amount": "100.01", "upper_amount": "200.02", "currency": "CAD", "period": "year", "basis": "explicit"}]
        common = {"currency": "CAD", "period": "year"}
        self.assertTrue(self.accepts(min_salary="200.02", **common))
        self.assertFalse(self.accepts(min_salary="200.03", **common))
        self.row["compensation"][0]["upper_amount"] = None
        self.assertTrue(self.accepts(min_salary="200.03", **common))
        self.row["compensation"][0]["lower_amount"] = None
        self.assertFalse(self.accepts(**common))

    def test_currency_period_prediction_are_not_silently_converted(self):
        salary = self.row["compensation"][0]
        salary.update(basis="predicted", currency="USD", period="hour", scope_kind="posting")
        self.row["compensation"] = [salary]
        self.assertFalse(self.accepts(currency="USD", period="hour"))
        self.assertTrue(self.accepts(currency="USD", period="hour", basis="predicted"))
        self.assertTrue(self.accepts(currency="USD", period="hour", basis="any"))
        self.assertFalse(self.accepts(currency="CAD", period="hour", basis="any"))
        self.assertFalse(self.accepts(currency="USD", period="year", basis="any"))

    def test_unknown_work_model_and_invalid_comparability_inputs(self):
        self.row["locations"] = []
        self.assertTrue(self.accepts(work_model="unknown"))
        self.assertFalse(self.accepts(work_model="remote"))
        for values in ({"min_salary": "100"}, {"min_salary": "200", "max_salary": "100", "currency": "CAD", "period": "year"}, {"currency": "cad"}):
            with self.assertRaises(FixtureError):
                parse_search(values)
