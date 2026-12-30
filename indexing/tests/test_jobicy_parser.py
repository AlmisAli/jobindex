"""Original fictional listings; no third-party job text or response fixture."""
import copy
import json
from datetime import datetime, timezone
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase

from indexing.parsers import parse
from indexing.security import url_validator
from postings.validation import FixtureError, geographic_decision, validate_record
from .fixtures import CONFIG


JOB = {
    'id': 987654321,
    'url': 'https://jobicy.com/jobs/987654321-fictional-orbit-cartographer',
    'companyName': 'Imaginary Orbit Cooperative',
    'jobTitle': 'Fictional Observatory Software Engineer',
    'jobDescription': '<p>Build imaginary &lt;star maps&gt; &amp; safe tools.</p><script>hidden()</script><style>hidden</style><p>Invent observatories.</p>',
    'jobGeo': 'Canada',
    'jobLevel': 'Fictional senior level',
    'pubDate': '2026-12-29T14:35:12+00:00',
    'expiryDate': None,
}


def feed(rows=None, **changes):
    rows = [copy.deepcopy(JOB)] if rows is None else rows
    result = {'success': True, 'statusCode': 200, 'jobs': rows,
              'jobCount': len(rows), 'hasMore': False, 'nextCursor': None}
    result.update(changes)
    return json.dumps(result).encode()


class JobicyParserTests(SimpleTestCase):
    def facts(self, row, *, hosts=None):
        envelope = parse('jobicy', feed([row]), CONFIG)
        auth = SimpleNamespace(resource_scope=hosts or {
            'application_hosts': ['jobicy.com'], 'source_hosts': ['jobicy.com']})
        return validate_record(envelope['records'][0], url_validator=url_validator(auth))

    def test_row_employers_supplied_aggregator_links_and_plain_text(self):
        second = dict(JOB, id=987654322, companyName='Invented Comet Laboratory',
                      url='https://jobicy.com/jobs/987654322-fictional-comet-builder')
        envelope = parse('jobicy', feed([JOB, second]), CONFIG)
        self.assertEqual([row['employer_name'] for row in envelope['records']],
                         [JOB['companyName'], second['companyName']])
        facts = self.facts(JOB)
        self.assertEqual(facts['external_id'], str(JOB['id']))
        self.assertEqual(facts['title'], JOB['jobTitle'])
        self.assertEqual(facts['source_seniority_text'], JOB['jobLevel'])
        self.assertEqual(facts['application_link_kind'], 'aggregator')
        self.assertEqual(facts['application_url'], JOB['url'])
        self.assertEqual(facts['source_url'], JOB['url'])
        self.assertEqual(facts['description_text'],
                         'Build imaginary <star maps> & safe tools.\nInvent observatories.')
        self.assertEqual(facts['content_kind'], 'full_description')
        with self.assertRaises(FixtureError):
            self.facts(JOB, hosts={'application_hosts': ['fiction.invalid'],
                                   'source_hosts': ['jobicy.com']})
        with self.assertRaises(FixtureError):
            self.facts(JOB, hosts={'application_hosts': ['jobicy.com'],
                                   'source_hosts': ['fiction.invalid']})

    def test_exact_eligibility_labels_no_city_province_or_country_guessing(self):
        for label, countries, worldwide, decision in (
                ('Canada', ['CA'], None, 'eligible'),
                ('Anywhere', [None], True, 'eligible'),
                ('Worldwide', [None], True, 'eligible'),
                ('Canada, USA, Europe', [None], None, 'eligible'),
                ('Toronto, Ontario', [None], None, 'unknown'),
                ('canada', [None], None, 'unknown'),
                ('Worldwide excluding Canada', [None], None, 'unknown'),
                ('Worldwide, USA only', [None], None, 'unknown'),
                ('Anywhere, except Canada', [None], None, 'unknown'),
                ('USA', [None], None, 'unknown')):
            with self.subTest(label=label):
                facts = self.facts(dict(JOB, jobGeo=label))
                self.assertEqual([loc['country_code'] for loc in facts['locations']], countries)
                self.assertEqual([loc['original_text'] for loc in facts['locations']], [label])
                for loc in facts['locations']:
                    self.assertEqual(loc['work_model'], 'remote')
                    self.assertIsNone(loc['city'])
                    self.assertIsNone(loc['region'])
                self.assertEqual(facts['geography']['restriction_text'], label)
                self.assertIs(facts['geography']['worldwide'], worldwide)
                self.assertEqual(geographic_decision(facts)[0], decision)
        # A fictional role may carry a long structured list of country labels.
        labels = ['Canada', 'Argentina', 'Australia', 'Austria', 'Belgium', 'Bolivia',
                  'Brazil', 'Bulgaria', 'Chile', 'Colombia', 'Costa Rica', 'Croatia',
                  'Cyprus', 'Czechia', 'Denmark', 'Ecuador', 'Egypt', 'Estonia',
                  'Finland', 'France', 'Germany', 'Ghana', 'Greece', 'Hungary',
                  'Iceland', 'India', 'Indonesia', 'Ireland', 'Israel', 'Italy',
                  'Japan', 'Kenya', 'Latvia', 'Lithuania', 'Luxembourg', 'Malaysia',
                  'Malta', 'Mexico', 'Morocco', 'Netherlands', 'New Zealand',
                  'Nigeria', 'Norway', 'Poland']
        original = ', '.join(labels)
        facts = self.facts(dict(JOB, jobGeo=original))
        self.assertEqual(len(facts['locations']), 1)
        self.assertEqual(facts['locations'][0]['original_text'], original)
        self.assertIsNone(facts['locations'][0]['country_code'])
        self.assertEqual(facts['geography']['restriction_text'], original)
        self.assertEqual(facts['geography']['eligible_countries'], ['CA'])
        self.assertEqual(geographic_decision(facts)[0], 'eligible')

    def test_explicit_salary_decimal_precision_exact_periods_unknown_location(self):
        for supplied, expected in (('yearly', 'year'), ('year', 'year'),
                                   ('hourly', 'hour'), ('daily', 'day'),
                                   ('weekly', 'week'), ('monthly', 'month'),
                                   ('Yearly', None), ('annually', None), (None, None)):
            with self.subTest(period=supplied):
                row = dict(JOB, salaryMin='12345.67', salaryMax='23456.78',
                           salaryCurrency='USD', salaryPeriod=supplied)
                salary = self.facts(row)['compensation'][0]
                self.assertEqual(salary['lower_amount'], Decimal('12345.67'))
                self.assertEqual(salary['upper_amount'], Decimal('23456.78'))
                self.assertEqual(salary['currency'], 'USD')
                self.assertEqual(salary['period'], expected)
                self.assertEqual(salary['scope_text'], supplied)
                self.assertEqual(salary['scope_kind'], 'unknown')
                self.assertIsNone(salary['location_key'])
                self.assertEqual(salary['basis'], 'explicit')
        encoded = feed([dict(JOB, salaryMin=100, salaryMax=200, salaryPeriod='hourly')])
        encoded = encoded.replace(b'"salaryMin": 100', b'"salaryMin": 123.45')
        raw = parse('jobicy', encoded, CONFIG)['records'][0]
        self.assertEqual(raw['compensation'][0]['lower_amount'], Decimal('123.45'))
        self.assertIsNone(self.facts(dict(JOB, salaryMin=100))['compensation'][0]['currency'])
        prose_only = dict(JOB, jobDescription='<p>Imaginary salary CAD 90000 yearly.</p>')
        self.assertEqual(self.facts(prose_only)['compensation'], [])
        for amount in ('1.001', '-1', True):
            with self.subTest(amount=amount), self.assertRaises(FixtureError):
                self.facts(dict(JOB, salaryMin=amount))

    def test_publication_not_observation_expiry_and_always_partial(self):
        clock = datetime(2026, 12, 30, 12, tzinfo=timezone.utc)
        with patch('indexing.parsers.datetime') as patched:
            patched.now.return_value = clock
            for expiry, state in ((None, 'open'), ('2026-12-31T00:00:00Z', 'open'),
                                  ('2026-12-30T12:00:00Z', 'closed'),
                                  ('2026-12-29T12:00:00Z', 'closed')):
                with self.subTest(expiry=expiry):
                    envelope = parse('jobicy', feed([dict(JOB, expiryDate=expiry)]),
                                     dict(CONFIG, authoritative_snapshot=True))
                    self.assertEqual(envelope['coverage'], 'partial')
                    raw = envelope['records'][0]
                    self.assertEqual(raw['source_published_at'], JOB['pubDate'])
                    self.assertEqual(raw['source_state'], state)
                    self.assertNotIn('source_updated_at', raw)
                    self.assertNotIn('source_expires_at', raw)
        missing = dict(JOB)
        del missing['pubDate']
        del missing['expiryDate']
        facts = self.facts(missing)
        self.assertIsNone(facts['source_published_at'])
        self.assertIsNone(facts['source_updated_at'])
        self.assertEqual(facts['source_state'], 'open')
        for field in ('pubDate', 'expiryDate'):
            for invalid in ('2026-12-29 12:00:00', '', 123):
                with self.subTest(field=field, invalid=invalid), self.assertRaises(FixtureError):
                    self.facts(dict(JOB, **{field: invalid}))
        self.assertEqual(parse('jobicy', feed([]), CONFIG)['coverage'], 'partial')
        self.assertEqual(parse('jobicy', feed(hasMore=True, nextCursor='opaque-fictional-token'),
                               CONFIG)['coverage'], 'partial')

    def test_malformed_feeds_types_and_bounds_rejected(self):
        malformed = ({'success': False}, {'success': 1}, {'statusCode': True},
                     {'statusCode': 500}, {'jobs': {}}, {'jobs': None},
                     {'jobCount': True}, {'jobCount': -1}, {'jobCount': 2},
                     {'jobCount': '1'}, {'hasMore': 1}, {'hasMore': 'false'},
                     {'nextCursor': 1}, {'nextCursor': ''}, {'nextCursor': []},
                     {'nextCursor': 'token'}, {'hasMore': True})
        for changes in malformed:
            with self.subTest(changes=changes), self.assertRaises(FixtureError):
                parse('jobicy', feed(**changes), CONFIG)
        for field in ('success', 'statusCode', 'jobs', 'jobCount', 'hasMore', 'nextCursor'):
            incomplete = json.loads(feed())
            del incomplete[field]
            with self.subTest(missing=field), self.assertRaises(FixtureError):
                parse('jobicy', json.dumps(incomplete).encode(), CONFIG)
        for payload in (b'[]', b'null', b'{"success":false,"error":"fictional failure"}',
                        feed([None]), b' ' * (256 * 1024 + 1)):
            with self.subTest(payload=payload[:80]), self.assertRaises(FixtureError):
                parse('jobicy', payload, CONFIG)
        with self.assertRaises(FixtureError):
            parse('jobicy', feed([JOB, JOB]), CONFIG, max_records=1)
        with self.assertRaises(FixtureError):
            parse('jobicy', feed([JOB] * 101), CONFIG, max_records=200)
        for changes in ({'id': True}, {'id': '987654321'}, {'id': -1},
                        {'jobGeo': []}, {'jobGeo': 'Canada,,USA'},
                        {'jobDescription': None}, {'salaryMin': 1, 'salaryPeriod': []}):
            with self.subTest(changes=changes), self.assertRaises(FixtureError):
                self.facts(dict(JOB, **changes))

    def test_supplied_url_host_credentials_fragment_and_path_rejected(self):
        for url in ('http://jobicy.com/jobs/fictional',
                    'https://other.invalid/jobs/fictional',
                    'https://jobicy.com.other.invalid/jobs/fictional',
                    'https://user:secret@jobicy.com/jobs/fictional',
                    'https://jobicy.com:444/jobs/fictional',
                    'https://jobicy.com/jobs/fictional#section',
                    'https://jobicy.com/jobs/fictional#',
                    'https://jobicy.com/jobs/', 'https://jobicy.com/other/fictional',
                    'https://jobicy.com/jobs/../other',
                    'https://jobicy.com/jobs/%2e%2e/other',
                    'https://jobicy.com/jobs/fictional\\other',
                    'https://jobicy.com/jobs/fictional\nother', None):
            with self.subTest(url=url), self.assertRaises(FixtureError):
                parse('jobicy', feed([dict(JOB, url=url)]), CONFIG)
