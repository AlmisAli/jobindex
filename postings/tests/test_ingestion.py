import copy
import io
import json
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import IntegrityError, connection, transaction
from django.test import TransactionTestCase

from postings.ingestion import ingest_fixture
from postings.models import (
    IngestionRun, Job, PostingCompensation, PostingLocation, SourceAuthorization,
    SourcePosting, SourceScope,
)
from postings.validation import MAX_BYTES, FixtureError, validate_record


FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "synthetic"
T0 = datetime(2026, 12, 10, 12, tzinfo=timezone.utc)


def fixture(name="original-baseline.json"):
    return (FIXTURES / name).read_bytes()


def records():
    return json.loads(fixture())["records"]


def payload(rows, coverage="complete"):
    return json.dumps({"schema_version": 1, "coverage": coverage, "records": rows}).encode()


class IngestionTests(TransactionTestCase):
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

    def ingest(self, key, data=None, when=T0, scope=None):
        return ingest_fixture((scope or self.scope).scope_key, key,
                              fixture() if data is None else data, observed_at=when)

    def posting(self, external_id="aurora-001"):
        return SourcePosting.objects.get(scope=self.scope, external_id=external_id)

    def test_baseline_preserves_source_facts_and_geographic_evidence(self):
        run = self.ingest("baseline")
        self.assertEqual((run.outcome, run.next_index, run.accepted_count, run.created_count),
                         ("succeeded", 3, 3, 3))
        self.assertEqual(Job.objects.count(), 3)
        posting = self.posting()
        self.assertEqual(posting.geographic_eligibility, "eligible")
        self.assertEqual(posting.source_seniority_text, "Intermediate or equivalent experience")
        self.assertEqual(posting.locations.count(), 2)
        salary = posting.compensation.get(location__location_key="ca-ottawa")
        self.assertEqual(salary.lower_amount, Decimal("95000.00"))
        self.assertEqual(salary.currency, "CAD")
        self.assertEqual(salary.basis, "explicit")
        self.assertEqual(posting.compensation.get(location__location_key="us-boston").basis, "predicted")
        evidence = posting.classification_evidence["geography"]
        self.assertEqual(evidence["reason"], "explicit_canadian_location")
        self.assertIn("locations[0].country_code", evidence["references"])
        self.assertEqual(self.posting("cedar-remote").geographic_eligibility, "eligible")
        self.assertEqual(self.posting("drift-unknown").geographic_eligibility, "unknown")
        self.assertIsNone(run.authorization_id)
        self.assertFalse(SourceAuthorization.objects.exists())

    def test_role_replacement_clears_old_labels_and_retains_conflicting_evidence(self):
        row = records()[0]
        row["title"] = "Senior Product Manager"
        row["source_seniority_text"] = None
        self.ingest("product-role", payload([row]))
        original = self.posting()
        self.assertEqual((original.technology_inclusion, original.seniority), ("included", "senior"))

        row["title"] = "Accountant"
        row["source_seniority_text"] = "Junior"
        self.ingest("corporate-role", payload([row]), T0 + timedelta(hours=1))
        corporate = self.posting()
        self.assertEqual((corporate.technology_inclusion, corporate.seniority), ("excluded", "junior"))

        row["title"] = "Engineer"
        row.pop("source_seniority_text")
        self.ingest("uncertain-role", payload([row]), T0 + timedelta(hours=2))
        uncertain = self.posting()
        self.assertEqual((uncertain.technology_inclusion, uncertain.seniority), ("unknown", "unknown"))

        row["title"] = "Senior Technical Program Manager"
        row["source_seniority_text"] = "Junior"
        self.ingest("conflicting-level", payload([row]), T0 + timedelta(hours=3))
        current = self.posting()
        self.assertEqual((current.technology_inclusion, current.seniority), ("included", "unknown"))
        self.assertEqual(set(current.classification_evidence["seniority"]["references"]),
                         {"title", "source_seniority_text"})
        self.assertEqual((current.pk, current.job_id, current.first_observed_at),
                         (original.pk, original.job_id, T0))
        self.assertEqual(current.content_revision, 4)

    def test_scoped_opaque_identity_and_similar_titles_never_merge(self):
        row = records()[0]
        other = SourceScope.objects.create(scope_key="synthetic:other", kind="synthetic", enabled=True,
                                           provider="original-fixture", tenant="other-demo")
        self.ingest("first", payload([row]))
        first = self.posting()
        self.ingest("same-key", payload([row]), scope=other)
        duplicate_title = copy.deepcopy(row)
        duplicate_title["external_id"] = "AURORA-001"
        self.ingest("case-sensitive", payload([duplicate_title]))
        self.assertEqual(SourcePosting.objects.count(), 3)
        self.assertEqual(Job.objects.count(), 3)
        self.assertEqual(len(set(SourcePosting.objects.values_list("job_id", flat=True))), 3)
        self.assertEqual(self.posting().job_id, first.job_id)

    def test_replacement_removes_optional_facts_and_keeps_history_identity(self):
        first_run = self.ingest("baseline")
        old = self.posting()
        run = self.ingest("replace", fixture("original-replacement.json"), T0 + timedelta(hours=1))
        new = self.posting()
        self.assertEqual((new.pk, new.job_id, new.first_observed_at), (old.pk, old.job_id, T0))
        self.assertEqual(new.content_revision, 2)
        self.assertEqual(new.last_content_changed_at, run.observed_at)
        self.assertEqual(new.latest_valid_run_id, run.pk)
        self.assertEqual(new.latest_applied_run_id, run.pk)
        self.assertEqual(list(new.locations.values_list("location_key", flat=True)), ["ca-ottawa"])
        self.assertFalse(new.compensation.exists())
        self.assertIsNone(new.source_url)
        self.assertIsNone(new.sponsorship_text)
        self.assertIsNone(new.work_authorization_text)
        self.assertIsNone(new.source_published_at)
        self.assertTrue(IngestionRun.objects.filter(pk=first_run.pk).exists())
        self.assertEqual((run.changed_count, run.created_count, run.coverage, run.outcome), (1, 0, "partial", "partial"))
        self.assertEqual(self.posting("cedar-remote").source_state, "open")

    def test_same_content_updates_observation_and_source_clock_without_revision(self):
        row = records()[0]
        self.ingest("first", payload([row]))
        before = self.posting()
        location_ids = list(before.locations.values_list("pk", flat=True))
        row["source_updated_at"] = "2026-12-05T00:00:00Z"
        run = self.ingest("refresh", payload([row]), T0 + timedelta(hours=1))
        after = self.posting()
        self.assertEqual(after.content_digest, before.content_digest)
        self.assertEqual(after.content_revision, 1)
        self.assertEqual(after.last_content_changed_at, T0)
        self.assertEqual(after.last_observed_at, run.observed_at)
        self.assertEqual(after.latest_valid_run_id, run.pk)
        self.assertEqual(after.source_updated_at, datetime(2026, 12, 5, tzinfo=timezone.utc))
        self.assertEqual(list(after.locations.values_list("pk", flat=True)), location_ids)
        self.assertEqual((run.accepted_count, run.changed_count, run.created_count), (1, 0, 0))

    def test_removed_or_narrowed_geography_replaces_prior_eligible_decision(self):
        row = records()[0]
        self.ingest("canadian-location", payload([row]))
        original = self.posting()
        for key in ("locations", "compensation", "geography"):
            row.pop(key, None)
        self.ingest("removed-location", payload([row]), T0 + timedelta(hours=1))
        current = self.posting()
        self.assertEqual(current.geographic_eligibility, "unknown")
        self.assertFalse(current.locations.exists())
        self.assertFalse(current.compensation.exists())
        self.assertEqual((current.pk, current.job_id, current.first_observed_at),
                         (original.pk, original.job_id, T0))
        row["locations"] = [{
            "location_key": "remote", "original_text": "Remote employment countries below",
            "work_model": "remote",
        }]
        row["geography"] = {"eligible_countries": ["CA"]}
        self.ingest("canada-remote", payload([row]), T0 + timedelta(hours=2))
        self.assertEqual(self.posting().geographic_eligibility, "eligible")
        row["geography"] = {"eligible_countries": ["US"]}
        self.ingest("us-only", payload([row]), T0 + timedelta(hours=3))
        current = self.posting()
        self.assertEqual((current.geographic_eligibility, current.content_revision), ("ineligible", 4))
        self.assertEqual(current.geography["eligible_countries"], ["US"])

    def test_older_policy_is_reclassified_without_claiming_changed_source_content(self):
        self.ingest("baseline")
        original = self.posting()
        SourcePosting.objects.filter(pk=original.pk).update(
            policy_version="synthetic-geography-v0", geographic_eligibility="ineligible",
            technology_inclusion="excluded", seniority="senior",
            classification_evidence={"geography": {"policy": "synthetic-geography-v0"}},
        )
        run = self.ingest("current-policy", when=T0 + timedelta(hours=1))
        current = self.posting()
        self.assertEqual(current.geographic_eligibility, "eligible")
        self.assertEqual(current.policy_version, run.policy_version)
        self.assertEqual((current.technology_inclusion, current.seniority), ("included", "mid"))
        self.assertEqual(current.classified_at, run.observed_at)
        self.assertEqual((current.content_revision, current.content_digest, current.last_content_changed_at),
                         (original.content_revision, original.content_digest, original.last_content_changed_at))
        self.assertEqual((run.changed_count, run.created_count), (0, 0))

    def test_invalid_complete_marks_only_validation_and_summary_does_not(self):
        good = self.ingest("baseline")
        before = self.posting()
        run = self.ingest("invalid", fixture("original-invalid.json"), T0 + timedelta(hours=1))
        after = self.posting()
        self.assertEqual((run.rejected_count, run.accepted_count, run.next_index), (3, 0, 3))
        self.assertEqual((run.outcome, run.coverage), ("partial", "partial"))
        self.assertEqual(after.validation_state, "invalid")
        self.assertEqual(after.latest_applied_run_id, run.pk)
        self.assertEqual(after.latest_valid_run_id, good.pk)
        self.assertEqual(after.last_observed_at, T0)
        self.assertEqual((after.title, after.content_digest, after.content_revision),
                         (before.title, before.content_digest, before.content_revision))
        self.assertEqual((after.locations.count(), after.compensation.count()), (2, 2))
        cedar = self.posting("cedar-remote")
        self.assertEqual((cedar.validation_state, cedar.latest_applied_run_id), ("valid", good.pk))
        self.assertFalse(SourcePosting.objects.filter(external_id="never-created").exists())
        recovered = self.ingest("valid-again", fixture(), T0 + timedelta(hours=2))
        after = self.posting()
        self.assertEqual(after.validation_state, "valid")
        self.assertEqual(after.content_revision, 1)
        self.assertEqual(after.latest_valid_run_id, recovered.pk)
        self.assertEqual(after.geographic_eligibility, "eligible")

    def test_terminal_replay_is_unchanged_and_mismatch_is_refused(self):
        run = self.ingest("one")
        run_values = IngestionRun.objects.values().get(pk=run.pk)
        posting_values = list(SourcePosting.objects.order_by("pk").values())
        replay = ingest_fixture(self.scope.scope_key, "one", fixture())
        self.assertEqual(replay.pk, run.pk)
        self.assertEqual(IngestionRun.objects.values().get(pk=run.pk), run_values)
        self.assertEqual(list(SourcePosting.objects.order_by("pk").values()), posting_values)
        for data, when in ((fixture() + b" ", T0), (fixture(), T0 + timedelta(seconds=1))):
            with self.subTest(when=when, size=len(data)), self.assertRaisesMessage(CommandError, "run_mismatch"):
                self.ingest("one", data, when)
        IngestionRun.objects.filter(pk=run.pk).update(policy_version="unsupported")
        with self.assertRaisesMessage(CommandError, "run_mismatch"):
            self.ingest("one")

    def test_partial_terminal_replay_does_not_repeat_rejection(self):
        data = fixture("original-invalid.json")
        run = self.ingest("invalid", data)
        replay = self.ingest("invalid", data)
        self.assertEqual((replay.pk, replay.rejected_count, replay.finished_at), (run.pk, 3, run.finished_at))
        self.assertEqual(replay.error_codes, run.error_codes)

    def test_interrupted_second_record_rolls_back_job_and_checkpoint_then_resumes(self):
        rows = records()[:2]
        data = payload(rows)
        save = PostingLocation.save

        def fail_second(location, *args, **kwargs):
            if location.posting.external_id == "cedar-remote":
                raise RuntimeError("private backend diagnostic and fixture data")
            return save(location, *args, **kwargs)

        with patch.object(PostingLocation, "save", new=fail_second):
            with self.assertRaisesMessage(CommandError, "interrupted") as caught:
                self.ingest("resume", data)
        self.assertNotIn("private backend", str(caught.exception))
        failed = IngestionRun.objects.get(run_key="resume")
        self.assertEqual((failed.outcome, failed.next_index, failed.accepted_count, failed.created_count),
                         ("failed", 1, 1, 1))
        self.assertEqual((failed.rejected_count, failed.error_codes), (0, {"interrupted": 1}))
        self.assertEqual((Job.objects.count(), SourcePosting.objects.count()), (1, 1))
        first = self.posting()
        resumed = ingest_fixture(self.scope.scope_key, "resume", data)
        self.assertEqual((resumed.pk, resumed.outcome, resumed.next_index, resumed.created_count),
                         (failed.pk, "succeeded", 2, 2))
        self.assertEqual((Job.objects.count(), SourcePosting.objects.count()), (2, 2))
        self.assertEqual((self.posting().pk, self.posting().latest_valid_run_id), (first.pk, failed.pk))

    def test_replacement_write_failure_keeps_entire_last_valid_record(self):
        good = self.ingest("baseline")
        before = self.posting()
        locations = list(before.locations.order_by("pk").values())
        compensation = list(before.compensation.order_by("pk").values())
        with patch.object(PostingLocation, "save", side_effect=RuntimeError("private SQL")):
            with self.assertRaises(CommandError):
                self.ingest("broken-replace", fixture("original-replacement.json"), T0 + timedelta(hours=1))
        after = self.posting()
        self.assertEqual((after.title, after.content_revision, after.latest_applied_run_id),
                         (before.title, 1, good.pk))
        self.assertEqual(list(after.locations.order_by("pk").values()), locations)
        self.assertEqual(list(after.compensation.order_by("pk").values()), compensation)
        failed = IngestionRun.objects.get(run_key="broken-replace")
        self.assertEqual((failed.next_index, failed.changed_count, failed.rejected_count), (0, 0, 0))

    def test_old_failed_resume_cannot_reverse_newer_invalid_or_valid_state(self):
        rows = records()[:2]
        data = payload(rows)
        save = PostingLocation.save

        def fail_second(location, *args, **kwargs):
            if location.posting.external_id == "cedar-remote":
                raise RuntimeError("interruption")
            return save(location, *args, **kwargs)

        with patch.object(PostingLocation, "save", new=fail_second), self.assertRaises(CommandError):
            self.ingest("old-failed", data)
        newer = copy.deepcopy(rows[1])
        newer["title"] = "Newer fictional title"
        self.ingest("newer", payload([newer]))
        invalid = copy.deepcopy(newer)
        invalid["application_url"] = "https://not-fictional.example/apply"
        invalid_run = self.ingest("new-invalid", payload([invalid]))
        resumed = self.ingest("old-failed", data)
        current = self.posting("cedar-remote")
        self.assertEqual((resumed.accepted_count, resumed.stale_count, resumed.created_count), (1, 1, 1))
        self.assertEqual(current.title, newer["title"])
        self.assertEqual(current.validation_state, "invalid")
        self.assertEqual(current.latest_applied_run_id, invalid_run.pk)
        self.assertEqual(current.last_observed_at, T0)

    def test_same_time_later_run_wins_and_older_observation_cannot_invalidate(self):
        row = records()[0]
        self.ingest("first", payload([row]))
        row["title"] = "Later run at the same coordinator time"
        latest = self.ingest("second", payload([row]))
        old = copy.deepcopy(row)
        old["application_url"] = "not-a-url"
        stale = self.ingest("stale-invalid", payload([old]), T0 - timedelta(seconds=1))
        current = self.posting()
        self.assertEqual((stale.stale_count, stale.rejected_count), (1, 0))
        self.assertEqual((current.title, current.validation_state, current.latest_applied_run_id),
                         (row["title"], "valid", latest.pk))

    def test_explicit_close_reopen_and_omission(self):
        row = records()[0]
        self.ingest("open", payload([row]))
        identity = (self.posting().pk, self.posting().job_id)
        self.ingest("omitted", payload([]), T0 + timedelta(hours=1))
        self.assertEqual(self.posting().source_state, "open")
        row["source_state"] = "closed"
        self.ingest("closed", payload([row]), T0 + timedelta(hours=2))
        self.assertEqual(self.posting().source_state, "closed")
        row["source_state"] = "open"
        self.ingest("reopen", payload([row]), T0 + timedelta(hours=3))
        current = self.posting()
        self.assertEqual((current.pk, current.job_id), identity)
        self.assertEqual((current.source_state, current.content_revision), ("open", 3))

    def test_geographic_boundaries_preserve_statements_and_ignore_work_authorization(self):
        cases = [
            ([{"country_code": "CA", "work_model": "hybrid"}], {}, "eligible"),
            ([{"country_code": "CA"}], {"eligible_countries": ["US"]}, "unknown"),
            ([{"country_code": "CA"}], {"excluded_countries": ["CA"]}, "unknown"),
            ([{"work_model": "remote"}], {"eligible_countries": ["CA"], "excluded_countries": ["CA"]}, "unknown"),
            ([{"work_model": "remote"}], {"worldwide": True, "eligible_countries": ["US"]}, "ineligible"),
            ([{"work_model": "remote"}], {"worldwide": True, "excluded_countries": ["CA"]}, "ineligible"),
            ([{"work_model": "remote"}], {"worldwide": True}, "eligible"),
            ([{"work_model": "remote"}], {"eligible_countries": ["CA"]}, "eligible"),
            ([{"work_model": "onsite"}], {"eligible_countries": ["CA"]}, "unknown"),
            ([{"work_model": "remote"}], {}, "unknown"),
            ([{"country_code": "US"}], {}, "unknown"),
            ([{"country_code": "US"}], {"eligible_countries": ["US"]}, "ineligible"),
            ([{"original_text": "Toronto, Canada"}], {}, "unknown"),
        ]
        for index, (locations, geography, expected) in enumerate(cases):
            row = records()[0]
            row["external_id"] = f"geo-{index}"
            row["locations"] = [{"location_key": str(n), "original_text": "Original fictional statement", **loc}
                                for n, loc in enumerate(locations)]
            row["compensation"] = []
            row["geography"] = geography
            row["work_authorization_text"] = "Canadian work authorization required; not a location claim."
            row["sponsorship_text"] = "No sponsorship available."
            self.ingest(f"geo-{index}", payload([row]))
            current = self.posting(row["external_id"])
            with self.subTest(index=index):
                self.assertEqual(current.geographic_eligibility, expected)
                self.assertEqual(current.work_authorization_text, row["work_authorization_text"])
                self.assertEqual(current.locations.first().original_text, row["locations"][0]["original_text"])

    def test_invalid_rows_are_rejected_while_valid_rows_commit(self):
        valid = records()[0]
        invalid_rows = []
        for index, update in enumerate((
            {"external_id": 123}, {"title": ""}, {"record_kind": "summary"},
            {"publication_allowed": True}, {"geographic_eligibility": "eligible"},
            {"application_url": "https://user:secret@fiction.invalid/apply"},
            {"application_url": "https://fiction.invalid\\@other.invalid/apply"},
            {"application_url": "https://fiction.invalid/\napply"},
            {"application_url": "https://fiction.invalid/\u0085apply"},
            {"source_published_at": "2026-12-01T00:00:00"},
            {"locations": [{"location_key": "x", "original_text": "Canada", "country_code": "Canada"}]},
        )):
            row = copy.deepcopy(valid)
            row["external_id"] = f"bad-{index}"
            row.update(update)
            invalid_rows.append(row)
        run = self.ingest("mixed", payload([valid, *invalid_rows]))
        self.assertEqual((run.accepted_count, run.rejected_count, run.outcome), (1, len(invalid_rows), "partial"))
        self.assertEqual((SourcePosting.objects.count(), Job.objects.count()), (1, 1))

    def test_salary_precision_and_same_record_location_validation(self):
        invalid = [True, -1, "NaN", "Infinity", "12.345", "1.000", "1000000000000.00"]
        for value in invalid:
            row = records()[0]
            row["compensation"] = [{"scope_kind": "posting", "lower_amount": value, "basis": "explicit"}]
            with self.subTest(value=value), self.assertRaises(FixtureError):
                validate_record(row)
        row = records()[0]
        for salary in (
            {"scope_kind": "location", "location_key": "missing", "lower_amount": 1, "basis": "explicit"},
            {"scope_kind": "posting", "location_key": "ca-ottawa", "lower_amount": 1, "basis": "explicit"},
            {"scope_kind": "posting", "lower_amount": 2, "upper_amount": 1, "basis": "explicit"},
            {"scope_kind": "posting", "basis": "explicit"},
        ):
            row["compensation"] = [salary]
            with self.subTest(salary=salary), self.assertRaises(FixtureError):
                validate_record(row)
        row["compensation"] = [{"scope_kind": "unknown", "lower_amount": "0.01", "basis": "predicted"}]
        self.ingest("small-exact", payload([row]))
        self.assertEqual(self.posting().compensation.get().lower_amount, Decimal("0.01"))
        row["application_url"] = "https://AURORA-TEAPOT.INVALID:0443/apply"
        row["compensation"] = [{"scope_kind": "posting", "lower_amount": 48.25, "basis": "explicit"}]
        self.ingest("numeric-exact", payload([row]), T0 + timedelta(hours=1))
        self.assertEqual(self.posting().compensation.get().lower_amount, Decimal("48.25"))

    def test_database_salary_and_location_constraints(self):
        self.ingest("baseline")
        first, other = self.posting(), self.posting("cedar-remote")
        for fields in (
            {"scope_kind": "posting", "lower_amount": -1},
            {"scope_kind": "posting", "lower_amount": 2, "upper_amount": 1},
            {"scope_kind": "posting"},
            {"scope_kind": "location", "lower_amount": 1},
            {"scope_kind": "location", "lower_amount": 1, "location": other.locations.first()},
            {"scope_kind": "posting", "lower_amount": 1, "location": first.locations.first()},
        ):
            with self.subTest(fields=fields), self.assertRaises(IntegrityError), transaction.atomic():
                PostingCompensation.objects.create(posting=first, basis="explicit", **fields)
        with self.assertRaises(IntegrityError), transaction.atomic():
            PostingLocation.objects.create(posting=first, location_key="ca-ottawa", original_text="duplicate")
        with self.assertRaises(IntegrityError), transaction.atomic():
            SourcePosting.objects.filter(pk=first.pk).update(content_revision=0)

    def test_disabled_live_and_absent_sources_are_refused_even_with_approval(self):
        self.scope.enabled = False
        self.scope.save(update_fields=("enabled",))
        with self.assertRaises(CommandError):
            self.ingest("paused")
        live = SourceScope.objects.create(scope_key="live:denied", kind="live", enabled=True,
                                          provider="fiction", tenant="denied")
        SourceAuthorization.objects.create(scope=live, revision=1, status="approved")
        with self.assertRaises(CommandError):
            self.ingest("live", scope=live)
        with self.assertRaises(CommandError):
            ingest_fixture("missing", "missing", fixture(), T0)
        self.assertFalse(IngestionRun.objects.exists())
        self.assertFalse(Job.objects.exists())

    def test_operator_pause_between_records_keeps_committed_checkpoint(self):
        save = PostingLocation.save
        paused = False

        def pause_after_first(location, *args, **kwargs):
            nonlocal paused
            result = save(location, *args, **kwargs)
            if not paused:
                SourceScope.objects.filter(pk=self.scope.pk).update(enabled=False)
                paused = True
            return result

        with patch.object(PostingLocation, "save", new=pause_after_first), self.assertRaises(CommandError):
            self.ingest("pause")
        run = IngestionRun.objects.get(run_key="pause")
        self.assertEqual((run.outcome, run.next_index, run.created_count), ("failed", 1, 1))
        self.assertEqual(SourcePosting.objects.count(), 1)
        self.scope.enabled = True
        self.scope.save(update_fields=("enabled",))
        resumed = self.ingest("pause")
        self.assertEqual((resumed.outcome, resumed.created_count), ("succeeded", 3))

    def test_scope_lock_refuses_competing_session_without_creating_run(self):
        competing = connection.copy(alias="synthetic_competitor")
        try:
            with competing.cursor() as cursor:
                cursor.execute("SELECT pg_advisory_lock(%s)", [self.scope.pk])
            with self.assertRaisesMessage(CommandError, "scope_busy"):
                self.ingest("busy")
            self.assertFalse(IngestionRun.objects.exists())
        finally:
            competing.close()
        self.assertEqual(self.ingest("after-unlock").outcome, "succeeded")

    def test_command_reports_only_bounded_run_summary(self):
        output = io.StringIO()
        call_command("ingest_synthetic", "original-baseline.json", run_key="command",
                     observed_at=T0.isoformat(), stdout=output)
        summary = json.loads(output.getvalue())
        self.assertEqual((summary["outcome"], summary["created_count"]), ("succeeded", 3))
        self.assertNotIn("Aurora", output.getvalue())
        self.assertEqual(set(summary), {"run_id", "outcome", "coverage", "total_count", "next_index",
                                        "accepted_count", "created_count", "changed_count", "rejected_count", "stale_count"})

    def test_invalid_envelopes_create_no_runs(self):
        bad_payloads = [
            b"\xff", b"{}", b'{"schema_version":1,"schema_version":1,"coverage":"complete","records":[]}',
            b'{"schema_version":1,"coverage":"complete","records":[NaN]}',
            b'{"schema_version":1,"coverage":"complete","records":[Infinity]}',
            b" " * (MAX_BYTES + 1), payload([{}] * 101),
            b'{"schema_version":true,"coverage":"complete","records":[]}',
            payload([{"a": {"b": {"c": {"d": {"e": {"f": 1}}}}}}]),
        ]
        for index, data in enumerate(bad_payloads):
            with self.subTest(index=index), self.assertRaises(CommandError):
                self.ingest(f"bad-envelope-{index}", data)
        self.assertFalse(IngestionRun.objects.exists())
        self.assertFalse(Job.objects.exists())

    def test_record_collection_limits_and_duplicate_location_keys(self):
        row = records()[0]
        row["locations"] = [row["locations"][0]] * 21
        with self.assertRaises(FixtureError):
            validate_record(row)
        row = records()[0]
        row["locations"] = [row["locations"][0]] * 2
        with self.assertRaises(FixtureError):
            validate_record(row)
        row = records()[0]
        row["compensation"] = [row["compensation"][0]] * 21
        with self.assertRaises(FixtureError):
            validate_record(row)

    def test_running_checkpoint_after_abrupt_exit_resumes_without_repeating_first_record(self):
        save = PostingLocation.save

        def fail_second(location, *args, **kwargs):
            if location.posting.external_id == "cedar-remote":
                raise RuntimeError("simulate interrupted write")
            return save(location, *args, **kwargs)

        with patch.object(PostingLocation, "save", new=fail_second), self.assertRaises(CommandError):
            self.ingest("abrupt-exit")
        checkpoint = IngestionRun.objects.get(run_key="abrupt-exit")
        IngestionRun.objects.filter(pk=checkpoint.pk).update(outcome="running", finished_at=None)
        first = self.posting()
        resumed = ingest_fixture(self.scope.scope_key, "abrupt-exit", fixture())
        self.assertEqual((resumed.pk, resumed.outcome, resumed.accepted_count, resumed.created_count),
                         (checkpoint.pk, "succeeded", 3, 3))
        self.assertEqual(self.posting().content_revision, first.content_revision)
        self.assertEqual((Job.objects.count(), SourcePosting.objects.count()), (3, 3))

    def test_non_postgresql_outer_transaction_and_naive_coordinator_time_are_refused(self):
        with patch.object(connection, "vendor", "sqlite"), self.assertRaisesMessage(CommandError, "postgresql_required"):
            self.ingest("wrong-backend")
        with transaction.atomic(), self.assertRaisesMessage(CommandError, "outer_transaction_forbidden"):
            self.ingest("outer")
        with self.assertRaisesMessage(CommandError, "observed_at"):
            self.ingest("naive", when=datetime(2026, 12, 10))
        self.assertFalse(IngestionRun.objects.exists())
