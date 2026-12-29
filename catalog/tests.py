"""Deterministic PostgreSQL query regressions, without mocked query results."""
from decimal import Decimal
from datetime import datetime, timedelta, timezone
import time

from django.core import signing
from django.db import connection, models
from django.test import SimpleTestCase, TransactionTestCase, override_settings
from notifications.test_fixtures import PublicAlertFixture

from postings.catalog import filtered_postings, parse_search, search_page
from postings.validation import FixtureError


class QueryPosting(models.Model):
    """Isolated PG relation tests ordering and JSON predicates, not source rights."""
    posting_id = models.BigIntegerField(primary_key=True)
    job_id = models.BigIntegerField()
    title = models.CharField(max_length=300)
    employer_name = models.CharField(max_length=240)
    description_text = models.TextField(null=True)
    seniority = models.CharField(max_length=16, default="unknown")
    locations = models.JSONField(default=list)
    compensation = models.JSONField(default=list)
    index_allowed = models.BooleanField(default=True)
    first_observed_at = models.DateTimeField(null=True)

    class Meta:
        managed = False
        db_table = '"pg_temp"."catalog_query_rows"'
        app_label = "catalog"


def office(key="ca", name="Ottawa", model="hybrid"):
    return {"location_key": key, "original_text": name, "work_model": model, "country_code": "CA"}


def salary(low="100.00", high="200.00", **changes):
    result = {"scope_kind": "posting", "lower_amount": low, "upper_amount": high,
              "currency": "CAD", "period": "year", "basis": "explicit", "location_key": None}
    result.update(changes)
    return result


@override_settings(SECRET_KEY="catalog-regression-signing-key")
class CatalogQueryTests(TransactionTestCase):
    def setUp(self):
        if connection.vendor != "postgresql":
            raise RuntimeError("Catalog query tests require PostgreSQL")
        with connection.cursor() as cursor:
            cursor.execute("""CREATE TEMP TABLE catalog_query_rows (
                posting_id bigint PRIMARY KEY, job_id bigint NOT NULL,
                title varchar(300) NOT NULL, employer_name varchar(240) NOT NULL,
                description_text text, seniority varchar(16) NOT NULL,
                locations jsonb NOT NULL, compensation jsonb NOT NULL,
                index_allowed boolean NOT NULL, first_observed_at timestamptz)""")

    def tearDown(self):
        with connection.cursor() as cursor:
            cursor.execute("DROP TABLE pg_temp.catalog_query_rows")
        super().tearDown()

    def add(self, pk, *, job=None, **changes):
        values = {"job_id": job or pk, "title": "Software Developer", "employer_name": "Original Fictional Lab",
                  "description_text": "quasar experiment", "locations": [office()], "compensation": []}
        values.update(changes)
        return QueryPosting.objects.create(posting_id=pk, **values)

    def ids(self, **parameters):
        return list(filtered_postings(QueryPosting.objects.all(), parse_search(parameters)).order_by("pk").values_list("pk", flat=True))

    def page(self, parameters=None, **kwargs):
        return search_page(QueryPosting.objects.all(), parse_search(parameters or {}), **kwargs)

    def test_exact_decimal_overlap_and_open_ends_not_float_rounding(self):
        self.add(1, compensation=[salary("100.01", "200.02")])
        self.add(2, compensation=[salary(None, "100.00")])
        self.add(3, compensation=[salary("200.03", None)])
        self.add(4, compensation=[salary(None, None)])
        self.add(5, compensation=[])
        common = {"currency": "CAD", "period": "year"}
        self.assertEqual(self.ids(min_salary="200.02", max_salary="200.02", **common), [1])
        self.assertEqual(self.ids(min_salary="200.03", **common), [3])
        self.assertEqual(self.ids(max_salary="100.00", **common), [2])
        self.assertEqual(self.ids(min_salary="100.00", max_salary="100.01", **common), [1, 2])
        self.assertEqual(self.ids(**common), [1, 2, 3])

    def test_currency_period_unknown_and_prediction_require_exact_comparability(self):
        self.add(1, compensation=[salary()])
        self.add(2, compensation=[salary(currency="USD")])
        self.add(3, compensation=[salary(period="hour")])
        self.add(4, compensation=[salary(currency=None, period=None)])
        self.add(5, compensation=[salary(basis="predicted")])
        common = {"min_salary": "150", "currency": "CAD", "period": "year"}
        self.assertEqual(self.ids(**common), [1])
        self.assertEqual(self.ids(**common, basis="predicted"), [5])
        self.assertEqual(self.ids(**common, basis="any"), [1, 5])
        self.assertEqual(self.ids(min_salary="150", currency="USD", period="year"), [2])
        self.assertEqual(self.ids(min_salary="150", currency="CAD", period="hour"), [3])

    def test_salary_and_work_model_cannot_borrow_another_office(self):
        locations = [office(), office("us", "Boston", "onsite")]
        self.add(1, locations=locations, compensation=[salary(scope_kind="location", location_key="us")])
        self.add(2, locations=locations, compensation=[salary(scope_kind="location", location_key="ca")])
        self.add(3, locations=locations, compensation=[salary()])
        self.add(4, locations=locations, compensation=[salary(scope_kind="unknown")])
        common = {"min_salary": "150", "currency": "CAD", "period": "year"}
        self.assertEqual(self.ids(location="Ottawa", work_model="hybrid", **common), [2, 3])
        self.assertEqual(self.ids(location="Boston", work_model="onsite", **common), [1, 3])
        self.assertEqual(self.ids(location="Ottawa", work_model="onsite", **common), [])
        # Without office constraints, the supplied amount remains searchable.
        self.assertEqual(self.ids(**common), [1, 2, 3, 4])

    def test_all_filters_and_all_plain_search_terms_are_anded_before_paging(self):
        self.add(1, title="Senior Quasar Developer", seniority="senior", compensation=[salary()])
        self.add(2, title="Junior Quasar Developer", seniority="junior", compensation=[salary()])
        self.add(3, title="Senior Nebula Developer", description_text="nebula", seniority="senior", compensation=[salary()])
        self.add(4, title="Senior Quasar Developer", seniority="senior", compensation=[salary(currency="USD")])
        self.add(5, title="Senior Quasar Developer", seniority="senior", compensation=[salary()], index_allowed=False)
        p = {"q": "quasar developer", "location": "Ottawa", "work_model": "hybrid", "seniority": "senior", "min_salary": "150", "currency": "CAD", "period": "year"}
        self.assertEqual([row["posting_id"] for row in self.page(p)["rows"]], [1])
        self.assertEqual(self.page({**p, "q": "quasar nebula"})["rows"], [])

    def test_fresh_delivery_recheck_rejects_changed_redacted_or_withdrawn_rows(self):
        from catalog.service import CatalogUnavailable, public_snapshot, recheck_visible

        self.add(1)
        with public_snapshot():
            original = list(QueryPosting.objects.values())
        recheck_visible(QueryPosting, original)
        QueryPosting.objects.filter(pk=1).update(description_text=None)
        with self.assertRaises(CatalogUnavailable):
            recheck_visible(QueryPosting, original)
        QueryPosting.objects.filter(pk=1).update(description_text="quasar experiment")
        recheck_visible(QueryPosting, original)
        QueryPosting.objects.filter(pk=1).delete()
        with self.assertRaises(CatalogUnavailable):
            recheck_visible(QueryPosting, original)

    def test_browse_ties_forward_backward_and_new_search_resets(self):
        for pk in range(1, 46):
            self.add(pk)
        first = self.page()
        second = self.page(cursor=first["next_cursor"])
        third = self.page(cursor=second["next_cursor"])
        self.assertEqual([r["posting_id"] for r in first["rows"]], list(range(1, 21)))
        self.assertEqual([r["posting_id"] for r in second["rows"]], list(range(21, 41)))
        self.assertEqual([r["posting_id"] for r in third["rows"]], list(range(41, 46)))
        self.assertEqual(self.page(cursor=third["previous_cursor"])["rows"], second["rows"])
        back = self.page(cursor=second["previous_cursor"])
        self.assertEqual(back["rows"], first["rows"])
        self.assertFalse(back["previous_cursor"])
        self.assertFalse(third["next_cursor"])
        with self.assertRaises(FixtureError):
            self.page({"location": "Ottawa"}, cursor=first["next_cursor"])
        self.assertEqual(self.page({"location": "Ottawa"})["rows"], first["rows"])

    def test_rank_ties_and_source_groups_are_selected_before_any_cursor(self):
        for pk in range(1, 44):
            self.add(pk, **({"title": "Quasar Developer"} if pk == 1 else {}))
        # Same group's worse-ranked alternative would fall after page one if
        # representative choice incorrectly happened after cursor filtering.
        self.add(90, job=1, description_text="quasar " + "background " * 80)
        self.add(91, job=2, title="Quasar Developer", locations=[office(name="Boston")])
        # Another group's first source fails the office filter, later source wins.
        self.add(92, job=50, locations=[office(name="Boston")])
        self.add(93, job=50)
        p = {"q": "quasar", "location": "Ottawa"}
        pages = []
        page = self.page(p)
        while True:
            pages.append(page)
            if not page["next_cursor"]:
                break
            page = self.page(p, cursor=page["next_cursor"])
        rows = [row for page in pages for row in page["rows"]]
        self.assertEqual(len(rows), 44)
        self.assertEqual(len({row["job_id"] for row in rows}), 44)
        self.assertIn(93, [row["posting_id"] for row in rows])
        self.assertNotIn(90, [row["posting_id"] for row in rows])
        self.assertNotIn(91, [row["posting_id"] for row in rows])
        self.assertEqual(self.page(p, cursor=pages[1]["previous_cursor"])["rows"], pages[0]["rows"])

    def test_cursor_is_signed_expiring_context_and_state_bound(self):
        for pk in range(1, 23):
            self.add(pk)
        cursor = self.page()["next_cursor"]
        for invalid in ("garbage", cursor + "x", "x" * 2049):
            with self.subTest(invalid=invalid[:30]), self.assertRaises(FixtureError):
                self.page(cursor=invalid)
        with self.assertRaises(FixtureError):
            self.page(cursor=cursor, context="api")
        with self.assertRaises(FixtureError):
            self.page({"basis": "any"}, cursor=cursor)
        decoded = signing.loads(cursor, salt="catalog.page.v1")
        decoded["p"] = True
        malformed = signing.dumps(decoded, salt="catalog.page.v1")
        with self.assertRaises(FixtureError):
            self.page(cursor=malformed)
        # A real signed, backdated timestamp; no mock query or mock result.
        class ExpiredSigner(signing.TimestampSigner):
            def timestamp(self):
                return signing.b62_encode(int(time.time()) - 90000)
        expired = ExpiredSigner(salt="catalog.page.v1").sign_object({**decoded, "p": 20})
        with self.assertRaises(FixtureError):
            self.page(cursor=expired)
        with override_settings(SECRET_KEY="different-key", SECRET_KEY_FALLBACKS=[]), self.assertRaises(FixtureError):
            self.page(cursor=cursor)

    def test_newest_nulls_ties_backward_and_state_binding(self):
        stamp = datetime(2026, 12, 1, tzinfo=timezone.utc)
        for pk in range(1, 46):
            self.add(pk, first_observed_at=stamp if pk <= 25 else None)
        self.add(100, first_observed_at=stamp + timedelta(days=1))
        self.add(101, job=1, first_observed_at=stamp - timedelta(days=1))
        p = {"sort": "newest"}
        first = self.page(p)
        second = self.page(p, cursor=first["next_cursor"])
        third = self.page(p, cursor=second["next_cursor"])
        self.assertEqual([r["posting_id"] for r in first["rows"]], [100, *range(1, 20)])
        self.assertEqual([r["posting_id"] for r in second["rows"]], list(range(20, 40)))
        self.assertEqual([r["posting_id"] for r in third["rows"]], list(range(40, 46)))
        self.assertEqual(self.page(p, cursor=third["previous_cursor"])["rows"], second["rows"])
        self.assertEqual(self.page(p, cursor=second["previous_cursor"])["rows"], first["rows"])
        for sort in ("recommended", "title"):
            with self.assertRaises(FixtureError):
                self.page({"sort": sort}, cursor=first["next_cursor"])
        decoded = signing.loads(first["next_cursor"], salt="catalog.page.v1")
        for value in (True, 1, "2026-12-01", "2026-12-01T00:00:00", "invalid"):
            with self.subTest(value=value), self.assertRaises(FixtureError):
                self.page(p, cursor=signing.dumps({**decoded, "k": value}, salt="catalog.page.v1"))

    def test_title_sort_overrides_query_rank_and_detail_uses_same_source(self):
        from catalog.views import _matching_detail
        self.add(1, title="Zulu Quasar")
        self.add(2, title="Alpha Developer")
        self.add(3, job=1, title="Beta Quasar")
        p = parse_search({"q": "quasar", "sort": "title"})
        page = self.page(p)
        self.assertEqual([row["posting_id"] for row in page["rows"]], [2, 3])
        detail = _matching_detail(QueryPosting.objects.filter(job_id=1), p)
        self.assertEqual(detail["posting_id"], 3)
        self.assertEqual(detail["description_text"], "quasar experiment")
        QueryPosting.objects.filter(pk=3).update(index_allowed=False)
        self.assertEqual(_matching_detail(QueryPosting.objects.filter(job_id=1), p)["posting_id"], 1)

    def test_exact_total_counts_job_identity_and_count_failure_rolls_back(self):
        from catalog.service import public_snapshot
        from catalog.views import _total_count
        from unittest.mock import patch
        self.add(1)
        self.add(2, job=1)
        self.add(3, index_allowed=False)
        self.add(4, locations=[office(name="Boston")])
        with public_snapshot():
            self.assertEqual(_total_count(QueryPosting.objects.all(), parse_search({})), 2)
            self.assertEqual(_total_count(QueryPosting.objects.all(), parse_search({"location": "Ottawa"})), 1)

            def database_failure(*args, **kwargs):
                with connection.cursor() as cursor:
                    cursor.execute("SELECT 1 / 0")

            with patch("django.db.models.query.QuerySet.count", side_effect=database_failure):
                self.assertIsNone(_total_count(QueryPosting.objects.all(), parse_search({})))
            # The real statement error must not poison the surrounding snapshot.
            self.assertEqual(QueryPosting.objects.count(), 4)
            with connection.cursor() as cursor:
                cursor.execute("SHOW statement_timeout")
                self.assertNotEqual(cursor.fetchone()[0], "1500ms")

    def test_suggestions_are_bounded_distinct_literal_and_index_filtered(self):
        from catalog.views import _location_suggestions
        for pk in range(1, 13):
            self.add(pk, locations=[office(name=f"Ottawa {pk:02}")])
        self.add(20, locations=[office(name="Hidden Ottawa")], index_allowed=False)
        self.add(21, locations=[office(name="Ottawa 01")])
        values, rows = _location_suggestions(QueryPosting.objects.all(), "ottawa")
        self.assertEqual(values, [f"Ottawa {pk:02}" for pk in range(1, 9)])
        self.assertEqual(len(rows), 8)
        self.assertEqual(_location_suggestions(QueryPosting.objects.all(), "%_")[0], [])


class SearchValidationTests(SimpleTestCase):
    def test_salary_state_is_json_safe_decimal_canonical_and_default_explicit(self):
        state = parse_search({"min_salary": "000100.1", "currency": "CAD", "period": "year"})
        self.assertEqual(state["min_salary"], "100.10")
        self.assertEqual(state["basis"], "explicit")
        self.assertEqual(state["sort"], "recommended")
        self.assertNotIn("cursor", state)
        for values in ({"min_salary": "1"}, {"min_salary": "NaN"}, {"min_salary": "1e3"},
                       {"min_salary": "1.001"}, {"min_salary": "-1"}, {"min_salary": 1.2},
                       {"min_salary": Decimal("1")}, {"currency": "cad"}, {"period": "annual"},
                       {"basis": "estimated"}, {"q": "x" * 257}, {"q": "a\x00"},
                       {"sort": "popular"}, {"sort": None},
                       {"min_salary": "2", "max_salary": "1", "currency": "CAD", "period": "year"}):
            with self.subTest(values=values), self.assertRaises(FixtureError):
                parse_search(values)


class SyntheticPublicBoundaryTests(TransactionTestCase):
    def test_synthetic_fixture_never_reaches_public_browser_or_api_views(self):
        import json
        from django.test import RequestFactory
        from catalog.views import api_detail, api_search
        from postings.demo_access import demo_snapshot
        from postings.ingestion import ingest_fixture
        from postings.models import ApiPosting, PublicPosting, SourceScope, SyntheticDemoPosting
        from postings.tests.test_demo_filters import T0, record

        SourceScope.objects.create(scope_key="synthetic:canada-tech:v1", kind="synthetic",
                                   enabled=True, provider="original-fixture", tenant="local-demo")
        ingest_fixture("synthetic:canada-tech:v1", "public-boundary", json.dumps({
            "schema_version": 1, "coverage": "complete", "records": [record("boundary")],
        }).encode(), observed_at=T0)
        with demo_snapshot():
            self.assertEqual(SyntheticDemoPosting.objects.count(), 1)
        self.assertFalse(PublicPosting.objects.exists())
        self.assertFalse(ApiPosting.objects.exists())
        factory = RequestFactory()
        response = api_search(factory.get("/api/v1/jobs/"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(json.loads(response.content)["jobs"], [])
        self.assertEqual(api_detail(factory.get("/api/v1/jobs/1/"), 1).status_code, 404)
        self.assertEqual(api_search(factory.post("/api/v1/jobs/")).status_code, 405)
        self.assertEqual(api_search(factory.get("/api/v1/jobs/", {"min_salary": "10"})).status_code, 400)


class DisplayContractTests(PublicAlertFixture, TransactionTestCase):
    """Real permission views and requests; renderer interception observes context."""

    def setUp(self):
        super().setUp()
        from django.test import RequestFactory
        from postings.models import PostingLocation
        self.factory = RequestFactory()
        PostingLocation.objects.create(
            posting=self.posting, location_key="ottawa", original_text="Ottawa",
            city="Ottawa", country_code="CA", work_model="hybrid",
        )

    def request(self, path="/", parameters=None, **headers):
        request = self.factory.get(path, parameters or {}, **headers)
        request.user = self.user
        return request

    def render_context(self, view, request, *args):
        from django.http import HttpResponse
        from unittest.mock import patch
        with patch("catalog.views.render", return_value=HttpResponse()) as renderer:
            response = view(request, *args)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Cache-Control"], "no-store")
        return renderer.call_args.args[1:3]

    def revise(self, **changes):
        from postings.models import SourceAuthorization
        run = self.posting.latest_valid_run
        authorization = SourceAuthorization.objects.get(pk=run.authorization_id)
        authorization.pk = None
        authorization.revision += 1
        for key, value in changes.items():
            setattr(authorization, key, value)
        authorization.save()
        run.authorization = authorization
        run.save(update_fields=["authorization"])

    def test_fragments_use_display_permission_not_api_and_include_owner_saved_state(self):
        import json
        from accounts.models import SavedJob
        from catalog.views import api_detail, api_search, detail, search
        self.revise(permitted_actions=["store", "normalize", "display", "index"])
        saved = SavedJob.objects.create(user=self.user, job_id=self.posting.job_id)
        template, context = self.render_context(search, self.request(HTTP_X_JOBINDEX_FRAGMENT="search"))
        self.assertEqual(template, "catalog/workspace.html")
        self.assertEqual(context["total_count"], 1)
        self.assertEqual(context["selected_job"]["description_text"], self.posting.description_text)
        self.assertEqual(context["saved_job_pk"], saved.pk)
        self.assertEqual(context["postings"][0]["saved_job_pk"], saved.pk)
        template, context = self.render_context(
            detail, self.request(HTTP_X_JOBINDEX_FRAGMENT="detail"), self.posting.job_id,
        )
        self.assertEqual(template, "catalog/detail_content.html")
        self.assertEqual(context["saved_job_pk"], saved.pk)
        response = api_search(self.request("/api/v1/jobs/", HTTP_X_JOBINDEX_FRAGMENT="search"))
        self.assertEqual(json.loads(response.content)["jobs"], [])
        self.assertEqual(api_detail(self.request(), self.posting.job_id).status_code, 404)

    def test_full_search_selected_job_filter_chips_and_api_excludes_private_ids(self):
        import json
        from accounts.models import SavedJob, User
        from catalog.views import api_search, search
        other = User.objects.create_user(username="other@example.com", email="other@example.com", password="passphrase")
        SavedJob.objects.create(user=other, job_id=self.posting.job_id)
        template, context = self.render_context(
            search, self.request(parameters={"job": self.posting.job_id, "sort": "newest"}),
        )
        self.assertEqual(template, "catalog/search.html")
        self.assertFalse(context["has_filters"])
        self.assertEqual(context["filter_chips"], [])
        self.assertIsNone(context["saved_job_pk"])
        self.assertEqual(context["selected_job"]["posting_id"], self.posting.pk)
        _, context = self.render_context(
            search, self.request(parameters={"location": "Ottawa", "sort": "title"}),
        )
        self.assertTrue(context["has_filters"])
        self.assertEqual(len(context["filter_chips"]), 1)
        self.assertIn("sort=title", context["filter_chips"][0]["remove_url"])
        self.assertNotIn("location=", context["filter_chips"][0]["remove_url"])
        _, context = self.render_context(
            search, self.request(parameters={"job": self.posting.job_id, "location": "Boston"}),
        )
        self.assertIsNone(context["selected_job"])
        self.assertEqual(context["total_count"], 0)
        SavedJob.objects.create(user=self.user, job_id=self.posting.job_id)
        payload = json.loads(api_search(self.request()).content)["jobs"][0]
        self.assertNotIn("saved_job_pk", payload)
        self.assertNotIn("posting_id", payload)

    def test_location_endpoint_never_leaks_denied_or_redacted_fields(self):
        import json
        from catalog.views import locations
        from postings.publication import PUBLIC_FIELDS
        response = locations(self.request("/locations/", {"q": "ot"}))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(json.loads(response.content), {"suggestions": ["Ottawa"]})
        self.assertEqual(response["Cache-Control"], "no-store")
        self.assertEqual(json.loads(locations(self.request("/locations/", {"q": "o"})).content), {"suggestions": []})
        self.assertEqual(locations(self.request("/locations/", {"q": "o" * 129})).status_code, 400)
        self.assertEqual(locations(self.factory.post("/locations/")).status_code, 405)
        self.revise(permitted_fields=sorted(PUBLIC_FIELDS - {"locations"}))
        self.assertEqual(json.loads(locations(self.request("/locations/", {"q": "ot"})).content), {"suggestions": []})
        self.revise(permitted_fields=sorted(PUBLIC_FIELDS), permitted_actions=["store", "normalize", "index", "api"])
        self.assertEqual(json.loads(locations(self.request("/locations/", {"q": "ot"})).content), {"suggestions": []})

    def test_unindexed_direct_details_preserve_operation_separation(self):
        import json
        from catalog.views import api_detail, api_search, detail, locations, search
        self.revise(permitted_actions=["store", "normalize", "display", "api"])
        _, context = self.render_context(search, self.request())
        self.assertEqual(context["postings"], [])
        self.assertEqual(context["total_count"], 0)
        self.assertIsNone(context["selected_job"])
        _, context = self.render_context(detail, self.request(), self.posting.job_id)
        self.assertEqual(context["posting"]["job_id"], self.posting.job_id)
        self.assertEqual(api_detail(self.request(), self.posting.job_id).status_code, 200)
        self.assertEqual(json.loads(api_search(self.request()).content)["jobs"], [])
        self.assertEqual(json.loads(locations(self.request("/locations/", {"q": "ot"})).content), {"suggestions": []})
