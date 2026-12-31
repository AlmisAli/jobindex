"""Native PostgreSQL filter contracts using original invented postings only."""
import json
from datetime import datetime, timedelta, timezone

from django.db import connection
from django.test import TransactionTestCase

from postings.demo_access import demo_snapshot
from postings.catalog import filtered_postings, parse_search, search_page
from postings.ingestion import ingest_fixture
from postings.models import PostingLocation, SourcePosting, SourceScope, SyntheticDemoPosting
from postings.validation import FixtureError


T0 = datetime(2026, 12, 15, 12, tzinfo=timezone.utc)
SCOPE_KEY = "synthetic:canada-tech:v1"


def office(key="ca", **changes):
    row = {"location_key": key, "original_text": "Ottawa", "country_code": "CA", "work_model": "hybrid"}
    row.update(changes)
    return row


def record(external_id, **changes):
    row = {
        "record_kind": "complete", "external_id": external_id,
        "employer_name": "Imaginary Prism Workshop", "title": "Software Developer",
        "description_text": "Original fictional quasar experiment, not a real vacancy.",
        "content_kind": "full_description",
        "application_url": f"https://prism.invalid/jobs/{external_id}",
        "application_link_kind": "employer",
        "source_url": f"https://catalog.invalid/jobs/{external_id}",
        "locations": [office()], "geography": {"eligible_countries": ["CA"]},
        "source_state": "open",
    }
    row.update(changes)
    return row


class SyntheticDemoFilterTests(TransactionTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        if connection.vendor != "postgresql":
            raise RuntimeError("These integration tests require real PostgreSQL.")

    def setUp(self):
        self.scope = SourceScope.objects.create(
            scope_key=SCOPE_KEY, kind="synthetic", enabled=True,
            provider="original-fixture", tenant="local-demo",
        )

    def ingest(self, key, rows, *, when=T0, rejected=0):
        payload = json.dumps({
            "schema_version": 1, "coverage": "complete", "records": rows,
        }).encode("utf-8")
        result = ingest_fixture(SCOPE_KEY, key, payload, observed_at=when)
        self.assertEqual(result.rejected_count, rejected)
        return result

    def matches(self, *, query="", limit=None, **values):
        # Private IDs are only a test assertion aid, never a production query.
        identities = dict(SourcePosting.objects.values_list("pk", "external_id"))
        filters = parse_search({**values, "q": query})
        with demo_snapshot():
            queryset = filtered_postings(SyntheticDemoPosting.objects.all(), filters)
            queryset = queryset if query else queryset.order_by("pk")
            if limit is not None:
                queryset = queryset[:limit]
            return [identities[row.pk] for row in queryset]

    def test_location_and_work_model_must_match_the_same_supplied_office(self):
        self.ingest("offices", [record("two-offices", locations=[
            office(city="Ottawa", country_code="CA"),
            office("us", original_text="Boston", city="Boston", country_code="US", work_model="onsite"),
        ])])
        for values in (
            {"location": "ottawa", "work_model": "hybrid"},
            {"location": "BOSTON", "work_model": "onsite"},
            {"location": "us"}, {"work_model": "onsite"},
        ):
            with self.subTest(values=values):
                self.assertEqual(self.matches(**values), ["two-offices"])
        for values in (
            {"location": "Ottawa", "work_model": "onsite"},
            {"location": "Boston", "work_model": "hybrid"},
            {"location": "Toronto"}, {"work_model": "remote"},
        ):
            with self.subTest(values=values):
                self.assertEqual(self.matches(**values), [])

    def test_each_supplied_field_supports_literal_case_insensitive_substrings(self):
        self.ingest("fields", [
            record("original", locations=[office(original_text="North Prism Harbour")]),
            record("city", locations=[office(original_text="Office", city="Montréal")]),
            record("region", locations=[office(original_text="Office", region="Québec")]),
            record("country", locations=[office(original_text="Office", country_code="US"),
                                        office("ca-support", original_text="Office")]),
            record("nulls", locations=[office(original_text="Office", city=None, region=None, country_code=None),
                                      office("ca-support", original_text="Office")]),
        ])
        for needle, expected in (
            ("pRiSm", ["original"]), ("  MONTRÉAL  ", ["city"]),
            ("QUÉBEC", ["region"]), ("uS", ["country"]),
            ("null", []), ("Canada", []), ("Montreal", []),
            ("Quebec", []), ("QC", []), ("United States", []),
        ):
            with self.subTest(needle=needle):
                self.assertEqual(self.matches(location=needle), expected)

    def test_location_punctuation_wildcards_quotes_and_backslashes_are_not_operators(self):
        literal = 'Prism .* [a-z] %_ "quoted" \\ north (x)? + $ | east'
        self.ingest("literal", [
            record("literal", locations=[office(original_text=literal)]),
            record("ordinary", locations=[office(original_text="Prism something north east")]),
        ])
        for needle in (".*", "[a-z]", "%_", '"quoted"', "\\", "(x)?", "+", "$", "|", literal):
            with self.subTest(needle=needle):
                self.assertEqual(self.matches(location=needle), ["literal"])
        for needle in ('" ) || true || ( "', "'; SELECT anything; --"):
            with self.subTest(needle=needle):
                self.assertEqual(self.matches(location=needle), [])
        self.assertEqual(self.matches(location="Prism.*north"), [])

    def test_unknown_work_model_preserves_explicit_unknown_and_missing_locations(self):
        self.ingest("unknown", [
            record("explicit", locations=[office(work_model="unknown")]),
            record("omitted", locations=[{"location_key": "ca", "original_text": "Ottawa", "country_code": "CA"}]),
            record("missing"),
            record("known"),
            record("remote", locations=[office(work_model="remote")]),
        ])
        # Exercise absent view facts without making unknown geography eligible:
        # classify a Canadian office first, then remove only its child record.
        PostingLocation.objects.filter(posting__external_id="missing").delete()
        self.assertEqual(self.matches(work_model="unknown"), ["explicit", "omitted", "missing"])
        self.assertEqual(self.matches(location="Ottawa", work_model="unknown"), ["explicit", "omitted"])
        self.assertEqual(self.matches(location="  ", work_model="unknown"), ["explicit", "omitted", "missing"])
        self.assertEqual(self.matches(work_model="hybrid"), ["known"])
        self.assertEqual(self.matches(work_model="remote"), ["remote"])
        self.assertEqual(self.matches(work_model="onsite"), [])
        self.assertEqual(self.matches(), ["explicit", "omitted", "missing", "known", "remote"])

    def test_seniority_is_an_exact_policy_label_not_a_grade_range(self):
        labels = ("intern", "entry_level", "junior", "mid", "senior", "staff",
                  "principal", "lead", "manager", "director", "executive")
        source_labels = ("Intern", "Entry-level", "Junior", "Intermediate", "Senior", "Staff",
                         "Principal", "Lead", "Manager", "Director", "Executive")
        self.ingest("levels", [
            *(record(label, source_seniority_text=source) for label, source in zip(labels, source_labels)),
            record("missing"), record("conflict", title="Senior Software Developer", source_seniority_text="Junior"),
            record("management", title="Software Engineering Manager"),
            record("senior-management", title="Senior Software Engineering Manager"),
        ])
        for label in labels:
            expected = [label]
            if label == "manager":
                expected.append("management")
            if label == "senior":
                expected.append("senior-management")
            with self.subTest(label=label):
                self.assertEqual(self.matches(seniority=label), expected)
        self.assertEqual(self.matches(seniority="unknown"), ["missing", "conflict"])

    def test_filters_and_plain_search_apply_before_the_twenty_one_row_sentinel(self):
        matching = [record(f"match-{index:02}", source_seniority_text="Senior") for index in range(22)]
        self.ingest("limit", [
            # Higher-ranked but nonmatching offices must not consume the limit.
            *(record(f"wrong-office-{index:02}", title="Senior Software Developer, Quasar",
                     locations=[office(original_text="Boston", country_code="US", work_model="onsite"),
                                office("ca-support", original_text="Canadian remote", work_model="remote")])
              for index in range(22)),
            record("wrong-level", source_seniority_text="Junior"),
            record("wrong-text", source_seniority_text="Senior", description_text="nebula"),
            *matching,
        ])
        values = {"location": "Ottawa", "work_model": "hybrid", "seniority": "senior"}
        expected = [row["external_id"] for row in matching]
        self.assertEqual(self.matches(query="quasar", limit=21, **values), expected[:21])
        self.assertEqual(self.matches(query="quasar", **values), expected)
        self.assertEqual(self.matches(query="quasar nebula", **values), [])

    def test_filtered_results_retain_plain_search_rank_order(self):
        self.ingest("ranks", [
            record("description", source_seniority_text="Senior", description_text="quasar"),
            record("employer", source_seniority_text="Senior", employer_name="Quasar", description_text="fictional"),
            record("title", title="Senior Software Developer, Quasar", description_text="fictional"),
        ])
        self.assertEqual(self.matches(query="quasar", location="Ottawa", work_model="hybrid", seniority="senior"),
                         ["title", "employer", "description"])

    def test_current_view_eligibility_and_updated_location_and_level_facts_are_preserved(self):
        original = record("changing", source_seniority_text="Senior")
        self.ingest("initial", [original, record("hidden", source_seniority_text="Senior")])
        SourcePosting.objects.filter(external_id="hidden").update(geographic_eligibility="ineligible")
        values = {"location": "Ottawa", "work_model": "hybrid", "seniority": "senior"}
        self.assertEqual(self.matches(query="quasar", limit=21, **values), ["changing"])
        replacement = record("changing", source_seniority_text="Junior", locations=[
            office(original_text="Boston", country_code="US", work_model="onsite"),
            office("ca-support", original_text="Canadian remote", work_model="remote"),
        ])
        self.ingest("replacement", [replacement], when=T0 + timedelta(hours=1))
        self.assertEqual(self.matches(**values), [])
        revised = {"location": "Boston", "work_model": "onsite", "seniority": "junior"}
        self.assertEqual(self.matches(query="quasar", **revised), ["changing"])
        for index, changes in enumerate((
            {"application_url": "not an absolute URL"}, {}, {"source_state": "closed"}, {},
        ), 2):
            with self.subTest(changes=changes):
                self.ingest(f"revision-{index}", [dict(replacement, **changes)],
                            when=T0 + timedelta(hours=index), rejected=int("application_url" in changes))
                self.assertEqual(self.matches(**revised), [] if changes else ["changing"])
        SourceScope.objects.filter(pk=self.scope.pk).update(enabled=False)
        self.assertEqual(self.matches(**revised), [])

    def test_filter_input_bounds_are_enforced_before_whitespace_normalization(self):
        self.ingest("bounds", [record("bounded", locations=[office(original_text="x" * 128)])])
        self.assertEqual(self.matches(location="x" * 128), ["bounded"])
        self.assertEqual(self.matches(location=" " * 128), ["bounded"])
        for values in (
            {"location": "x" * 129}, {"location": " " * 129},
            {"location": "Ottawa\x00"}, {"location": "\ud800"}, {"location": None},
            {"work_model": "REMOTE"}, {"work_model": " remote "}, {"work_model": "any"},
            {"seniority": "entry"}, {"seniority": "Senior"}, {"seniority": " junior "},
            {"work_model": 'unknown") || true'}, {"seniority": None},
        ):
            with self.subTest(values=values), self.assertRaises(FixtureError):
                self.matches(**values)

    def test_demo_newest_sort_uses_first_observation_and_signed_backward_pages(self):
        rows = [record(f"original-{index:02}") for index in range(24)]
        self.ingest("initial-pages", rows)
        self.ingest("new-observation", [*rows, record("newest")], when=T0 + timedelta(hours=1))
        p = parse_search({"sort": "newest"})
        with demo_snapshot():
            first = search_page(SyntheticDemoPosting.objects.all(), p, context="demo")
            second = search_page(SyntheticDemoPosting.objects.all(), p, cursor=first["next_cursor"], context="demo")
            back = search_page(SyntheticDemoPosting.objects.all(), p, cursor=second["previous_cursor"], context="demo")
        newest = SourcePosting.objects.get(external_id="newest")
        self.assertEqual(first["rows"][0]["posting_id"], newest.pk)
        self.assertEqual(first["rows"][0]["first_observed_at"], T0 + timedelta(hours=1))
        self.assertEqual(len(first["rows"]), 20)
        self.assertEqual(len(second["rows"]), 5)
        self.assertEqual(back["rows"], first["rows"])
        self.assertIn("sort=newest", first["query_string"])
        with demo_snapshot(), self.assertRaises(FixtureError):
            search_page(SyntheticDemoPosting.objects.all(), p, cursor=first["next_cursor"], context="display")
