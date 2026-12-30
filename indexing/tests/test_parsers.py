import copy
import json
import socket
from unittest.mock import Mock, patch
from datetime import datetime, timezone
from django.core.management.base import CommandError
from django.test import SimpleTestCase
from postings.validation import FixtureError, validate_record
from indexing.parsers import parse, plain
from indexing.transport import fetch, PinnedHTTPS, WireBudget
from indexing.worker import validate_integration
from indexing.models import SourceIntegration
from .fixtures import CONFIG, RECORD, GREENHOUSE, LEVER, JSONLD, payload


class ParserTests(SimpleTestCase):
    def test_worker_command_refuses_foreign_credentials_before_database_access(self):
        from django.core.exceptions import ImproperlyConfigured
        from django.core.management import call_command
        with patch.dict('os.environ',{'JOBINDEX_WEB_PASSWORD':'foreign-capability'},clear=True):
            with self.assertRaises(ImproperlyConfigured):
                call_command('run_source_worker','--once','--scope-key','never-look-this-up')
        with patch.dict('os.environ', {'JOBINDEX_OPS_PASSWORD': 'foreign-capability'}, clear=True):
            with self.assertRaises(ImproperlyConfigured):
                call_command('expire_source', '--scope-key', 'never-look-this-up')
        with patch.dict('os.environ', {'JOBINDEX_OPS_PASSWORD': 'foreign-capability'}, clear=True):
            with self.assertRaises(ImproperlyConfigured):
                call_command('discover_source_worker', '--scope-key', 'never-look-this-up', '--manifest', 'never-read.json')

    def test_greenhouse_complete_and_no_geography_guess(self):
        envelope = parse('greenhouse',json.dumps(GREENHOUSE).encode(),CONFIG)
        facts = validate_record(envelope['records'][0])
        self.assertEqual(facts['description_text'],'Build imaginary observatories.')
        self.assertIsNone(facts['locations'][0]['country_code'])
        self.assertEqual(envelope['coverage'],'complete')

    def test_lever_plain_sections_preserved_and_explicit_country(self):
        facts = validate_record(parse('lever',json.dumps(LEVER).encode(),CONFIG)['records'][0])
        self.assertIn('Invent maps',facts['description_text'])
        self.assertEqual(facts['locations'][0]['country_code'],'CA')
        self.assertEqual(facts['locations'][0]['work_model'],'hybrid')

    def test_lever_multi_office_does_not_borrow_primary_work_model_or_salary(self):
        rows=copy.deepcopy(LEVER)
        rows[0]['categories']['allLocations'].append('Boston, US')
        rows[0]['salaryRange']={'min':'90000','max':'110000','currency':'CAD','interval':'unreviewed-provider-unit'}
        facts=validate_record(parse('lever',json.dumps(rows).encode(),CONFIG)['records'][0])
        self.assertEqual(facts['locations'][0]['work_model'],'hybrid')
        self.assertEqual(facts['locations'][1]['work_model'],'unknown')
        self.assertIsNone(facts['locations'][1]['country_code'])
        salary=facts['compensation'][0]
        self.assertEqual((salary['scope_kind'],salary['period'],salary['basis']),('unknown',None,'explicit'))
        self.assertEqual(salary['scope_text'],'unreviewed-provider-unit')

    def test_jsonld_exact_employer_and_validity(self):
        def page(data):
            return ('<html><script type="application/ld+json">'+json.dumps(data)+'</script></html>').encode()
        facts = validate_record(parse('jsonld',page(JSONLD),CONFIG,endpoint=RECORD['source_url'])['records'][0])
        self.assertEqual(facts['source_state'],'open')
        expired = copy.deepcopy(JSONLD)
        expired['validThrough']='2000-01-01T00:00:00Z'
        self.assertEqual(parse('jsonld',page(expired),CONFIG)['records'][0]['source_state'],'closed')
        expired['hiringOrganization']['name']='Other employer'
        with self.assertRaises(FixtureError):
            parse('jsonld',page(expired),CONFIG)

    def test_partial_and_bounds_never_claim_complete(self):
        config = dict(CONFIG,authoritative_snapshot=False)
        self.assertEqual(parse('lever',json.dumps(LEVER).encode(),config)['coverage'],'partial')
        incomplete = copy.deepcopy(GREENHOUSE)
        incomplete['meta']['total']=2
        with self.assertRaises(FixtureError):
            parse('greenhouse',json.dumps(incomplete).encode(),CONFIG)
        with self.assertRaises(FixtureError):
            parse('lever',json.dumps(LEVER*2).encode(),CONFIG,max_records=1)
        with self.assertRaises(FixtureError):
            parse('licensed_json',payload([RECORD]*101),CONFIG)

    def test_unsupported_contracts_and_html_scripts(self):
        for adapter in ('ashby','workday','adzuna','jooble','smartrecruiters'):
            with self.assertRaises(FixtureError):
                parse(adapter,b'{}',CONFIG)
        self.assertEqual(plain('<script>do not preserve</script><p>safe</p>'),'safe')

    def test_fixture_default_and_explicit_live_callback(self):
        row = dict(RECORD, application_url='https://careers.example.com/apply/1')
        with self.assertRaises(FixtureError):
            validate_record(row)
        calls=[]
        def validator(value,nullable=False,kind='application'):
            calls.append((kind,value))
            return value
        self.assertEqual(validate_record(row,url_validator=validator)['application_url'],row['application_url'])
        self.assertEqual([kind for kind,value in calls],['application','source'])

    def test_exact_provider_endpoint_contracts(self):
        integration = SourceIntegration(adapter='greenhouse',endpoint='https://boards-api.greenhouse.io/v1/boards/invented/jobs?content=true',configuration=CONFIG)
        validate_integration(integration)
        integration.endpoint='https://boards-api.greenhouse.io/v1/boards/invented/jobs?content=false'
        with self.assertRaises(CommandError):
            validate_integration(integration)
        integration.adapter='ashby'
        with self.assertRaises(CommandError):
            validate_integration(integration)

    def test_invalid_manifest_optional_types_and_malformed_urls_are_refused(self):
        for configuration in (dict(CONFIG, local_file=42), dict(CONFIG, secret_env=[]),
                              dict(CONFIG, removal_policy_reference=True)):
            with self.assertRaises(CommandError):
                validate_integration(SourceIntegration(adapter='licensed_json',
                    endpoint='https://careers.example.invalid/feed', configuration=configuration))
        for endpoint in ('https://careers.example.invalid:invalid/feed',
                         'https://careers.example.invalid/\nfeed',
                         'https://careers.example.invalid\\other/feed'):
            with self.assertRaises(CommandError):
                validate_integration(SourceIntegration(adapter='licensed_json', endpoint=endpoint, configuration=CONFIG))

    def test_malformed_provider_containers_fail_as_contract_errors(self):
        greenhouse = copy.deepcopy(GREENHOUSE)
        greenhouse['meta'] = []
        lever = copy.deepcopy(LEVER)
        lever[0]['lists'] = [None]
        jsonld = copy.deepcopy(JSONLD)
        jsonld['hiringOrganization'] = []
        for adapter, value in (('greenhouse', greenhouse), ('lever', lever), ('jsonld', jsonld)):
            encoded = json.dumps(value).encode()
            if adapter == 'jsonld':
                encoded = b'<script type="application/ld+json">' + encoded + b'</script>'
            with self.assertRaises(FixtureError):
                parse(adapter, encoded, CONFIG)


class TransportTests(SimpleTestCase):
    def test_retry_after_seconds_and_http_date_have_safe_deadlines(self):
        from indexing.transport import retry_deadline
        clock = datetime(2026, 12, 30, 12, tzinfo=timezone.utc)
        with patch('indexing.transport.datetime') as patched:
            patched.now.return_value = clock
            self.assertEqual(retry_deadline(' 7200 '), datetime(2026, 12, 30, 14, tzinfo=timezone.utc))
        self.assertEqual(retry_deadline('Wed, 30 Dec 2026 14:00:00 GMT'),
                         datetime(2026, 12, 30, 14, tzinfo=timezone.utc))
        for value in (None, '', '-1', 'untrusted-header', '１２'):
            self.assertIsNone(retry_deadline(value))

    def test_wire_budget_counts_headers_and_chunk_framing(self):
        import io
        wire=WireBudget(io.BytesIO(b'header\r\nbody'),limit=10)
        self.assertEqual(wire.readline(),b'header\r\n')
        with self.assertRaises(CommandError):
            wire.read1(10)

    def test_any_private_dns_answer_rejects_before_connection(self):
        answers=[(socket.AF_INET,socket.SOCK_STREAM,6,'',('93.184.216.34',443)),
                 (socket.AF_INET,socket.SOCK_STREAM,6,'',('127.0.0.1',443))]
        with patch('indexing.transport.socket.getaddrinfo',return_value=answers), patch('indexing.transport.PinnedHTTPS') as client:
            with self.assertRaises(CommandError):
                fetch('https://example.com/feed',max_bytes=100,timeout=2)
            client.assert_not_called()

    def test_tls_connect_pins_address_and_preserves_sni(self):
        client=PinnedHTTPS('example.com','93.184.216.34',443,2)
        raw=Mock()
        context=Mock()
        client._context=context
        with patch('indexing.transport.socket.create_connection',return_value=raw) as connect:
            client.connect()
        connect.assert_called_once_with(('93.184.216.34',443),2)
        context.wrap_socket.assert_called_once_with(raw,server_hostname='example.com')

    def test_redirect_and_oversized_response_not_followed(self):
        for status,length in [(302,'1'),(200,'101')]:
            response=Mock(status=status)
            response.getheader.side_effect=lambda name,default=None: length if name=='Content-Length' else default
            client=Mock()
            client.getresponse.return_value=response
            with patch('indexing.transport.resolve_public',return_value=[(0,0,0,'',('93.184.216.34',443))]), patch('indexing.transport.PinnedHTTPS',return_value=client):
                with self.assertRaises(CommandError):
                    fetch('https://example.com/feed',max_bytes=100,timeout=2)
                self.assertEqual(client.request.call_count,1)
                client.close.assert_called_once()

    def test_stream_cap_when_content_length_absent(self):
        response=Mock(status=200)
        response.getheader.side_effect=lambda name,default=None: default
        response.read1.side_effect=[b'x'*100,b'y']
        client=Mock()
        client.getresponse.return_value=response
        with patch('indexing.transport.resolve_public',return_value=[(0,0,0,'',('93.184.216.34',443))]), patch('indexing.transport.PinnedHTTPS',return_value=client):
            with self.assertRaises(CommandError):
                fetch('https://example.com/feed',max_bytes=100,timeout=2)

    def test_encoded_and_truncated_responses_never_return_source_bytes(self):
        for encoding, length, blocks in (('gzip', '1', [b'x', b'']),
                                         ('identity', '2', [b'x', b''])):
            response = Mock(status=200)
            response.getheader.side_effect = lambda name, default=None: {
                'Content-Encoding': encoding, 'Content-Length': length}.get(name, default)
            response.read1.side_effect = blocks
            client = Mock()
            client.getresponse.return_value = response
            with patch('indexing.transport.resolve_public', return_value=[(0, 0, 0, '', ('93.184.216.34', 443))]), patch('indexing.transport.PinnedHTTPS', return_value=client):
                with self.assertRaises(CommandError):
                    fetch('https://example.com/feed', max_bytes=100, timeout=2)
                client.close.assert_called_once()
