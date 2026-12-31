"""Actual publication-policy regressions for private ingestion metrics."""
import hashlib

from django.test import TransactionTestCase

from indexing.reporting import run_metrics
from notifications.test_fixtures import PublicAlertFixture
from postings.models import PostingLocation
from postings.publication import CORE_FIELDS, PUBLIC_FIELDS


class RunMetricTests(PublicAlertFixture, TransactionTestCase):
    def setUp(self):
        super().setUp()
        self.run = self.posting.latest_valid_run
        self.authorization = self.run.authorization
        PostingLocation.objects.create(posting=self.posting, location_key='ca',
            original_text='Ottawa, Ontario, Canada', city='Ottawa', region='Ontario',
            country_code='CA', work_model='hybrid')

    def revise(self, **changes):
        self.authorization.pk = None
        self.authorization.revision += 1
        for name, value in changes.items():
            setattr(self.authorization, name, value)
        self.authorization.save()
        self.run.authorization = self.authorization
        self.run.save(update_fields=['authorization'])

    def test_attribution_required_source_is_counted_without_exposing_source_content(self):
        self.revise(attribution={'mode': 'source_link', 'text': 'Original fictional source'})
        report = run_metrics(self.run)
        expected = hashlib.sha256(str(self.posting.job_id).encode('ascii')).hexdigest()
        self.assertEqual(report['indexed_job_keys'], [expected])
        self.assertEqual(len(report['duplicate_keys']), 1)
        self.assertNotIn(self.posting.application_url, str(report))
        self.assertNotIn(self.posting.employer_name, str(report))

    def test_attribution_never_overrides_missing_source_url_rights(self):
        self.revise(attribution={'mode': 'source_link', 'text': 'Original fictional source'},
            permitted_fields=sorted(PUBLIC_FIELDS - {'source_url'}))
        report = run_metrics(self.run)
        self.assertEqual(report['indexed_job_keys'], [])
        self.assertEqual(report['duplicate_keys'], [])

    def test_optional_source_url_and_location_rights_do_not_hide_core_indexed_jobs(self):
        self.revise(permitted_fields=sorted(CORE_FIELDS))
        report = run_metrics(self.run)
        expected = hashlib.sha256(str(self.posting.job_id).encode('ascii')).hexdigest()
        self.assertEqual(report['indexed_job_keys'], [expected])
        self.assertEqual(report['duplicate_keys'], [])

    def test_withdrawn_or_noncanadian_observations_are_not_reported_as_indexed(self):
        self.scope.enabled = False
        self.scope.save(update_fields=['enabled'])
        self.assertEqual(run_metrics(self.run)['indexed_job_keys'], [])
        self.scope.enabled = True
        self.scope.save(update_fields=['enabled'])
        self.posting.geographic_eligibility = 'unknown'
        self.posting.save(update_fields=['geographic_eligibility'])
        self.assertEqual(run_metrics(self.run)['indexed_job_keys'], [])

    def test_unsafe_required_attribution_link_is_never_counted(self):
        self.revise(attribution={'mode': 'source_link', 'text': 'Original fictional source'})
        self.posting.source_url = 'https://unapproved.example.invalid/job'
        self.posting.save(update_fields=['source_url'])
        report = run_metrics(self.run)
        self.assertEqual(report['indexed_job_keys'], [])
        self.assertEqual(report['duplicate_keys'], [])
