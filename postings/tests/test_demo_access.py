"""Real-PostgreSQL access regressions using only original invented records."""
import json
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from django.db import connection, transaction
from django.test import TransactionTestCase

from postings.demo_access import DemoUnavailable, demo_snapshot
from postings.ingestion import ingest_fixture
from postings.models import (
    IngestionRun, Job, PostingCompensation, PostingLocation, SourcePosting, SourceScope,
    SyntheticDemoPosting,
)
from postings.validation import NORMALIZER_VERSION, POLICY_VERSION


T0 = datetime(2026, 12, 15, 12, tzinfo=timezone.utc)
SCOPE_KEY = "synthetic:canada-tech:v1"
PUBLIC_COLUMNS = {
    "posting_id", "title", "employer_name", "description_text", "content_kind", "seniority",
    "source_seniority_text", "work_authorization_text", "sponsorship_text",
    "source_published_at", "source_updated_at", "first_observed_at", "last_observed_at", "locations", "compensation",
}
LOCATION_KEYS = {"location_key", "original_text", "city", "region", "country_code", "work_model"}
COMPENSATION_KEYS = {
    "scope_kind", "scope_text", "lower_amount", "upper_amount", "currency", "period", "basis", "location_key",
}


def record(**changes):
    row = {
        "record_kind": "complete", "external_id": "PRIVATE-SOURCE-IDENTITY",
        "employer_name": "Imaginary Lantern Laboratory", "title": "Software Developer",
        "description_text": "Original fictional experiment, not a real vacancy.",
        "content_kind": "snippet", "application_url": "https://application.invalid/private",
        "application_link_kind": "employer", "source_url": "https://source.invalid/private",
        "locations": [{"location_key": "ca", "original_text": "Remote within Canada", "work_model": "remote"}],
        "geography": {"eligible_countries": ["CA"]}, "source_state": "open",
    }
    row.update(changes)
    return row


class SyntheticDemoAccessTests(TransactionTestCase):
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
        self.ingest("initial", record())
        self.posting = SourcePosting.objects.get(scope=self.scope)

    def ingest(self, key, row, *, when=T0):
        payload = json.dumps({"schema_version": 1, "coverage": "complete", "records": [row]}).encode()
        return ingest_fixture(SCOPE_KEY, key, payload, observed_at=when)

    def rows(self):
        with demo_snapshot():
            return list(SyntheticDemoPosting.objects.order_by("pk").values())

    def assert_visible(self, visible=True):
        self.assertEqual([row["posting_id"] for row in self.rows()], [self.posting.pk] if visible else [])

    def make_run(self, key, *, scope=None, outcome="succeeded", when=T0):
        return IngestionRun.objects.create(
            scope=scope or self.scope, run_key=key, input_digest="a" * 64, outcome=outcome,
            observed_at=when, normalizer_version=NORMALIZER_VERSION, policy_version=POLICY_VERSION,
        )

    def additional_posting(self, scope):
        posting = SourcePosting.objects.get(pk=self.posting.pk)
        posting.pk = None
        posting.scope = scope
        posting.job = Job.objects.create()
        posting.latest_valid_run = self.make_run("other-run", scope=scope)
        posting.latest_applied_run = posting.latest_valid_run
        posting.save()
        return posting

    def test_fixed_original_scope_excludes_additional_synthetic_and_live_data(self):
        for kind in ("synthetic", "live"):
            other = SourceScope.objects.create(scope_key=f"{kind}:invented-other", kind=kind,
                enabled=True, provider="original-fixture", tenant="local-demo")
            self.additional_posting(other)
        self.assert_visible()
        # Scope identities are immutable after insertion. Construct bad registries
        # afresh rather than disabling their trigger to exercise the view boundary.
        identity = {"scope_key": SCOPE_KEY, "kind": "synthetic", "provider": "original-fixture",
                    "tenant": "local-demo", "region": None, "enabled": True}
        for field, value in (("scope_key", "synthetic:renamed"), ("kind", "live"),
                ("provider", "different"), ("tenant", "different"), ("region", "CA")):
            with self.subTest(field=field):
                SourcePosting.objects.filter(scope=self.scope).delete()
                IngestionRun.objects.filter(scope=self.scope).delete()
                Job.objects.filter(created_scope=self.scope).delete()
                self.scope.delete()
                self.scope = SourceScope.objects.create(**(identity | {field: value}))
                self.posting.pk = None
                self.posting.scope = self.scope
                self.posting.job = Job.objects.create()
                self.posting.latest_valid_run = self.make_run(f"identity-{field}")
                self.posting.latest_applied_run = self.posting.latest_valid_run
                self.posting.save()
                self.assert_visible(False)

    def test_current_eligibility_and_observation_provenance_are_database_enforced(self):
        baseline = SourcePosting.objects.values().get(pk=self.posting.pk)
        failed = self.make_run("failed", outcome="failed")
        wrong_clock = self.make_run("wrong-clock", when=T0 + timedelta(seconds=1))
        other = SourceScope.objects.create(scope_key="synthetic:other", kind="synthetic", enabled=True,
            provider="original-fixture", tenant="local-demo")
        wrong_scope = self.make_run("wrong-scope", scope=other)
        future_at = datetime.now(timezone.utc) + timedelta(days=2)
        future = self.make_run("future", when=future_at)
        mutations = [
            {"validation_state": "invalid"}, {"source_state": "unknown"},
            {"source_state": "closed"}, {"geographic_eligibility": "unknown"},
            {"geographic_eligibility": "ineligible"}, {"technology_inclusion": "unknown"},
            {"technology_inclusion": "excluded"}, {"policy_version": "old-policy"},
            {"latest_valid_run_id": failed.pk},
            {"latest_valid_run_id": wrong_clock.pk}, {"latest_valid_run_id": wrong_scope.pk},
            {"latest_valid_run_id": future.pk, "last_observed_at": future_at},
        ]
        for fields in mutations:
            with self.subTest(fields=fields):
                SourcePosting.objects.filter(pk=self.posting.pk).update(**fields)
                try:
                    self.assert_visible(False)
                finally:
                    SourcePosting.objects.filter(pk=self.posting.pk).update(
                        **{key: baseline[key] for key in fields})
        partial = self.make_run("partial", outcome="partial")
        SourcePosting.objects.filter(pk=self.posting.pk).update(latest_valid_run=partial)
        self.assert_visible()
        shadow = self.additional_posting(other)
        SourcePosting.objects.filter(pk=shadow.pk).update(job=self.posting.job, source_state="closed")
        self.assert_visible(False)

    def test_new_snapshots_reflect_ingestion_invalidation_closure_and_pause_then_recovery(self):
        self.assert_visible()
        for index, (row, visible) in enumerate((
            (record(application_url="not an absolute URL"), False), (record(), True),
            (record(source_state="closed"), False), (record(), True),
        ), 1):
            self.ingest(f"revision-{index}", row, when=T0 + timedelta(hours=index))
            self.assert_visible(visible)
        SourceScope.objects.filter(pk=self.scope.pk).update(enabled=False)
        self.assert_visible(False)
        SourceScope.objects.filter(pk=self.scope.pk).update(enabled=True)
        self.assert_visible()

    def test_view_exposes_only_whitelisted_data_and_exact_foreign_compensation(self):
        self.ingest("rich", record(locations=[
            {"location_key": "ca", "original_text": "Ottawa, Canada", "city": "Ottawa",
             "country_code": "CA", "work_model": "unknown", "evidence": {"PRIVATE-LOCATION": 1}},
            {"location_key": "us", "original_text": "Boston, United States", "city": "Boston",
             "country_code": "US", "work_model": "onsite"},
        ], compensation=[
            {"scope_kind": "location", "location_key": "us", "scope_text": "Boston estimate only",
             "lower_amount": "80.01", "upper_amount": "91.99", "currency": "USD", "period": "hour",
             "basis": "predicted", "evidence": {"PRIVATE-MONEY": 1}},
            {"scope_kind": "posting", "lower_amount": "123456.78", "currency": None,
             "period": None, "basis": "explicit"},
        ]), when=T0 + timedelta(hours=1))
        SourcePosting.objects.filter(pk=self.posting.pk).update(
            classification_evidence={"PRIVATE-CLASSIFICATION": 1},
            geography={"eligible_countries": ["CA"], "PRIVATE-GEOGRAPHY": 1})
        IngestionRun.objects.filter(scope=self.scope).update(error_codes={"PRIVATE-RUN": 1})
        row, = self.rows()
        self.assertEqual(set(row), PUBLIC_COLUMNS)
        with demo_snapshot(), connection.cursor() as cursor:
            cursor.execute("SELECT * FROM postings_synthetic_demo")
            self.assertEqual({column.name for column in cursor.description}, PUBLIC_COLUMNS)
        locations = {item["location_key"]: item for item in row["locations"]}
        amounts = {item["location_key"]: item for item in row["compensation"]}
        for item in locations.values():
            self.assertEqual(set(item), LOCATION_KEYS)
        for item in amounts.values():
            self.assertEqual(set(item), COMPENSATION_KEYS)
        self.assertEqual(locations["us"]["country_code"], "US")
        self.assertEqual(locations["ca"]["work_model"], "unknown")
        self.assertEqual((amounts["us"]["lower_amount"], amounts["us"]["upper_amount"],
                          amounts["us"]["currency"], amounts["us"]["period"], amounts["us"]["basis"]),
                         ("80.01", "91.99", "USD", "hour", "predicted"))
        self.assertEqual((amounts[None]["lower_amount"], amounts[None]["upper_amount"],
                          amounts[None]["currency"], amounts[None]["period"], amounts[None]["basis"]),
                         ("123456.78", None, None, None, "explicit"))
        self.assertEqual((row["content_kind"], row["seniority"]), ("snippet", "unknown"))
        self.assertIsNone(row["source_published_at"])
        serialized = json.dumps(row, default=str)
        self.assertNotIn("PRIVATE-", serialized)
        self.assertNotIn(".invalid", serialized)

    def test_view_rejects_more_than_twenty_locations_or_compensation_rows(self):
        PostingLocation.objects.bulk_create([
            PostingLocation(posting=self.posting, location_key=f"extra-{index}", original_text="Invented",
                            work_model="unknown") for index in range(19)])
        self.assert_visible()
        extra = PostingLocation.objects.create(posting=self.posting, location_key="twenty-first",
                                                original_text="Invented", work_model="unknown")
        self.assert_visible(False)
        extra.delete()
        self.assert_visible()
        PostingCompensation.objects.bulk_create([
            PostingCompensation(posting=self.posting, scope_kind="posting", lower_amount=Decimal("1.01"),
                                currency=None, period=None, basis="explicit") for _ in range(20)])
        self.assert_visible()
        extra_salary = PostingCompensation.objects.create(posting=self.posting, scope_kind="posting",
            lower_amount=Decimal("2.02"), currency=None, period=None, basis="explicit")
        self.assert_visible(False)
        extra_salary.delete()
        self.assert_visible()

    def test_snapshot_is_fresh_repeatable_read_read_only_and_restores_connection(self):
        writer = connection.copy(alias="demo_snapshot_writer")
        original_title = self.posting.title
        with connection.cursor() as cursor:
            cursor.execute("SHOW transaction_isolation")
            original_isolation = cursor.fetchone()[0]
        try:
            with demo_snapshot() as first_at:
                with connection.cursor() as cursor:
                    cursor.execute("SHOW transaction_isolation")
                    self.assertEqual(cursor.fetchone()[0], "repeatable read")
                    cursor.execute("SHOW transaction_read_only")
                    self.assertEqual(cursor.fetchone()[0], "on")
                    cursor.execute("SELECT transaction_timestamp()")
                    self.assertEqual(cursor.fetchone()[0], first_at)
                self.assertEqual(SyntheticDemoPosting.objects.get(pk=self.posting.pk).title, original_title)
                with writer.cursor() as cursor:
                    cursor.execute("UPDATE postings_sourceposting SET title = %s WHERE id = %s",
                                   ["Software Developer, Changed", self.posting.pk])
                self.assertEqual(SyntheticDemoPosting.objects.get(pk=self.posting.pk).title, original_title)
            with demo_snapshot() as next_at:
                self.assertGreater(next_at, first_at)
                self.assertEqual(SyntheticDemoPosting.objects.get(pk=self.posting.pk).title,
                                 "Software Developer, Changed")
        finally:
            writer.close()
        self.assertTrue(connection.get_autocommit())
        self.assertFalse(connection.in_atomic_block)
        with connection.cursor() as cursor:
            cursor.execute("SHOW transaction_read_only")
            self.assertEqual(cursor.fetchone()[0], "off")
            cursor.execute("SHOW transaction_isolation")
            self.assertEqual(cursor.fetchone()[0], original_isolation)
        SourcePosting.objects.filter(pk=self.posting.pk).update(title=original_title)

    def test_outer_transactions_and_database_failures_are_refused_without_diagnostics(self):
        with transaction.atomic():
            with self.assertRaises(DemoUnavailable):
                with demo_snapshot():
                    self.fail("An outer transaction must not be reused.")
        connection.set_autocommit(False)
        try:
            with self.assertRaises(DemoUnavailable):
                with demo_snapshot():
                    self.fail("A caller-owned manual transaction must not be reused.")
        finally:
            connection.rollback()
            connection.set_autocommit(True)
        with self.assertRaises(DemoUnavailable) as caught:
            with demo_snapshot(), connection.cursor() as cursor:
                cursor.execute("UPDATE postings_sourceposting SET title = %s WHERE id = %s",
                               ["Forbidden write", self.posting.pk])
        self.assertEqual(str(caught.exception), "")
        self.assertTrue(caught.exception.__suppress_context__)
        self.assertEqual(SourcePosting.objects.get(pk=self.posting.pk).title, self.posting.title)
        with self.assertRaises(DemoUnavailable) as caught:
            with demo_snapshot(), connection.cursor() as cursor:
                cursor.execute("SELECT 1 / 0")
        self.assertEqual(str(caught.exception), "")
        self.assertTrue(caught.exception.__suppress_context__)
        self.assertTrue(connection.get_autocommit())
        self.assertFalse(connection.in_atomic_block)
        self.assert_visible()
