import io
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import connection, transaction
from django.test import TransactionTestCase

from postings.ingestion import ingest_fixture
from postings.models import IngestionRun, SourceAuthorization, SourcePosting, SourceScope
from postings.validation import NORMALIZER_VERSION, POLICY_VERSION


FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "synthetic"
T0 = datetime(2026, 12, 15, 12, tzinfo=timezone.utc)


class SyntheticStatusTests(TransactionTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        if connection.vendor != "postgresql":
            raise RuntimeError("These integration tests require real PostgreSQL.")

    def setUp(self):
        self.scope = SourceScope.objects.create(
            scope_key="synthetic:canada-tech:v1", kind="synthetic", enabled=True,
            provider="original-fixture", tenant="local-demo",
        )

    def status(self, **options):
        output = io.StringIO()
        call_command("synthetic_status", stdout=output, **options)
        return json.loads(output.getvalue())

    def make_run(self, key, scope=None, observed_at=T0):
        return IngestionRun.objects.create(
            scope=scope or self.scope, run_key=key, input_digest="a" * 64,
            observed_at=observed_at, total_count=3,
            normalizer_version=NORMALIZER_VERSION, policy_version=POLICY_VERSION,
        )

    def ingest(self, key, filename="original-baseline.json", when=T0):
        return ingest_fixture(self.scope.scope_key, key,
                              (FIXTURES / filename).read_bytes(), observed_at=when)

    def test_empty_history_does_not_bootstrap_or_create_a_run(self):
        result = self.status(limit=1)
        self.assertEqual(result["runs"], [])
        self.assertIsNone(result["next_before_id"])
        self.assertFalse(IngestionRun.objects.exists())
        self.scope.delete()
        with self.assertRaisesMessage(CommandError, "scope_missing"):
            self.status()
        self.assertFalse(SourceScope.objects.exists())

    def test_keyset_pages_are_scope_local_and_ordered_by_id_not_source_clock(self):
        first = self.make_run("first", observed_at=T0 + timedelta(days=2))
        other_scope = SourceScope.objects.create(
            scope_key="fictional:other-scope", kind="live", provider="fictional", tenant="other",
        )
        self.make_run("private-other-scope", scope=other_scope)
        second = self.make_run("second", observed_at=T0)
        third = self.make_run("third", observed_at=T0 - timedelta(days=2))
        page = self.status(limit=2)
        self.assertEqual([row["run_id"] for row in page["runs"]], [third.pk, second.pk])
        self.assertEqual(page["next_before_id"], second.pk)
        newer = self.make_run("arrived-between-pages")
        following = self.status(limit=2, before_id=page["next_before_id"])
        self.assertEqual([row["run_id"] for row in following["runs"]], [first.pk])
        self.assertIsNone(following["next_before_id"])
        self.assertEqual([row["run_id"] for row in self.status(limit=1)["runs"]], [newer.pk])
        self.assertEqual(self.status(before_id=first.pk)["runs"], [])

    def test_exact_key_lookup_is_case_sensitive_parameterized_and_never_echoed(self):
        key = "Private' OR 1=1 --"
        expected = self.make_run(key)
        self.make_run("another-run")
        other_scope = SourceScope.objects.create(
            scope_key="synthetic:another", kind="synthetic", provider="fictional", tenant="other",
        )
        self.make_run(key, scope=other_scope)
        result = self.status(run_key=key)
        self.assertEqual([row["run_id"] for row in result["runs"]], [expected.pk])
        self.assertNotIn(key, json.dumps(result))
        with self.assertRaisesMessage(CommandError, "run_not_found"):
            self.status(run_key=key.lower())

    def test_partial_and_failed_progress_remain_visible_when_scope_is_paused(self):
        complete = self.ingest("complete")
        partial = self.ingest("invalid", "original-invalid.json", T0 + timedelta(hours=1))
        failed = self.make_run("failed-checkpoint")
        IngestionRun.objects.filter(pk=failed.pk).update(
            outcome="failed", next_index=1, accepted_count=1, created_count=1,
            finished_at=T0 + timedelta(hours=2), error_codes={"interrupted": 1},
        )
        running = self.make_run("running-checkpoint")
        IngestionRun.objects.filter(pk=running.pk).update(next_index=1, accepted_count=1, created_count=1)
        SourceScope.objects.filter(pk=self.scope.pk).update(enabled=False)
        result = self.status(limit=100)
        self.assertFalse(result["scope"]["enabled"])
        by_id = {row["run_id"]: row for row in result["runs"]}
        self.assertEqual((by_id[complete.pk]["outcome"], by_id[complete.pk]["next_index"]), ("succeeded", 3))
        self.assertEqual((by_id[partial.pk]["outcome"], by_id[partial.pk]["coverage"],
                          by_id[partial.pk]["rejected_count"]), ("partial", "partial", 3))
        self.assertEqual((by_id[failed.pk]["outcome"], by_id[failed.pk]["next_index"],
                          by_id[failed.pk]["accepted_count"]), ("failed", 1, 1))
        self.assertEqual((by_id[running.pk]["outcome"], by_id[running.pk]["next_index"]), ("running", 1))
        self.assertIsNone(by_id[running.pk]["finished_at"])
        self.scope.refresh_from_db()
        self.assertFalse(self.scope.enabled)
        running.refresh_from_db()
        self.assertEqual((running.outcome, running.next_index), ("running", 1))

    def test_read_does_not_refresh_facts_resume_work_or_leak_read_only_mode(self):
        run = self.ingest("initial")
        before = SourcePosting.objects.get(external_id="aurora-001")
        finished_at = run.finished_at
        self.status(run_key="initial")
        run.refresh_from_db()
        after = SourcePosting.objects.get(pk=before.pk)
        self.assertEqual((after.last_observed_at, after.latest_valid_run_id, after.content_revision),
                         (before.last_observed_at, before.latest_valid_run_id, before.content_revision))
        self.assertEqual((run.outcome, run.finished_at, run.next_index), ("succeeded", finished_at, 3))
        self.assertEqual(IngestionRun.objects.count(), 1)
        with connection.cursor() as cursor:
            cursor.execute("SHOW transaction_read_only")
            self.assertEqual(cursor.fetchone()[0], "off")
        refresh = self.ingest("after-inspection", when=T0 + timedelta(hours=1))
        after.refresh_from_db()
        self.assertEqual((refresh.accepted_count, refresh.created_count, refresh.changed_count), (3, 0, 0))
        self.assertEqual(after.last_observed_at, T0 + timedelta(hours=1))

    def test_private_facts_manifests_and_permission_evidence_are_not_reported(self):
        run = self.ingest("private-coordinator-run-key")
        authorization = SourceAuthorization.objects.create(
            scope=self.scope, revision=1, evidence_reference="PRIVATE-PERMISSION-EVIDENCE",
        )
        IngestionRun.objects.filter(pk=run.pk).update(
            authorization=authorization, input_digest="c" * 64,
            error_codes={"PRIVATE-BACKEND-DIAGNOSTIC": {"payload": "PRIVATE-RAW-BODY"}},
        )
        SourcePosting.objects.filter(latest_valid_run=run).update(description_text="PRIVATE-POSTING-BODY")
        output = json.dumps(self.status(run_key="private-coordinator-run-key"))
        for private in ("private-coordinator-run-key", "PRIVATE-PERMISSION-EVIDENCE",
                        "PRIVATE-BACKEND-DIAGNOSTIC", "PRIVATE-RAW-BODY", "PRIVATE-POSTING-BODY", "c" * 64):
            self.assertNotIn(private, output)

    def test_invalid_selectors_and_outer_transactions_are_refused(self):
        for options, code in (
            ({"limit": 0}, "limit"), ({"limit": 101}, "limit"), ({"limit": True}, "limit"),
            ({"before_id": 0}, "before_id"), ({"before_id": 2 ** 63}, "before_id"),
            ({"run_key": ""}, "run_key"), ({"run_key": "x" * 121}, "run_key"),
            ({"run_key": "private\x00key"}, "run_key"),
            ({"run_key": "one", "before_id": 1}, "conflicting_selection"),
        ):
            with self.subTest(options=options), self.assertRaisesMessage(CommandError, code):
                self.status(**options)
        with transaction.atomic(), self.assertRaisesMessage(CommandError, "outer_transaction_forbidden"):
            self.status()
        self.assertFalse(IngestionRun.objects.exists())

    def test_live_scope_cannot_be_inspected_through_the_fixed_synthetic_key(self):
        self.scope.delete()
        SourceScope.objects.create(
            scope_key="synthetic:canada-tech:v1", kind="live", enabled=True,
            provider="fictional-not-authorized", tenant="other",
        )
        with self.assertRaisesMessage(CommandError, "scope_not_synthetic"):
            self.status()

    def test_connection_failures_have_bounded_diagnostics_without_database_details(self):
        original_name = connection.settings_dict["NAME"]
        missing_database = "missing_status_" + uuid4().hex
        connection.close()
        connection.settings_dict["NAME"] = missing_database
        try:
            output = io.StringIO()
            with self.assertRaisesMessage(CommandError, "database_unavailable") as caught:
                call_command("synthetic_status", stdout=output)
            self.assertNotIn(missing_database, str(caught.exception))
            self.assertEqual(output.getvalue(), "")
        finally:
            connection.close()
            connection.settings_dict["NAME"] = original_name
