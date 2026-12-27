"""Fictional public-source fixtures shared by account and notification regressions."""
from datetime import timedelta
from django.utils import timezone
from accounts.models import User, SavedSearch


class PublicAlertFixture:
    def setUp(self):
        # Entirely fictional approved source rows, never actual network access or
        # source authorization. Exercise the real permission-filtered SQL view.
        from postings.models import SourceScope, SourceAuthorization, IngestionRun, Job, SourcePosting
        from postings.publication import PUBLIC_FIELDS
        from postings.validation import POLICY_VERSION
        now = timezone.now()
        self.user = User.objects.create_user(username="alerts@example.com",email="alerts@example.com",password="passphrase",verified_at=now,alerts_enabled=True)
        self.search = SavedSearch.objects.create(user=self.user,name="Engineering",parameters={},alerts_enabled=True)
        SavedSearch.objects.filter(pk=self.search.pk).update(created_at=now-timedelta(minutes=1))
        self.scope = SourceScope.objects.create(scope_key="fictional:notification:test",kind="live",enabled=True,provider="fictional",tenant="imaginary",region="ca")
        authorization = SourceAuthorization.objects.create(scope=self.scope,revision=1,status="approved",reviewed_method="fictional-notification-review",evidence_reference="fictional-only:not-real-approval",approver_role="fictional-reviewer",decision_at=now-timedelta(hours=1),valid_until=now+timedelta(days=1),resource_scope={"scope_key":self.scope.scope_key,"application_hosts":["apply.notification.invalid"],"source_hosts":["jobs.notification.invalid"]},permitted_actions=["store","normalize","display","index","api","notify"],permitted_fields=sorted(PUBLIC_FIELDS),attribution={"mode":"none"},retention={"publication":{"version":"publication-v1","max_age_seconds":3600,"open_state":"explicit","content_kinds":["full_description","snippet"],"removal_policy_reference":"fictional-only:withdraw"}})
        run = IngestionRun.objects.create(scope=self.scope,run_key="fictional-notification-run",input_digest="a"*64,observed_at=now,outcome="succeeded",coverage="complete",normalizer_version="fictional-test",policy_version=POLICY_VERSION,authorization=authorization)
        self.posting = SourcePosting.objects.create(scope=self.scope,external_id="fictional-job",job=Job.objects.create(created_scope=self.scope),employer_name="Imaginary Notification Workshop",title="Original Engineer",description_text="Fictional role for notification regression only.",content_kind="full_description",application_url="https://apply.notification.invalid/jobs/1",application_link_kind="employer",source_url="https://jobs.notification.invalid/jobs/1",geographic_eligibility="eligible",technology_inclusion="included",seniority="unknown",policy_version=POLICY_VERSION,classified_at=now,source_state="open",validation_state="valid",source_published_at=now-timedelta(seconds=10),first_observed_at=now-timedelta(seconds=10),last_observed_at=now,last_content_changed_at=now,content_digest="b"*64,latest_valid_run=run,latest_applied_run=run)
