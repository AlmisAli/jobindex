import json
import os
from pathlib import Path
import subprocess
import tempfile
import threading
import unittest
from unittest.mock import patch

from indexing import scheduler


class SchedulerTests(unittest.TestCase):
    def environment(self, role='jobindex_source_12'):
        return {'JOBINDEX_WORKER_USER': role, 'JOBINDEX_WORKER_PASSWORD': 'fictional-worker-password',
                'DJANGO_SECRET_KEY': 'fictional-worker-signing-key'}

    def test_child_environment_does_not_inherit_control_shell_credentials_or_proxies(self):
        shell = {'PATH': 'system-path', 'JOBINDEX_WEB_PASSWORD': 'never-inherit',
                 'JOBINDEX_SOURCE_OTHER': 'other-source', 'HTTPS_PROXY': 'https://proxy.invalid',
                 'PYTHONPATH': 'untrusted', 'RESEND_API_KEY': 'mail-secret'}
        with patch.dict(os.environ, shell, clear=True):
            result = scheduler.child_environment(self.environment())
        self.assertEqual(result['PATH'], 'system-path')
        self.assertFalse(set(shell) - {'PATH'} & set(result))
        self.assertEqual(result['DJANGO_SETTINGS_MODULE'], 'jobindex.settings_worker')

    def test_forbids_multiple_source_secrets_unrelated_credentials_and_shared_login(self):
        for extras in ({'JOBINDEX_SOURCE_A': 'one', 'JOBINDEX_SOURCE_B': 'two'},
                       {'JOBINDEX_OPS_PASSWORD': 'ops'}, {'JOBINDEX_WORKER_USER': 'jobindex_ops'}):
            with self.assertRaises(ValueError):
                scheduler.child_environment({**self.environment(), **extras})
        with patch('indexing.scheduler.protected_json', side_effect=[
                {'version': 1, 'sources': [{'scope_key': 'a', 'environment_file': str(Path('a.json').absolute())},
                                          {'scope_key': 'b', 'environment_file': str(Path('b.json').absolute())}]},
                self.environment(), self.environment()]):
            with self.assertRaisesRegex(ValueError, 'shared_worker_identity'):
                scheduler.load_manifest('manifest.json')

    def test_empty_live_cycle_counts_candidates_without_fetch_or_authorization(self):
        with patch('indexing.scheduler.attempt') as attempt:
            report = scheduler.cycle([], {'employers': [{'permission_state': 'NOT_APPROVED'}]})
        attempt.assert_not_called()
        self.assertEqual(report['registry_candidates'], 1)
        self.assertEqual(report['skipped_permissions']['registry_candidates'], 1)
        for key in ('sources_attempted', 'sources_integrated', 'employers_observed', 'postings_collected',
                    'postings_accepted', 'unique_canadian_indexed'):
            self.assertEqual(report[key], 0)

    def test_concurrent_failure_isolated_and_duplicate_metrics_not_deletions(self):
        rendezvous = threading.Barrier(2)
        def attempt(item):
            rendezvous.wait(timeout=5)
            if item == 'failed':
                return {'scope_key': 'failed', 'status': 'failed', 'attempted': True, 'reason': 'source_attempt_failed'}
            return {'scope_key': item, 'status': 'completed', 'attempted': True, 'collected': 4,
                    'accepted': 3, 'rejected': 1, 'indexed_job_keys': ['one'], 'duplicate_keys': ['same', 'same']}
        with patch('indexing.scheduler.attempt', side_effect=attempt):
            report = scheduler.cycle(['good', 'failed'], {'employers': []}, concurrency=2)
        self.assertEqual((report['sources_attempted'], report['sources_integrated']), (2, 1))
        self.assertEqual((report['postings_collected'], report['postings_accepted'], report['unique_canadian_indexed']), (4, 3, 1))
        self.assertEqual(report['duplicates']['within_source_candidates'], 1)
        self.assertEqual(report['duplicates']['removed'], 0)
        self.assertEqual(report['failed'][0]['scope_key'], 'failed')
        self.assertNotIn('duplicate_keys', report['sources'][0])

    def test_across_scope_candidates_do_not_implicitly_merge_jobs(self):
        def attempt(scope):
            return {'scope_key': scope, 'status': 'completed', 'attempted': True,
                    'indexed_job_keys': [scope], 'duplicate_keys': ['same-public-facts'],
                    'employer_keys': ['shared-employer', scope]}
        with patch('indexing.scheduler.attempt', side_effect=attempt):
            report = scheduler.cycle(['first', 'second'], {'employers': []})
        self.assertEqual(report['duplicates']['across_source_candidates'], 1)
        self.assertEqual(report['duplicates']['grouped'], 0)
        self.assertEqual(report['unique_canadian_indexed'], 2)
        self.assertEqual(report['employers_observed'], 3)
        self.assertNotIn('employer_keys', report['sources'][0])

    def test_subprocess_failure_never_discloses_stderr_or_exception(self):
        for failure in (subprocess.TimeoutExpired('https://private.invalid', 180), OSError('secret-value')):
            with patch('indexing.scheduler.subprocess.run', side_effect=failure):
                result = scheduler.attempt(({'scope_key': 'approved:example'}, self.environment()))
            self.assertEqual(result['reason'], 'worker_process_failed')
            self.assertNotIn('secret', json.dumps(result))
            self.assertNotIn('private.invalid', json.dumps(result))


    @unittest.skipIf(os.name == 'nt', 'POSIX mode enforcement; Windows requires operator-private ACLs')
    def test_rejects_group_readable_credentials(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'worker.json'
            path.write_text('{}', encoding='utf-8')
            path.chmod(0o640)
            with self.assertRaisesRegex(ValueError, 'private_file_permissions'):
                scheduler.protected_json(path)
