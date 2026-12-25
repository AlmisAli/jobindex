"""Original future-live test metadata only; no actual permission, fetch or publication."""
import json
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from unittest.mock import patch
from uuid import uuid4

from django.db import connection, transaction
from django.test import TransactionTestCase

from postings.models import (
    IngestionRun, Job, PostingCompensation, PostingLocation, SourceAuthorization, SourcePosting, SourceScope,
)
from postings.projection import ProjectionError, project_posting
from postings.publication import CORE_FIELDS, PUBLIC_FIELDS, evaluate_publication
from postings.validation import POLICY_VERSION


T0 = datetime(2026, 12, 15, 12, 0, 0, 123456, tzinfo=timezone.utc)


def projection_fixture():
    scope = SourceScope.objects.create(
        scope_key="fictional:projection:ca", kind="live", enabled=True,
        provider="fictional-only", tenant="imaginary-projection-workshop",
    )
    authorization = SourceAuthorization.objects.create(
        scope=scope, revision=1, status="approved", reviewed_method="fictional-review-only",
        evidence_reference="PRIVATE-FICTIONAL-PERMISSION-EVIDENCE", approver_role="fictional-reviewer",
        decision_at=T0 - timedelta(hours=1), valid_until=T0 + timedelta(days=1),
        resource_scope={"scope_key": scope.scope_key, "application_hosts": ["apply.projection.invalid"],
                        "source_hosts": ["roles.projection.invalid"]},
        permitted_actions=["store", "normalize", "display", "index", "api"],
        permitted_fields=sorted(PUBLIC_FIELDS), attribution={"mode": "none"},
        retention={"publication": {
            "version": "publication-v1", "max_age_seconds": 3600, "open_state": "explicit",
            "content_kinds": ["full_description", "snippet"], "removal_policy_reference": "fictional-only",
        }},
    )
    run = IngestionRun.objects.create(
        scope=scope, authorization=authorization, run_key="PRIVATE-COORDINATOR-KEY", input_digest="a" * 64,
        observed_at=T0, outcome="succeeded", coverage="complete", normalizer_version="fictional-only",
        policy_version=POLICY_VERSION, error_codes={"PRIVATE-RUN-DIAGNOSTIC": 1},
    )
    posting = SourcePosting.objects.create(
        scope=scope, job=Job.objects.create(), external_id="PRIVATE-SOURCE-IDENTITY",
        employer_name="Imaginary Projection Workshop", title="Software Developer",
        description_text="<script>window.originalFixture=1</script> & original plain text",
        content_kind="full_description", application_url="https://apply.projection.invalid/jobs/original",
        application_link_kind="employer", source_url="https://roles.projection.invalid/jobs/original",
        source_updated_at=T0 - timedelta(minutes=1),
        geography={"eligible_countries": ["CA"], "excluded_countries": [], "worldwide": None,
                   "restriction_text": "Original Canadian opportunity", "private_extra": {"PRIVATE-GEO-EVIDENCE": 1}},
        geographic_eligibility="eligible", technology_inclusion="included", seniority="unknown",
        classification_evidence={"PRIVATE-CLASSIFICATION-EVIDENCE": 1},
        policy_version=POLICY_VERSION, classified_at=T0, source_state="open", validation_state="valid",
        first_observed_at=T0, last_observed_at=T0, last_content_changed_at=T0, content_digest="b" * 64,
        latest_valid_run=run, latest_applied_run=run,
    )
    ottawa = PostingLocation.objects.create(
        posting=posting, location_key="ottawa", original_text="Ottawa, Ontario, Canada",
        city="Ottawa", region="Ontario", country_code="CA", work_model="hybrid",
        evidence={"PRIVATE-LOCATION-EVIDENCE": 1},
    )
    boston = PostingLocation.objects.create(
        posting=posting, location_key="boston", original_text="Boston, United States",
        city="Boston", country_code="US", work_model="onsite",
    )
    PostingCompensation.objects.create(
        posting=posting, location=ottawa, scope_kind="location", scope_text="Ottawa only",
        lower_amount=Decimal("120000.10"), upper_amount=Decimal("170000.99"), currency="CAD",
        period="year", basis="explicit", evidence={"PRIVATE-COMPENSATION-EVIDENCE": 1},
    )
    PostingCompensation.objects.create(
        posting=posting, location=boston, scope_kind="location", scope_text="Boston prediction only",
        lower_amount=Decimal("80.00"), currency="USD", period="hour", basis="predicted",
    )
    return scope, authorization, run, posting


class ProjectionTests(TransactionTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        if connection.vendor != "postgresql":
            raise RuntimeError("These integration tests require real PostgreSQL.")

    def setUp(self):
        self.scope, self.authorization, self.run, self.posting = projection_fixture()

    def project(self, fields=CORE_FIELDS, operation="display", now=T0):
        return project_posting(self.posting.pk, operation=operation, fields=fields, now=now)

    def revise(self, **changes):
        self.authorization.pk = None
        self.authorization.revision += 1
        for key, value in changes.items():
            setattr(self.authorization, key, value)
        self.authorization.save()
        self.run.authorization = self.authorization
        self.run.save(update_fields=["authorization"])

    def test_only_requested_fields_and_supported_attribution_are_serialized(self):
        result = self.project()
        self.assertTrue(result.decision.eligible, result.decision.reasons)
        data = json.loads(result.payload_json)
        self.assertEqual(set(data["posting"]), CORE_FIELDS)
        self.assertEqual(data["posting"]["application_url"], "https://apply.projection.invalid/jobs/original")
        self.assertEqual(data["attribution"], {"mode": "none"})
        self.assertNotIn("window.originalFixture", result.payload_json)
        self.assertNotIn("PRIVATE-", result.payload_json)

    def test_full_projection_preserves_plain_text_precise_money_location_and_unknowns(self):
        for operation in ("display", "index", "api"):
            with self.subTest(operation=operation):
                result = self.project(PUBLIC_FIELDS, operation=operation)
                self.assertTrue(result.decision.eligible, result.decision.reasons)
                data = json.loads(result.payload_json)["posting"]
                self.assertEqual(data["description_text"], self.posting.description_text)
                self.assertEqual(data["content_kind"], "full_description")
                self.assertEqual(data["seniority"], "unknown")
                self.assertIsNone(data["source_published_at"])
                self.assertEqual(data["source_updated_at"], (T0 - timedelta(minutes=1)).isoformat())
                locations = {row["location_key"]: row for row in data["locations"]}
                self.assertEqual((locations["ottawa"]["country_code"], locations["boston"]["country_code"]), ("CA", "US"))
                amounts = {row["location_key"]: row for row in data["compensation"]}
                self.assertEqual((amounts["ottawa"]["lower_amount"], amounts["ottawa"]["upper_amount"],
                                  amounts["ottawa"]["currency"], amounts["ottawa"]["period"]),
                                 ("120000.10", "170000.99", "CAD", "year"))
                self.assertEqual((amounts["boston"]["lower_amount"], amounts["boston"]["upper_amount"],
                                  amounts["boston"]["basis"], amounts["boston"]["period"]),
                                 ("80.00", None, "predicted", "hour"))
                self.assertNotIn("PRIVATE-", result.payload_json)
                self.assertEqual(data["geography"]["eligible_countries"], ["CA"])
                self.assertIsNone(data["geography"]["worldwide"])

    def test_denied_fields_operations_and_required_description_label_return_no_payload(self):
        self.revise(permitted_fields=sorted(CORE_FIELDS), permitted_actions=["store", "normalize", "display"])
        for fields, operation, reason in (
            (CORE_FIELDS | {"description_text", "content_kind"}, "display", "fields_not_permitted"),
            (CORE_FIELDS, "api", "actions_not_permitted"),
            (CORE_FIELDS, "index", "actions_not_permitted"),
            (CORE_FIELDS | {"description_text"}, "display", "description_requires_content_kind"),
            (CORE_FIELDS | {"authorization"}, "display", "invalid_fields"),
        ):
            with self.subTest(reason=reason):
                result = self.project(fields, operation=operation)
                self.assertFalse(result.decision.eligible)
                self.assertIn(reason, result.decision.reasons)
                self.assertIsNone(result.payload_json)
        self.assertTrue(self.project().decision.eligible)

    def test_source_link_obligation_is_returned_only_with_its_permitted_requested_url(self):
        self.revise(attribution={"mode": "source_link", "text": "Original fictional source"})
        denied = self.project()
        self.assertIn("attribution_requires_source_url", denied.decision.reasons)
        self.assertIsNone(denied.payload_json)
        data = json.loads(self.project(CORE_FIELDS | {"source_url"}).payload_json)
        self.assertEqual(data["attribution"], {"mode": "source_link", "text": "Original fictional source"})
        self.assertEqual(data["posting"]["source_url"], "https://roles.projection.invalid/jobs/original")

    def test_freshness_permission_expiry_and_pause_are_rechecked_for_each_use(self):
        earlier = self.project(now=T0 + timedelta(seconds=3599))
        self.assertTrue(earlier.decision.eligible)
        stale = self.project(now=T0 + timedelta(seconds=3600))
        self.assertIn("observation_stale", stale.decision.reasons)
        self.assertIsNone(stale.payload_json)
        self.revise(valid_until=T0 + timedelta(seconds=60))
        self.assertTrue(self.project(now=T0 + timedelta(seconds=59)).decision.eligible)
        expired = self.project(now=T0 + timedelta(seconds=60))
        self.assertIn("authorization_expired", expired.decision.reasons)
        self.assertIsNone(expired.payload_json)
        SourceScope.objects.filter(pk=self.scope.pk).update(enabled=False)
        paused = self.project()
        self.assertIn("scope_paused", paused.decision.reasons)
        self.assertIsNone(paused.payload_json)

    def test_location_compensation_requires_the_location_projection_not_silent_extra_fields(self):
        result = self.project(CORE_FIELDS | {"compensation"})
        self.assertIn("compensation_requires_locations", result.decision.reasons)
        self.assertIsNone(result.payload_json)

    def test_nested_unrecognized_data_is_not_dumped_and_malformed_shapes_fail_closed(self):
        for malformed in (
            {"eligible_countries": [{"PRIVATE-NESTED-DATA": 1}]},
            {"excluded_countries": "PRIVATE-STRING-NOT-ARRAY"},
            {"worldwide": {"PRIVATE-NESTED-DATA": 1}},
            {"restriction_text": {"PRIVATE-NESTED-DATA": 1}},
        ):
            with self.subTest(malformed=malformed):
                SourcePosting.objects.filter(pk=self.posting.pk).update(geography=malformed)
                with self.assertRaises(ProjectionError) as caught:
                    self.project(CORE_FIELDS | {"geography"})
                self.assertEqual(caught.exception.code, "invalid_geography")
                self.assertNotIn("PRIVATE-", str(caught.exception))

    def test_child_limits_refuse_overflow_without_truncating_a_permitted_representation(self):
        for index in range(18):
            PostingLocation.objects.create(posting=self.posting, location_key=f"additional-{index}",
                                           original_text="Original unknown location", work_model="unknown")
        accepted = json.loads(self.project(CORE_FIELDS | {"locations"}).payload_json)
        self.assertEqual(len(accepted["posting"]["locations"]), 20)
        PostingLocation.objects.create(posting=self.posting, location_key="overflow",
                                       original_text="Original overflow location", work_model="unknown")
        with self.assertRaises(ProjectionError) as caught:
            self.project(CORE_FIELDS | {"locations"})
        self.assertEqual(caught.exception.code, "child_limit")

    def test_snapshot_cannot_mix_approved_old_decision_with_new_content_or_child_rows(self):
        writer = connection.copy(alias="projection_concurrent_writer")
        def commit_after_decision(*args, **kwargs):
            decision = evaluate_publication(*args, **kwargs)
            writer.set_autocommit(False)
            with writer.cursor() as cursor:
                cursor.execute("UPDATE postings_sourceposting SET title = 'Concurrent replacement' WHERE id = %s", [self.posting.pk])
                cursor.execute("UPDATE postings_postinglocation SET original_text = 'Concurrent location' WHERE posting_id = %s", [self.posting.pk])
                cursor.execute("""INSERT INTO postings_sourceauthorization
                    (scope_id, revision, status, reviewed_method, resource_scope, permitted_actions,
                     permitted_fields, attribution, retention, evidence_reference, approver_role, decision_at, valid_until)
                    SELECT scope_id, revision + 1, 'revoked', reviewed_method, resource_scope, permitted_actions,
                           permitted_fields, attribution, retention, evidence_reference, approver_role, decision_at, valid_until
                    FROM postings_sourceauthorization WHERE id = %s""", [self.authorization.pk])
            writer.commit()
            writer.set_autocommit(True)
            return decision
        try:
            with patch("postings.projection.evaluate_publication", side_effect=commit_after_decision):
                result = self.project(CORE_FIELDS | {"locations"})
            data = json.loads(result.payload_json)["posting"]
            self.assertEqual(data["title"], "Software Developer")
            self.assertEqual(data["locations"][0]["original_text"], "Ottawa, Ontario, Canada")
            later = self.project(CORE_FIELDS | {"locations"})
            self.assertIn("authorization_not_approved", later.decision.reasons)
            self.assertIsNone(later.payload_json)
        finally:
            writer.close()

    def test_outer_transactions_and_unavailable_databases_do_not_return_partial_payloads(self):
        with transaction.atomic(), self.assertRaises(ProjectionError) as caught:
            self.project()
        self.assertEqual(caught.exception.code, "outer_transaction_forbidden")
        original_name = connection.settings_dict["NAME"]
        connection.close()
        missing_name = "missing_projection_" + uuid4().hex
        connection.settings_dict["NAME"] = missing_name
        try:
            with self.assertRaises(ProjectionError) as caught:
                self.project()
            self.assertEqual(caught.exception.code, "database_unavailable")
            self.assertNotIn(missing_name, str(caught.exception))
        finally:
            connection.close()
            connection.settings_dict["NAME"] = original_name
