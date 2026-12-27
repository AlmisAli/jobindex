"""Fictional future-live evaluator rows, not actual source approval or retrieval."""
import copy
from dataclasses import FrozenInstanceError
from datetime import datetime, timedelta, timezone

from django.db import connection
from django.test import TestCase

from postings.models import IngestionRun, Job, SourceAuthorization, SourcePosting, SourceScope
from postings.publication import CORE_FIELDS, PUBLIC_FIELDS, evaluate_publication
from postings.validation import POLICY_VERSION


T0 = datetime(2026, 12, 12, 12, tzinfo=timezone.utc)


class PublicationTests(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        if connection.vendor != "postgresql":
            raise RuntimeError("These integration tests require real PostgreSQL.")

    def setUp(self):
        self.scope = SourceScope.objects.create(
            scope_key="fictional:quartz:ca", kind="live", enabled=True,
            provider="fictional-quartz", tenant="imaginary-workshop", region="ca",
        )
        self.authorization = SourceAuthorization.objects.create(
            scope=self.scope, revision=1, status="approved",
            reviewed_method="fictional-policy-review",
            evidence_reference="fictional-only:review-not-real-approval",
            approver_role="fictional-reviewer",
            decision_at=T0 - timedelta(hours=1), valid_until=T0 + timedelta(days=1),
            resource_scope={
                "scope_key": self.scope.scope_key,
                "application_hosts": ["apply.quartz.invalid"],
                "source_hosts": ["roles.quartz.invalid"],
            },
            permitted_actions=["store", "normalize", "display", "index", "api"],
            permitted_fields=sorted(PUBLIC_FIELDS), attribution={"mode": "none"},
            retention={"publication": {
                "version": "publication-v1", "max_age_seconds": 3600,
                "open_state": "explicit", "content_kinds": ["full_description", "snippet"],
                "removal_policy_reference": "fictional-only:withdraw-explicitly",
            }},
        )
        self.run = IngestionRun.objects.create(
            scope=self.scope, run_key="fictional-observation", input_digest="a" * 64,
            observed_at=T0, outcome="succeeded", coverage="complete",
            normalizer_version="fictional-normalizer", policy_version=POLICY_VERSION,
            authorization=self.authorization,
        )
        self.posting = self.make_posting(self.scope, self.run)

    def make_posting(self, scope, run):
        return SourcePosting.objects.create(
            scope=scope, external_id="quartz-original-001", job=Job.objects.create(),
            employer_name="Imaginary Quartz Workshop", title="Embedded Software Engineer",
            description_text="Build imaginary sensor firmware in a fictional workshop.",
            content_kind="full_description", application_url="https://apply.quartz.invalid/jobs/001",
            application_link_kind="employer", source_url="https://roles.quartz.invalid/jobs/001",
            geographic_eligibility="eligible", technology_inclusion="included",
            seniority="unknown", policy_version=POLICY_VERSION, classified_at=T0,
            source_state="open", validation_state="valid", first_observed_at=T0,
            last_observed_at=T0, last_content_changed_at=T0, content_digest="b" * 64,
            latest_valid_run=run, latest_applied_run=run,
        )

    def evaluate(self, **kwargs):
        options = {"operation": "display", "fields": CORE_FIELDS, "now": T0}
        options.update(kwargs)
        return evaluate_publication(self.posting.pk, **options)

    def deny(self, code, **kwargs):
        result = self.evaluate(**kwargs)
        self.assertFalse(result.eligible)
        self.assertIn(code, result.reasons)
        self.assertEqual(len(result.reasons), len(set(result.reasons)))
        return result

    def revise(self, **changes):
        self.authorization.pk = None
        self.authorization.revision += 1
        for name, value in changes.items():
            setattr(self.authorization, name, value)
        self.authorization.save()
        return self.authorization

    def review(self, **changes):
        authorization = self.revise(**changes)
        self.run.authorization = authorization
        self.run.save(update_fields=["authorization"])
        return authorization

    def test_complete_policy_all_operations_unknown_seniority_and_frozen_result(self):
        for operation in ("display", "index", "api"):
            result = self.evaluate(operation=operation, fields=PUBLIC_FIELDS)
            self.assertTrue(result.eligible, result.reasons)
            self.assertEqual(result.reasons, ())
            self.assertEqual(result.authorization_id, self.authorization.pk)
            self.assertEqual(result.fields, PUBLIC_FIELDS)
            self.assertEqual(result.evaluated_at, T0)
            self.assertEqual((result.attribution.mode, result.attribution.text), ("none", None))
            with self.assertRaises(FrozenInstanceError):
                result.eligible = False
            with self.assertRaises(FrozenInstanceError):
                result.attribution.mode = "source_link"
        self.run.outcome = "partial"
        self.run.save(update_fields=["outcome"])
        self.assertTrue(self.evaluate().eligible)

    def test_reloads_latest_revision_and_never_falls_back(self):
        self.assertTrue(self.evaluate().eligible)
        for status in ("revoked", "suspended", "unverified", "in_review", "rejected"):
            with self.subTest(status=status):
                latest = self.revise(status=status)
                result = self.deny("authorization_not_approved")
                self.assertEqual(result.authorization_id, latest.pk)
                self.assertIn("run_authorization_mismatch", result.reasons)
        self.revise(status="approved", reviewed_method="")
        self.deny("authorization_incomplete")
        self.revise(reviewed_method="fictional-review", decision_at=T0 + timedelta(seconds=1))
        self.deny("authorization_decision_invalid")
        self.revise(decision_at=T0 - timedelta(minutes=1), valid_until=T0)
        self.deny("authorization_expired")
        self.revise(valid_until=None)
        self.deny("authorization_expired")

    def test_scope_and_posting_registry_changes_are_seen_without_cached_instances(self):
        self.assertTrue(self.evaluate().eligible)
        SourceScope.objects.filter(pk=self.scope.pk).update(enabled=False)
        self.deny("scope_paused")
        SourceScope.objects.filter(pk=self.scope.pk).update(enabled=True)
        for field, value, reason in (
            ("validation_state", "invalid", "posting_invalid"),
            ("source_state", "closed", "source_not_open"),
            ("source_state", "unknown", "source_not_open"),
            ("geographic_eligibility", "unknown", "geography_not_eligible"),
            ("geographic_eligibility", "ineligible", "geography_not_eligible"),
            ("technology_inclusion", "unknown", "technology_not_included"),
            ("technology_inclusion", "excluded", "technology_not_included"),
            ("policy_version", "obsolete-fictional-policy", "classification_policy_outdated"),
        ):
            with self.subTest(field=field, value=value):
                original = getattr(self.posting, field)
                SourcePosting.objects.filter(pk=self.posting.pk).update(**{field: value})
                self.deny(reason)
                SourcePosting.objects.filter(pk=self.posting.pk).update(**{field: original})
        self.assertTrue(self.evaluate().eligible)

    def test_synthetic_scope_is_denied_even_with_complete_fictional_review(self):
        scope = SourceScope.objects.create(
            scope_key="synthetic:quartz:ca", kind="synthetic", enabled=True,
            provider="fictional-quartz", tenant="imaginary-workshop", region="ca",
        )
        resource = {**self.authorization.resource_scope, "scope_key": scope.scope_key}
        authorization = self.revise(scope=scope, resource_scope=resource)
        run = IngestionRun.objects.create(
            scope=scope, run_key="synthetic-observation", input_digest="c" * 64,
            observed_at=T0, outcome="succeeded", coverage="complete",
            normalizer_version="fictional-normalizer", policy_version=POLICY_VERSION,
            authorization=authorization,
        )
        posting = self.make_posting(scope, run)
        result = evaluate_publication(
            posting.pk, operation="display", fields=CORE_FIELDS, now=T0,
        )
        self.assertFalse(result.eligible)
        self.assertEqual(result.reasons, ("scope_not_live",))

    def test_requested_fields_and_actions_are_explicit_not_inferred(self):
        self.deny("unsupported_operation", operation="retrieve")
        self.deny("unsupported_operation", operation=None)
        for fields in ([], "title", ["title", {}], CORE_FIELDS | {"classification_evidence"},
                       CORE_FIELDS | {"latest_valid_run"}, CORE_FIELDS | {"arbitrary"}):
            with self.subTest(fields=fields):
                self.deny("invalid_fields", fields=fields)
        for field in CORE_FIELDS:
            with self.subTest(core=field):
                self.deny("missing_core_fields", fields=CORE_FIELDS - {field})
        self.deny("description_requires_content_kind", fields=CORE_FIELDS | {"description_text"})
        all_actions = list(self.authorization.permitted_actions)
        for operation, missing in (("display", "store"), ("display", "normalize"),
                                   ("api", "display"), ("api", "api"), ("index", "index")):
            with self.subTest(operation=operation, missing=missing):
                self.review(permitted_actions=[action for action in all_actions if action != missing])
                self.deny("actions_not_permitted", operation=operation)
        self.review(permitted_actions=all_actions)
        for missing in ("title", "compensation"):
            self.review(permitted_fields=sorted(PUBLIC_FIELDS - {missing}))
            self.deny("fields_not_permitted", fields=PUBLIC_FIELDS)

    def test_strict_reviewed_resource_scope_and_publication_policy(self):
        resource = self.authorization.resource_scope
        bad_resources = [None, {}, {**resource, "scope_key": "fictional:other"},
                         {**resource, "path_prefix": "/jobs"},
                         {**resource, "application_hosts": []},
                         {**resource, "source_hosts": "roles.quartz.invalid"},
                         {**resource, "application_hosts": ["*.quartz.invalid"]},
                         {**resource, "application_hosts": ["127.0.0.1"]}]
        for bad in bad_resources:
            with self.subTest(resource=bad):
                self.review(resource_scope=bad or {})
                self.deny("resource_scope_invalid")
        self.review(resource_scope=resource)
        policy = self.authorization.retention["publication"]
        bad_policies = [None, {}, {**policy, "version": "publication-v2"},
                        {**policy, "max_age_seconds": True}, {**policy, "max_age_seconds": 0},
                        {**policy, "max_age_seconds": 1.5}, {**policy, "open_state": "inferred"},
                        {**policy, "content_kinds": []}, {**policy, "content_kinds": ["excerpt"]},
                        {**policy, "removal_policy_reference": " "},
                        {**policy, "truncate_length": 120}]
        for bad in bad_policies:
            with self.subTest(policy=bad):
                self.review(retention={"publication": bad})
                self.deny("publication_policy_invalid")
        self.review(retention={})
        self.deny("publication_policy_invalid")
        self.review(retention={"publication": policy, "separately_reviewed_metadata": "not-interpreted"})
        self.assertTrue(self.evaluate().eligible)
        self.review(retention={"publication": {**policy, "max_age_seconds": 10 ** 100}})
        self.assertTrue(self.evaluate().eligible)

    def test_freshness_exact_boundary_and_independent_approval_expiry(self):
        self.assertTrue(self.evaluate(now=T0 + timedelta(seconds=3599, microseconds=999999)).eligible)
        self.deny("observation_stale", now=T0 + timedelta(hours=1))
        self.deny("observation_in_future", now=T0 - timedelta(microseconds=1))
        self.review(valid_until=T0 + timedelta(seconds=30))
        self.assertTrue(self.evaluate(now=T0 + timedelta(seconds=29)).eligible)
        self.deny("authorization_expired", now=T0 + timedelta(seconds=30))
        self.review(decision_at=T0 + timedelta(seconds=1))
        self.deny("authorization_decision_invalid", now=T0 + timedelta(seconds=10))

    def test_run_must_bind_scope_observation_success_and_current_authorization(self):
        other_scope = SourceScope.objects.create(
            scope_key="fictional:other:ca", provider="fictional-other", tenant="imaginary-other")
        for field, value in (("scope_id", other_scope.pk), ("observed_at", T0 - timedelta(seconds=1)),
                             ("outcome", "failed"), ("outcome", "running")):
            with self.subTest(field=field, value=value):
                original = getattr(self.run, field)
                IngestionRun.objects.filter(pk=self.run.pk).update(**{field: value})
                self.deny("invalid_observation_run")
                IngestionRun.objects.filter(pk=self.run.pk).update(**{field: original})
        IngestionRun.objects.filter(pk=self.run.pk).update(authorization=None)
        self.deny("run_authorization_mismatch")
        IngestionRun.objects.filter(pk=self.run.pk).update(authorization=self.authorization)
        self.revise()
        self.deny("run_authorization_mismatch")
        IngestionRun.objects.filter(pk=self.run.pk).update(authorization=self.authorization)
        self.assertTrue(self.evaluate().eligible)

    def test_grouping_does_not_transfer_another_postings_permission(self):
        duplicate = copy.copy(self.posting)
        duplicate.pk = None
        duplicate.external_id = "quartz-original-002"
        duplicate.validation_state = "invalid"
        duplicate.save()
        self.assertTrue(self.evaluate().eligible)
        denied = evaluate_publication(
            duplicate.pk, operation="display", fields=CORE_FIELDS, now=T0,
        )
        self.assertFalse(denied.eligible)
        self.assertIn("posting_invalid", denied.reasons)

    def test_attribution_is_an_obligation_not_a_claim_of_rendering(self):
        self.review(attribution={"mode": "source_link", "text": "Fictional Quartz listing"})
        self.deny("attribution_requires_source_url")
        fields = CORE_FIELDS | {"source_url"}
        result = self.evaluate(fields=fields)
        self.assertTrue(result.eligible, result.reasons)
        self.assertEqual(result.attribution.text, "Fictional Quartz listing")
        self.review(permitted_fields=sorted(CORE_FIELDS))
        self.deny("attribution_source_not_permitted", fields=fields)
        self.review(permitted_fields=sorted(PUBLIC_FIELDS))
        for value in ({}, {"mode": "badge"}, {"mode": "none", "extra": True},
                      {"mode": "source_link", "text": " "},
                      {"mode": "source_link", "text": "<b>Fictional</b>"},
                      {"mode": "source_link", "text": "fictional\nlink"},
                      {"mode": "source_link", "text": "x" * 301}):
            with self.subTest(attribution=value):
                self.review(attribution=value)
                self.deny("attribution_unsupported", fields=fields)

    def test_application_and_requested_source_navigation_links_are_safe_and_approved(self):
        bad_urls = [
            "http://apply.quartz.invalid/jobs/001", "https://unapproved.invalid/jobs/001",
            "https://apply.quartz.invalid.evil.invalid/jobs", "https://user@apply.quartz.invalid/jobs",
            "https://apply.quartz.invalid:/jobs", "https://apply.quartz.invalid:0/jobs",
            "https://apply.quartz.invalid:65536/jobs", "https://apply.quartz.invalid:abc/jobs",
            "https://apply.quartz.invalid./jobs", "https://apply%2equartz.invalid/jobs",
            "https://apply.quartz.invalid\\@evil.invalid/jobs", "https://apply.quartz.invalid/jobs\n001",
            "https://apply.quartz.invalid/jobs 001", "https://127.0.0.1/jobs",
            "https://[::1]/jobs", "https://localhost/jobs",
        ]
        for url in bad_urls:
            with self.subTest(url=url):
                SourcePosting.objects.filter(pk=self.posting.pk).update(application_url=url)
                self.deny("application_url_unsafe")
        SourcePosting.objects.filter(pk=self.posting.pk).update(application_url=self.posting.application_url)
        for url in (None, "http://roles.quartz.invalid/jobs", "https://unapproved.invalid/jobs",
                    "https://user@roles.quartz.invalid/jobs"):
            with self.subTest(source_url=url):
                SourcePosting.objects.filter(pk=self.posting.pk).update(source_url=url)
                self.assertTrue(self.evaluate().eligible)
                self.deny("source_url_unsafe", fields=CORE_FIELDS | {"source_url"})
        self.review(attribution={"mode": "source_link", "text": "Fictional listing"})
        self.deny("source_url_unsafe")

    def test_description_kind_is_preserved_and_must_be_reviewed(self):
        fields = CORE_FIELDS | {"description_text", "content_kind"}
        SourcePosting.objects.filter(pk=self.posting.pk).update(content_kind="snippet")
        self.assertTrue(self.evaluate(fields=fields).eligible)
        policy = copy.deepcopy(self.authorization.retention)
        policy["publication"]["content_kinds"] = ["full_description"]
        self.review(retention=policy)
        self.deny("content_kind_not_permitted", fields=fields)
        self.posting.refresh_from_db()
        self.assertEqual(self.posting.content_kind, "snippet")
        self.assertEqual(self.posting.description_text,
                         "Build imaginary sensor firmware in a fictional workshop.")

    def test_missing_posting_or_authorization_never_authorizes(self):
        decision = evaluate_publication(self.posting.pk + 10000, operation="display", fields=CORE_FIELDS, now=T0)
        self.assertFalse(decision.eligible)
        self.assertEqual(decision.reasons, ("posting_not_found",))
        self.assertIsNone(decision.authorization_id)
        IngestionRun.objects.filter(pk=self.run.pk).update(authorization=None)
        self.authorization.delete()
        self.deny("authorization_missing")
