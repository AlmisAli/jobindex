import io
import json
from datetime import datetime, timedelta, timezone

from django.apps import apps
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import OperationalError, connection, transaction
from django.test import TransactionTestCase

from postings.ingestion import ingest_fixture
from postings.models import IngestionRun, SourcePosting, SourceScope
from postings.validation import NORMALIZER_VERSION, POLICY_VERSION


T0 = datetime(2026, 12, 15, 12, tzinfo=timezone.utc)
SCOPE_KEY = "synthetic:canada-tech:v1"


def record(external_id, **changes):
    """Original invented records, never copied from a real vacancy."""
    result = {
        "record_kind": "complete",
        "external_id": external_id,
        "employer_name": "Imaginary Lantern Laboratory",
        "title": "Software Developer",
        "description_text": "Original fictional demonstration, not a real vacancy.",
        "content_kind": "full_description",
        "application_url": f"https://lantern.invalid/jobs/{external_id}",
        "application_link_kind": "employer",
        "source_url": f"https://catalog.invalid/jobs/{external_id}",
        "locations": [{"location_key": "ca", "original_text": "Remote within Canada",
                       "work_model": "remote"}],
        "geography": {"eligible_countries": ["CA"]},
        "source_state": "open",
    }
    result.update(changes)
    return result


class SyntheticSearchTests(TransactionTestCase):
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

    def ingest(self, key, records, *, scope=None, when=T0):
        payload = json.dumps({"schema_version": 1, "coverage": "complete", "records": records}).encode("utf-8")
        return ingest_fixture((scope or self.scope).scope_key, key, payload, observed_at=when)

    def search(self, query="quasar", **options):
        output = io.StringIO()
        call_command("synthetic_search", query, stdout=output, **options)
        return json.loads(output.getvalue())

    def ids(self, query="quasar", **options):
        return [row["external_id"] for row in self.search(query, **options)["results"]]

    def assert_refused(self, code, query="quasar", **options):
        output = io.StringIO()
        with self.assertRaises(CommandError) as caught:
            call_command("synthetic_search", query, stdout=output, **options)
        self.assertEqual(str(caught.exception), f"Synthetic search refused: {code}.")
        self.assertEqual(output.getvalue(), "")

    def make_run(self, key, *, scope=None, observed_at=T0, outcome="succeeded"):
        return IngestionRun.objects.create(
            scope=scope or self.scope, run_key=key, input_digest="a" * 64,
            observed_at=observed_at, outcome=outcome,
            normalizer_version=NORMALIZER_VERSION, policy_version=POLICY_VERSION,
        )

    def test_equal_single_term_occurrences_rank_title_then_employer_then_description(self):
        # One occurrence per document controls frequency independently of field weight.
        self.ingest("weights", [
            record("description", description_text="quasar"),
            record("employer", employer_name="quasar"),
            record("title", title="Software Developer, Quasar"),
        ])
        result = self.search("quasar")
        self.assertEqual([row["external_id"] for row in result["results"]],
                         ["title", "employer", "description"])
        ranks = [row["rank"] for row in result["results"]]
        self.assertTrue(all(isinstance(rank, float) and rank > 0 for rank in ranks))
        self.assertGreater(ranks[0], ranks[1])
        self.assertGreater(ranks[1], ranks[2])

    def test_simple_lexemes_are_case_insensitive_and_and_not_stemmed_or_prefixed(self):
        self.ingest("lexemes", [
            record("both", description_text="Nebula elsewhere QUASAR running"),
            record("one", description_text="quasar"),
            record("other", description_text="nebula"),
        ])
        for query in ("QUASAR nebula", "quasar, nebula!", '"quasar nebula"'):
            with self.subTest(query=query):
                self.assertEqual(self.ids(query), ["both"])
        self.assertEqual(self.ids("running"), ["both"])
        for query in ("run", "quas", "!!! ... ()"):
            with self.subTest(query=query):
                result = self.search(query)
                self.assertEqual(result["results"], [])
                self.assertFalse(result["has_more"])

    def test_web_operators_and_sql_like_input_are_literal_terms_not_instructions(self):
        self.ingest("literal", [
            record("both", description_text="quasar nebula"),
            record("literal-or", description_text="quasar or nebula"),
            record("single", description_text="quasar"),
        ])
        self.assertEqual(self.ids("quasar OR nebula"), ["literal-or"])
        self.assertEqual(set(self.ids("quasar -nebula")), {"both", "literal-or"})
        query = "quasar'; SELECT private_column FROM imaginary_secret; --"
        result = self.search(query)
        self.assertEqual(result["results"], [])
        self.assertNotIn(query, json.dumps(result))
        self.assertEqual(set(self.ids("quasar")), {"both", "literal-or", "single"})

    def test_ties_use_posting_id_and_has_more_requires_a_matching_sentinel(self):
        records = [record(f"tie-{index:02}", description_text="quasar") for index in range(21)]
        self.ingest("ties", records)
        expected = list(SourcePosting.objects.order_by("pk").values_list("external_id", flat=True))
        for limit in (1, 20, 21, 100):
            with self.subTest(limit=limit):
                result = self.search(limit=limit)
                self.assertEqual([row["external_id"] for row in result["results"]], expected[:limit])
                self.assertEqual(result["has_more"], limit < len(expected))
        self.assertEqual(len({row["rank"] for row in self.search(limit=100)["results"]}), 1)

    def test_fixed_scope_and_singleton_job_checks_include_nonmatching_other_scopes(self):
        self.ingest("local", [record(name, description_text="quasar")
                              for name in ("safe", "cross-scope", "same-scope", "local-shadow")])
        other = SourceScope.objects.create(
            scope_key="synthetic:other-original", kind="synthetic", enabled=True,
            provider="original-fixture", tenant="local-demo",
        )
        self.ingest("other", [record("foreign-match", description_text="quasar"),
                              record("foreign-shadow", source_state="closed")], scope=other)
        postings = {row.external_id: row for row in SourcePosting.objects.all()}
        SourcePosting.objects.filter(pk=postings["foreign-shadow"].pk).update(job=postings["cross-scope"].job)
        SourcePosting.objects.filter(pk=postings["local-shadow"].pk).update(
            job=postings["same-scope"].job, description_text="no matching term", source_state="closed",
        )
        self.assertEqual(self.ids(), ["safe"])

    def test_only_current_valid_open_geographically_and_technologically_eligible_facts_match(self):
        changes = {
            "closed": {"source_state": "closed"},
            "unknown-state": {"source_state": "unknown"},
            "invalid": {"validation_state": "invalid"},
            "unknown-geography": {"geographic_eligibility": "unknown"},
            "ineligible-geography": {"geographic_eligibility": "ineligible"},
            "unknown-role": {"technology_inclusion": "unknown"},
            "excluded-role": {"technology_inclusion": "excluded"},
            "old-policy": {"policy_version": "fictional-old-policy"},
        }
        self.ingest("eligibility", [record(name, description_text="quasar")
                                    for name in ["eligible", *changes]])
        for external_id, fields in changes.items():
            SourcePosting.objects.filter(external_id=external_id).update(**fields)
        self.assertEqual(self.ids(limit=1), ["eligible"])
        self.assertFalse(self.search(limit=1)["has_more"])

    def test_observations_require_matching_successful_scope_local_nonfuture_runs(self):
        names = ("good", "partial", "failed", "wrong-clock", "wrong-scope", "future")
        self.ingest("observations", [record(name, description_text="quasar") for name in names])
        other = SourceScope.objects.create(
            scope_key="synthetic:unrelated-observations", kind="synthetic", enabled=True,
            provider="original-fixture", tenant="local-demo",
        )
        future = datetime.now(timezone.utc) + timedelta(days=2)
        runs = {
            "partial": self.make_run("partial", outcome="partial"),
            "failed": self.make_run("failed", outcome="failed"),
            "wrong-clock": self.make_run("wrong-clock", observed_at=T0 + timedelta(seconds=1)),
            "wrong-scope": self.make_run("wrong-scope", scope=other),
            "future": self.make_run("future", observed_at=future),
        }
        for external_id, run in runs.items():
            fields = {"latest_valid_run": run}
            if external_id == "future":
                fields["last_observed_at"] = future
            SourcePosting.objects.filter(external_id=external_id).update(**fields)
        self.assertEqual(set(self.ids()), {"good", "partial"})
        for outcome in ("running", "cancelled"):
            with self.subTest(outcome=outcome):
                IngestionRun.objects.filter(pk=runs["failed"].pk).update(outcome=outcome)
                self.assertEqual(set(self.ids()), {"good", "partial"})

    def test_later_ingestion_replaces_searchable_content_and_invalid_or_closed_state_hides_it(self):
        original = record("changing", description_text="quasar")
        self.ingest("initial", [original])
        self.assertEqual(self.ids(), ["changing"])
        replacement = record("changing", description_text="nebula")
        self.ingest("replacement", [replacement], when=T0 + timedelta(hours=1))
        self.assertEqual(self.ids(), [])
        self.assertEqual(self.ids("nebula"), ["changing"])
        invalid = dict(replacement, application_url="not an absolute URL")
        self.ingest("invalid", [invalid], when=T0 + timedelta(hours=2))
        self.assertEqual(self.ids("nebula"), [])
        self.ingest("recovered", [replacement], when=T0 + timedelta(hours=3))
        self.assertEqual(self.ids("nebula"), ["changing"])
        self.ingest("closed", [dict(replacement, source_state="closed")], when=T0 + timedelta(hours=4))
        self.assertEqual(self.ids("nebula"), [])

    def test_paused_missing_or_nonoriginal_scope_is_refused_without_bootstrapping(self):
        SourceScope.objects.filter(pk=self.scope.pk).update(enabled=False)
        self.assert_refused("scope_paused")
        SourceScope.objects.filter(pk=self.scope.pk).update(enabled=True)
        for changes in ({"kind": "live"}, {"provider": "not-original"},
                        {"tenant": "not-local-demo"}, {"region": "CA"}):
            with self.subTest(changes=changes):
                self.scope.delete()
                identity = {
                    "scope_key": SCOPE_KEY, "kind": "synthetic", "enabled": True,
                    "provider": "original-fixture", "tenant": "local-demo", "region": None,
                }
                self.scope = SourceScope.objects.create(**(identity | changes))
                self.assert_refused("scope_not_original")
        self.scope.delete()
        self.assert_refused("scope_missing")
        self.assertFalse(SourceScope.objects.exists())
        self.assertFalse(IngestionRun.objects.exists())

    def test_output_is_minimal_and_search_is_read_only_with_transaction_settings_restored(self):
        self.ingest("PRIVATE-RUN-KEY", [record("visible", description_text="quasar PRIVATE-DESCRIPTION")])
        models = list(apps.get_app_config("postings").get_models())
        before = {model._meta.label: list(model.objects.order_by("pk").values()) for model in models}
        observed_modes = []
        with connection.cursor() as cursor:
            cursor.execute("SHOW transaction_isolation")
            isolation_before = cursor.fetchone()[0]

        def observe(execute, sql, params, many, context):
            result = execute(sql, params, many, context)
            if connection.in_atomic_block and sql.lstrip().upper().startswith("SELECT"):
                # A driver cursor avoids recursively invoking this execute wrapper.
                with connection.connection.cursor() as cursor:
                    cursor.execute("SHOW transaction_isolation")
                    isolation = cursor.fetchone()[0]
                    cursor.execute("SHOW transaction_read_only")
                    read_only = cursor.fetchone()[0]
                    observed_modes.append((isolation, read_only))
            return result

        with connection.execute_wrapper(observe):
            result = self.search()
        self.assertIn(("repeatable read", "on"), observed_modes)
        self.assertEqual({model._meta.label: list(model.objects.order_by("pk").values()) for model in models}, before)
        self.assertEqual(set(result), {"synthetic", "scope_key", "snapshot_at", "results", "has_more"})
        self.assertIs(result["synthetic"], True)
        self.assertEqual(result["scope_key"], SCOPE_KEY)
        self.assertIsNotNone(datetime.fromisoformat(result["snapshot_at"]).utcoffset())
        row = result["results"][0]
        self.assertEqual(set(row), {"posting_id", "external_id", "title", "employer_name", "content_kind", "seniority", "rank"})
        self.assertNotIn("PRIVATE-", json.dumps(result))
        with connection.cursor() as cursor:
            cursor.execute("SHOW transaction_read_only")
            self.assertEqual(cursor.fetchone()[0], "off")
            cursor.execute("SHOW transaction_isolation")
            self.assertEqual(cursor.fetchone()[0], isolation_before)
        self.assertTrue(connection.get_autocommit())
        self.ingest("after-search", [record("after", description_text="quasar")], when=T0 + timedelta(hours=1))
        self.assertEqual(set(self.ids()), {"visible", "after"})

    def test_bounded_inputs_and_outer_transactions_are_refused_without_output(self):
        for query in ("", " \t\n", "x" * 257, "private\x00query", "\ud800"):
            with self.subTest(query=repr(query)):
                self.assert_refused("query", query)
        for limit in (0, 101, True, 1.5, "1.5"):
            with self.subTest(limit=limit):
                self.assert_refused("limit", limit=limit)
        self.assertEqual(self.search("é" * 256, limit=100)["results"], [])
        with transaction.atomic():
            self.assert_refused("outer_transaction_forbidden")
        self.assertFalse(IngestionRun.objects.exists())

    def test_database_errors_are_bounded_without_query_details_or_partial_output(self):
        self.ingest("before-error", [record("safe", description_text="quasar")])

        def unavailable(execute, sql, params, many, context):
            raise OperationalError("PRIVATE-DATABASE-DETAILS password=not-a-real-secret")

        with connection.execute_wrapper(unavailable):
            self.assert_refused("database_unavailable")
        self.assertTrue(connection.get_autocommit())
        self.assertEqual(self.ids(), ["safe"])
