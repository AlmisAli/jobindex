import copy
import json
from datetime import timedelta
from unittest.mock import patch
from django.core.management.base import CommandError
from django.db import connection
from django.test import TransactionTestCase
from django.utils import timezone
from postings.models import SourceScope, SourceAuthorization, SourcePosting, IngestionRun
from postings.publication import PUBLIC_FIELDS
from indexing.models import SourceIntegration, WorkerIdentity, SourceCandidate, RemovalAudit
from indexing.ingestion import ingest_live, apply_removals
from indexing.worker import execute_source
from indexing.security import require_worker, authorize
from indexing.operations import discover
from indexing.grouping import group
from .fixtures import CONFIG, RECORD, payload


class LiveTests(TransactionTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        if connection.vendor != 'postgresql':
            raise RuntimeError('Live source integration tests require PostgreSQL.')

    def setUp(self):
        self.scope=SourceScope.objects.create(scope_key='invented:polar',kind='live',provider='licensed_json',tenant='invented',enabled=True)
        self.now=timezone.now()
        self.auth=self.approval(self.scope)
        self.integration=SourceIntegration.objects.create(scope=self.scope,adapter='licensed_json',
            endpoint='https://careers.example.invalid/feed',configuration=CONFIG,enabled=True)

    def approval(self,scope,status='approved',revision=1,disposition=None):
        return SourceAuthorization.objects.create(scope=scope,revision=revision,status=status,
            reviewed_method='licensed_json',resource_scope={'scope_key':scope.scope_key,
                'application_hosts':['careers.example.invalid'],'source_hosts':['careers.example.invalid']},
            permitted_actions=['fetch','store','normalize','remove','display','index','api'],
            permitted_fields=sorted(PUBLIC_FIELDS),attribution={'mode':'none'},
            retention={'publication':{'version':'publication-v1','max_age_seconds':3600,'open_state':'explicit',
                'content_kinds':['full_description'],'removal_policy_reference':'invented-removal'},
                **({'disposition':disposition} if disposition is not None else {})},
            evidence_reference='invented-test-grant',approver_role='invented-test-reviewer',
            decision_at=timezone.now()-timedelta(seconds=1),valid_until=timezone.now()+timedelta(days=1))

    def test_rate_limit_defers_next_fetch_until_provider_retry_deadline(self):
        from indexing.transport import SourceRateLimited
        retry_at = timezone.now() + timedelta(hours=12)
        with patch('indexing.worker.fetch', side_effect=SourceRateLimited(retry_at)):
            with self.assertRaises(CommandError):
                execute_source(self.scope.scope_key)
        self.integration.refresh_from_db()
        self.assertGreaterEqual(self.integration.next_due_at, retry_at)
        with patch('indexing.worker.fetch') as fetch:
            self.assertIsNone(execute_source(self.scope.scope_key))
            fetch.assert_not_called()

    def ingest(self,key,rows=None,coverage='complete',observed_at=None):
        return ingest_live(self.scope.scope_key,key,payload(rows,coverage),self.auth.pk,observed_at=observed_at)

    def test_scope_provenance_mutable_update_and_stale_observation(self):
        first=self.ingest('first',observed_at=self.now)
        posting=SourcePosting.objects.get(scope=self.scope)
        original=(posting.pk,posting.job_id,posting.external_id,posting.scope_id)
        self.assertEqual(posting.job.created_scope_id,self.scope.pk)
        self.assertEqual(first.authorization_id,self.auth.pk)
        row=dict(RECORD,title='Senior Software Developer')
        self.ingest('update',[row],observed_at=self.now+timedelta(seconds=1))
        posting.refresh_from_db()
        self.assertEqual((posting.pk,posting.job_id,posting.external_id,posting.scope_id),original)
        self.assertEqual(posting.title,row['title'])
        old=self.ingest('old',observed_at=self.now-timedelta(seconds=1))
        posting.refresh_from_db()
        self.assertEqual(old.stale_count,1)
        self.assertEqual(posting.title,row['title'])

    def test_rejected_invalid_record_preserves_facts_and_never_closes_missing(self):
        self.ingest('first')
        bad=dict(RECORD,application_url='https://unapproved.example.invalid/apply')
        run=self.ingest('bad',[bad])
        posting=SourcePosting.objects.get(scope=self.scope)
        self.assertEqual((run.outcome,run.coverage,run.rejected_count),('partial','partial',1))
        self.assertEqual(posting.validation_state,'invalid')
        self.assertEqual(posting.application_url,RECORD['application_url'])
        self.assertEqual(posting.source_state,'open')

    def test_checkpoint_resume_and_mismatch(self):
        second=dict(RECORD,external_id='invented-002')
        from postings.ingestion import _apply_record
        count=0
        def interrupted(*args,**kwargs):
            nonlocal count
            count+=1
            if count==2:
                raise RuntimeError('invented interruption')
            return _apply_record(*args,**kwargs)
        with patch('indexing.ingestion._apply_record',side_effect=interrupted):
            with self.assertRaises(RuntimeError):
                self.ingest('resume',[RECORD,second])
        run=IngestionRun.objects.get(scope=self.scope,run_key='resume')
        self.assertEqual((run.next_index,run.outcome,SourcePosting.objects.count()),(1,'failed',1))
        result=self.ingest('resume',[RECORD,second])
        self.assertEqual((result.next_index,result.accepted_count,result.outcome),(2,2,'succeeded'))
        with self.assertRaises(CommandError):
            self.ingest('resume',[])
        result.refresh_from_db()
        self.assertEqual(result.outcome,'succeeded')

    def test_new_revocation_blocks_run_and_wrong_binding_is_denied(self):
        self.approval(self.scope,'revoked',revision=2)
        with self.assertRaises(CommandError):
            self.ingest('revoked')
        self.assertFalse(IngestionRun.objects.exists())
        WorkerIdentity.objects.create(scope=self.scope,db_role='jobindex_worker_invented')
        with patch('indexing.security.identity',return_value=('jobindex_worker_other','jobindex_test')):
            with self.assertRaises(CommandError):
                require_worker(self.scope)
        with patch('indexing.security.identity',return_value=('jobindex_worker_invented','jobindex_test')):
            self.assertEqual(require_worker(self.scope),'jobindex_worker_invented')

    def test_fresh_rights_checked_between_records(self):
        second=dict(RECORD,external_id='invented-002')
        from postings.ingestion import _apply_record
        def revoke_after_first(*args,**kwargs):
            result=_apply_record(*args,**kwargs)
            self.approval(self.scope,'revoked',revision=2)
            return result
        with patch('indexing.ingestion._apply_record',side_effect=revoke_after_first):
            with self.assertRaises(CommandError):
                self.ingest('withdrawn',[RECORD,second])
        run=IngestionRun.objects.get(run_key='withdrawn')
        self.assertEqual((run.next_index,run.outcome),(1,'failed'))
        self.assertEqual(SourcePosting.objects.count(),1)

    def test_worker_request_bounds_quota_and_failure_backoff(self):
        with patch('indexing.worker.fetch',side_effect=TimeoutError('must not leak https://secret.invalid/key')):
            with self.assertRaisesMessage(CommandError,'source_attempt_failed'):
                execute_source(self.scope.scope_key)
        self.integration.refresh_from_db()
        self.assertEqual((self.integration.consecutive_failures,self.integration.requests_today),(1,1))
        self.assertGreater(self.integration.next_due_at,self.now)
        self.assertIsNone(self.integration.lease_until)
        with patch('indexing.worker.fetch') as fetch:
            self.assertIsNone(execute_source(self.scope.scope_key))
            fetch.assert_not_called()
        self.integration.next_due_at=timezone.now()-timedelta(seconds=1)
        self.integration.requests_today=self.integration.daily_request_limit
        self.integration.save(update_fields=['next_due_at','requests_today'])
        with patch('indexing.worker.fetch') as fetch:
            with self.assertRaises(CommandError):
                execute_source(self.scope.scope_key)
            fetch.assert_not_called()

    def test_worker_authorized_success_and_lease_no_parallel_request(self):
        self.integration.lease_until=timezone.now()+timedelta(minutes=5)
        self.integration.save(update_fields=['lease_until'])
        with patch('indexing.worker.fetch') as fetch:
            self.assertIsNone(execute_source(self.scope.scope_key))
            fetch.assert_not_called()
        self.integration.lease_until=None
        self.integration.save(update_fields=['lease_until'])
        with patch('indexing.worker.fetch',return_value=payload()) as fetch:
            run=execute_source(self.scope.scope_key)
        self.assertEqual(run.outcome,'succeeded')
        self.assertEqual(fetch.call_args.kwargs['max_bytes'],262144)
        self.integration.refresh_from_db()
        self.assertEqual(self.integration.last_run_id,run.pk)
        self.assertIsNone(self.integration.lease_token)

    def test_removal_requires_verified_complete_policy_and_audit(self):
        self.ingest('first')
        empty=self.ingest('empty',[],observed_at=self.now+timedelta(seconds=10))
        self.assertEqual(apply_removals(self.scope,empty,self.integration),0)
        self.integration.configuration=dict(CONFIG,removal_mode='verified_complete',removal_policy_reference='invented-removal')
        self.integration.save(update_fields=['configuration'])
        partial=self.ingest('partial',[],coverage='partial')
        with self.assertRaises(CommandError):
            apply_removals(self.scope,partial,self.integration)
        self.assertEqual(SourcePosting.objects.get().source_state,'open')
        self.assertEqual(apply_removals(self.scope,empty,self.integration),1)
        self.assertEqual(SourcePosting.objects.get().source_state,'closed')
        self.assertEqual(RemovalAudit.objects.get().reason,'verified_complete')

    def test_discovery_denials_and_candidates_never_enable_source(self):
        candidate={'url':'https://careers.example.invalid/new','provider':'invented','evidence_reference':'invented candidate, not permission'}
        manifest={'scope_key':self.scope.scope_key,'allowed_hosts':['careers.example.invalid'],'candidates':[candidate]}
        self.assertEqual(discover(self.scope.scope_key,manifest),1)
        self.assertEqual(discover(self.scope.scope_key,manifest),0)
        self.assertEqual(SourceCandidate.objects.count(),1)
        denied=dict(manifest,scope_key='different')
        with self.assertRaises(CommandError):
            discover(self.scope.scope_key,denied)
        denied=dict(manifest,candidates=[dict(candidate,url='https://other.invalid/new')])
        with self.assertRaises(CommandError):
            discover(self.scope.scope_key,denied)
        self.assertEqual(SourceAuthorization.objects.count(),1)

    def test_exact_grouping_and_unmerge_preserve_source_facts(self):
        self.ingest('one')
        other=SourceScope.objects.create(scope_key='invented:second',kind='live',provider='licensed_json',tenant='second',enabled=True)
        auth=self.approval(other)
        SourceIntegration.objects.create(scope=other,adapter='licensed_json',
            endpoint='https://careers.example.invalid/feed',configuration=CONFIG,enabled=True)
        ingest_live(other.scope_key,'second',payload(),auth.pk)
        rows=list(SourcePosting.objects.order_by('pk'))
        identities=[(p.pk,p.scope_id,p.external_id,p.application_url) for p in rows]
        audit=group([p.pk for p in rows],reason='Exact invented source destination and facts')
        self.assertEqual(audit.operation,'exact_merge')
        self.assertEqual(SourcePosting.objects.values('job_id').distinct().count(),1)
        group([rows[1].pk],reason='Explicit invented correction',unmerge=True)
        self.assertEqual(SourcePosting.objects.values('job_id').distinct().count(),2)
        self.assertEqual(list(SourcePosting.objects.order_by('pk').values_list('pk','scope_id','external_id','application_url')),identities)
        SourcePosting.objects.filter(pk=rows[1].pk).update(title='Other title')
        with self.assertRaises(CommandError):
            group([p.pk for p in rows],reason='Must deny nonexact facts')

    def test_expiration_denied_without_explicit_policy(self):
        from indexing.ingestion import expire_source
        self.ingest('first')
        with self.assertRaises(CommandError):
            expire_source(self.scope)
        self.assertEqual(SourcePosting.objects.get().source_state,'open')
        self.assertFalse(RemovalAudit.objects.exists())

    def test_synthetic_grouping_is_denied_without_mutation(self):
        from postings.ingestion import ingest_fixture
        synthetic=SourceScope.objects.create(scope_key='invented:synthetic',kind='synthetic',
            provider='original-fixture',tenant='invented',enabled=True)
        ingest_fixture(synthetic.scope_key,'original',payload())
        posting=SourcePosting.objects.get(scope=synthetic)
        original=posting.job_id
        with self.assertRaises(CommandError):
            group([posting.pk],reason='Must not change synthetic singleton',unmerge=True)
        posting.refresh_from_db()
        self.assertEqual(posting.job_id,original)

    def test_local_file_requires_exact_explicit_approved_path(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as directory:
            approved=Path(directory)/'invented.json'
            approved.write_bytes(payload())
            self.integration.endpoint=''
            self.integration.configuration=dict(CONFIG,local_file=str(approved.resolve()))
            self.integration.save(update_fields=['endpoint','configuration'])
            with self.assertRaises(CommandError):
                execute_source(self.scope.scope_key)
            self.integration.refresh_from_db()
            self.integration.next_due_at=timezone.now()-timedelta(seconds=1)
            self.integration.save(update_fields=['next_due_at'])
            with patch('indexing.worker.fetch') as fetch:
                result=execute_source(self.scope.scope_key,local_file=str(approved.resolve()))
                fetch.assert_not_called()
            self.assertEqual(result.outcome,'succeeded')

    def test_missing_source_secret_blocks_before_request(self):
        self.integration.configuration=dict(CONFIG,secret_env='JOBINDEX_SOURCE_INVENTED_TOKEN')
        self.integration.save(update_fields=['configuration'])
        with patch.dict('os.environ',{},clear=True),patch('indexing.worker.fetch') as fetch:
            with self.assertRaises(CommandError):
                execute_source(self.scope.scope_key)
            fetch.assert_not_called()

    def test_record_count_and_duplicate_identity_denied_before_any_write(self):
        from postings.validation import FixtureError
        with self.assertRaises(FixtureError):
            self.ingest('too-many',[dict(RECORD,external_id=str(i)) for i in range(101)])
        with self.assertRaises(CommandError):
            self.ingest('duplicate',[RECORD,RECORD])
        self.assertFalse(SourcePosting.objects.exists())
        self.assertFalse(IngestionRun.objects.exists())

    def test_approved_expiration_is_explicit_and_audited(self):
        from indexing.ingestion import expire_source
        self.ingest('aged',observed_at=self.now-timedelta(minutes=10))
        auth=self.auth
        auth.pk=None
        auth.revision=2
        auth.retention=copy.deepcopy(auth.retention)
        auth.retention['expiration']={'after_seconds':60,'policy_reference':'invented-expiration-grant'}
        auth.save(force_insert=True)
        before=SourcePosting.objects.get().last_observed_at
        self.assertEqual(expire_source(self.scope),1)
        posting=SourcePosting.objects.get()
        self.assertEqual((posting.source_state,posting.last_observed_at),('closed',before))
        audit=RemovalAudit.objects.get()
        self.assertEqual((audit.reason,audit.policy_reference,audit.run_id),('expiration','invented-expiration-grant',None))

    def test_retry_exhaustion_never_requests_or_claims_success(self):
        self.integration.consecutive_failures=self.integration.max_attempts
        self.integration.save(update_fields=['consecutive_failures'])
        with patch('indexing.worker.fetch') as fetch:
            with self.assertRaises(CommandError):
                execute_source(self.scope.scope_key)
            fetch.assert_not_called()
        self.assertFalse(IngestionRun.objects.exists())

    def test_configure_only_creates_disabled_exact_source(self):
        from indexing.operations import configure
        manifest={'scope_key':'invented:configured','provider':'invented','tenant':'exact-imaginary-tenant',
            'region':None,'adapter':'licensed_json',
            'endpoint':'https://careers.example.invalid/feed','configuration':CONFIG,
            'budgets':{'interval_seconds':3600,'max_bytes':262144,'max_records':100,'timeout_seconds':15,
                'daily_request_limit':24,'max_attempts':3,'lease_seconds':300}}
        scope=configure(manifest)
        self.assertFalse(scope.enabled)
        self.assertFalse(scope.integration.enabled)
        self.assertFalse(SourceAuthorization.objects.filter(scope=scope).exists())
        with self.assertRaises(CommandError):
            authorize(scope)
        self.assertFalse(WorkerIdentity.objects.filter(scope=scope).exists())
        expected_role='jobindex_source_'+str(scope.pk)
        with self.assertRaises(CommandError):
            configure(dict(manifest,worker_role=expected_role))
        self.assertFalse(WorkerIdentity.objects.filter(scope=scope).exists())
        WorkerIdentity.objects.create(scope=scope,db_role=expected_role)
        self.assertEqual(configure(dict(manifest,worker_role=expected_role)).pk,scope.pk)
        with self.assertRaises(CommandError):
            configure(dict(manifest,worker_role='jobindex_source_99999999'))
        self.assertEqual(WorkerIdentity.objects.get(scope=scope).db_role,expected_role)

    def test_explicit_purge_erases_children_and_source_content_but_retains_history(self):
        from indexing.operations import purge
        from postings.models import PostingLocation, PostingCompensation
        rich=copy.deepcopy(RECORD)
        rich['compensation']=[{'location_key':'0','scope_kind':'location','scope_text':'Invented office range',
            'lower_amount':'90000','upper_amount':'100000','currency':'CAD','period':'year','basis':'explicit','evidence':{}}]
        run=self.ingest('erase',[rich])
        posting=SourcePosting.objects.get(scope=self.scope)
        audit=RemovalAudit.objects.create(scope=self.scope,run=run,posting=posting,
            policy_reference='invented-removal',reason='expiration')
        self.assertTrue(PostingLocation.objects.filter(posting=posting).exists())
        self.assertTrue(PostingCompensation.objects.filter(posting=posting).exists())
        latest=self.approval(self.scope,'revoked',revision=2,
            disposition={'action':'delete','policy_reference':'invented-owner-erasure'})
        self.scope.enabled=False
        self.scope.save(update_fields=['enabled'])
        manifest={'scope_key':self.scope.scope_key,'authorization_revision':latest.revision,
            'policy_reference':'invented-owner-erasure','confirm_scope_key':self.scope.scope_key}
        self.assertEqual(purge(manifest),1)
        self.assertFalse(SourcePosting.objects.filter(scope=self.scope).exists())
        self.assertFalse(PostingLocation.objects.filter(posting_id=posting.pk).exists())
        self.assertFalse(PostingCompensation.objects.filter(posting_id=posting.pk).exists())
        audit.refresh_from_db()
        self.assertIsNone(audit.posting_id)
        self.assertEqual(audit.policy_reference,'invented-removal')
        self.assertTrue(IngestionRun.objects.filter(pk=run.pk).exists())
        self.assertEqual(SourceAuthorization.objects.filter(scope=self.scope).count(),2)
        self.assertTrue(SourceScope.objects.filter(pk=self.scope.pk).exists())
        self.assertEqual(purge(manifest),0)

    def test_purge_requires_confirmation_disabled_scope_latest_decision_and_exact_policy(self):
        from indexing.operations import purge
        self.ingest('keep-content')
        manifest={'scope_key':self.scope.scope_key,'authorization_revision':1,
            'policy_reference':'invented-owner-erasure','confirm_scope_key':self.scope.scope_key}
        with self.assertRaises(CommandError):
            purge(dict(manifest,confirm_scope_key='not-this-scope'))
        with self.assertRaises(CommandError):
            purge(manifest)
        self.scope.enabled=False
        self.scope.save(update_fields=['enabled'])
        with self.assertRaises(CommandError):
            purge(manifest)
        latest=self.approval(self.scope,'revoked',revision=2,
            disposition={'action':'delete','policy_reference':'invented-owner-erasure'})
        with self.assertRaises(CommandError):
            purge(manifest)
        with self.assertRaises(CommandError):
            purge(dict(manifest,authorization_revision=latest.revision,policy_reference='different-policy'))
        self.assertTrue(SourcePosting.objects.filter(scope=self.scope).exists())

    def test_purge_without_delete_disposition_is_denied(self):
        from indexing.operations import purge
        self.ingest('retain-on-withdrawal')
        latest=self.approval(self.scope,'revoked',revision=2)
        self.scope.enabled=False
        self.scope.save(update_fields=['enabled'])
        with self.assertRaises(CommandError):
            purge({'scope_key':self.scope.scope_key,'authorization_revision':latest.revision,
                'policy_reference':'invented-owner-erasure','confirm_scope_key':self.scope.scope_key})
        self.assertTrue(SourcePosting.objects.filter(scope=self.scope).exists())

    def test_database_purge_function_independently_rejects_stale_authorization(self):
        from django.db import DatabaseError, transaction
        self.ingest('server-check')
        self.approval(self.scope,'revoked',revision=2,
            disposition={'action':'delete','policy_reference':'invented-owner-erasure'})
        self.scope.enabled=False
        self.scope.save(update_fields=['enabled'])
        with self.assertRaises(DatabaseError):
            with transaction.atomic():
                with connection.cursor() as cursor:
                    cursor.execute('SELECT public.postings_purge_source(%s,%s,%s)',
                        [self.scope.pk,self.auth.pk,'invented-owner-erasure'])
        self.assertTrue(SourcePosting.objects.filter(scope=self.scope).exists())

    def test_authorization_locks_scope_before_registry_refresh(self):
        from django.db import transaction
        from django.test.utils import CaptureQueriesContext
        with transaction.atomic(), CaptureQueriesContext(connection) as queries:
            authorize(self.scope, self.auth.pk)
        statements = [entry['sql'] for entry in queries]
        lock = next(i for i, sql in enumerate(statements) if 'postings_lock_source_scope' in sql)
        refresh = next(i for i, sql in enumerate(statements) if 'FROM "postings_sourcescope"' in sql)
        self.assertLess(lock, refresh)

    def test_grouping_rejects_invalid_unselected_existing_contributor(self):
        self.ingest('three', [dict(RECORD, external_id=str(i)) for i in range(3)])
        rows = list(SourcePosting.objects.order_by('pk'))
        group([rows[0].pk, rows[1].pk], reason='Exact invented facts')
        SourcePosting.objects.filter(pk=rows[1].pk).update(validation_state='invalid')
        previous = list(SourcePosting.objects.order_by('pk').values_list('pk', 'job_id'))
        with self.assertRaisesMessage(CommandError, 'grouping_incompatible_existing_group'):
            group([rows[0].pk, rows[2].pk], reason='Invalid existing contributor must prevent merge')
        self.assertEqual(list(SourcePosting.objects.order_by('pk').values_list('pk', 'job_id')), previous)

    def test_review_requires_exact_evidence_and_resource_then_revokes_without_fetch(self):
        from indexing.operations import review
        manifest = {
            'scope_key': self.scope.scope_key, 'status': 'approved',
            'reviewed_method': self.auth.reviewed_method,
            'resource_scope': self.auth.resource_scope,
            'permitted_actions': self.auth.permitted_actions,
            'permitted_fields': self.auth.permitted_fields,
            'attribution': self.auth.attribution, 'retention': self.auth.retention,
            'evidence_reference': self.auth.evidence_reference,
            'valid_until': self.auth.valid_until.isoformat(),
        }
        for bad in (dict(manifest, evidence_reference='different evidence'),
                    dict(manifest, resource_scope=dict(self.auth.resource_scope, scope_key='other scope')),
                    dict(manifest, reviewed_method='greenhouse')):
            with self.assertRaises(CommandError):
                review(bad)
        self.assertEqual(SourceAuthorization.objects.filter(scope=self.scope).count(), 1)
        approved = review(manifest)
        self.assertEqual(approved.revision, 2)
        self.assertEqual(authorize(self.scope).pk, approved.pk)
        withdrawn = review(dict(manifest, status='revoked'))
        self.assertEqual(withdrawn.revision, 3)
        self.scope.refresh_from_db()
        self.integration.refresh_from_db()
        self.assertFalse(self.scope.enabled)
        self.assertFalse(self.integration.enabled)
        with patch('indexing.worker.fetch') as fetch:
            with self.assertRaises(CommandError):
                execute_source(self.scope.scope_key)
            fetch.assert_not_called()

    def discovery_approval(self):
        auth = self.auth
        auth.pk = None
        auth.revision = 2
        auth.reviewed_method = 'jsonld'
        auth.permitted_actions = [*auth.permitted_actions, 'discover']
        auth.save(force_insert=True)
        self.integration.adapter = 'jsonld'
        self.integration.save(update_fields=['adapter'])
        return auth

    def test_automated_discovery_is_rights_scoped_bounded_and_never_follows_candidates(self):
        hosts = ['careers.example.invalid']
        with patch('indexing.worker.fetch') as fetch:
            with self.assertRaisesMessage(CommandError, 'discovery_not_authorized'):
                execute_source(self.scope.scope_key, discovery_hosts=hosts)
            fetch.assert_not_called()
        self.discovery_approval()
        with patch('indexing.worker.fetch') as fetch:
            with self.assertRaises(CommandError):
                execute_source(self.scope.scope_key, discovery_hosts=['other.example.invalid'])
            fetch.assert_not_called()
        html = (b'<base href="https://other.example.invalid/">'
                b'<a href="/careers/team#jobs">Team</a><a href="/careers/team">Duplicate</a>'
                b'<a href="https://other.example.invalid/jobs">Not in scope</a>'
                b'<a href="javascript:alert(1)">Ignore</a>')
        with patch('indexing.worker.fetch', return_value=html) as fetch:
            self.assertEqual(execute_source(self.scope.scope_key, discovery_hosts=hosts), 1)
            fetch.assert_called_once()
            self.assertEqual(fetch.call_args.args, (self.integration.endpoint,))
        candidate = SourceCandidate.objects.get(scope=self.scope)
        self.assertEqual(candidate.url, 'https://careers.example.invalid/careers/team')
        self.assertEqual(candidate.evidence_reference, self.auth.evidence_reference)
        self.assertEqual(candidate.provider, 'unclassified')
        self.assertFalse(SourcePosting.objects.exists())
        self.assertFalse(IngestionRun.objects.exists())
        self.integration.refresh_from_db()
        self.assertEqual(self.integration.requests_today, 1)
        self.assertIsNone(self.integration.lease_token)
        with patch('indexing.worker.fetch') as fetch:
            self.assertIsNone(execute_source(self.scope.scope_key, discovery_hosts=hosts))
            fetch.assert_not_called()

    def test_automated_discovery_rechecks_revocation_after_document_fetch(self):
        self.discovery_approval()
        def withdrawn(*args, **kwargs):
            self.approval(self.scope, 'revoked', revision=3)
            return b'<a href="/careers">Careers</a>'
        with patch('indexing.worker.fetch', side_effect=withdrawn) as fetch:
            with self.assertRaisesMessage(CommandError, 'source_attempt_failed'):
                execute_source(self.scope.scope_key, discovery_hosts=['careers.example.invalid'])
            fetch.assert_called_once()
        self.assertFalse(SourceCandidate.objects.exists())
        self.integration.refresh_from_db()
        self.assertEqual(self.integration.consecutive_failures, 1)
        self.assertIsNone(self.integration.lease_token)

    def test_automated_discovery_candidate_overflow_rolls_back_all_candidates(self):
        self.discovery_approval()
        self.integration.max_records = 1
        self.integration.save(update_fields=['max_records'])
        with patch('indexing.worker.fetch', return_value=b'<a href="/a">A</a><a href="/b">B</a>'):
            with self.assertRaises(CommandError):
                execute_source(self.scope.scope_key, discovery_hosts=['careers.example.invalid'])
        self.assertFalse(SourceCandidate.objects.exists())

    def test_fetch_metric_never_claims_request_for_not_due_or_revoked_source(self):
        notifications = []
        self.integration.next_due_at = timezone.now() + timedelta(hours=1)
        self.integration.save(update_fields=['next_due_at'])
        with patch('indexing.worker.fetch') as fetch:
            self.assertIsNone(execute_source(self.scope.scope_key, on_fetch=lambda: notifications.append(True)))
            fetch.assert_not_called()
        self.assertEqual(notifications, [])
        self.approval(self.scope, 'revoked', revision=2)
        with patch('indexing.worker.fetch') as fetch:
            with self.assertRaises(CommandError):
                execute_source(self.scope.scope_key, on_fetch=lambda: notifications.append(True))
            fetch.assert_not_called()
        self.assertEqual(notifications, [])

    def test_fetch_metric_records_failed_transport_attempt_without_leaking_error(self):
        notifications = []
        with patch('indexing.worker.fetch', side_effect=TimeoutError('secret-input')):
            with self.assertRaisesMessage(CommandError, 'source_attempt_failed'):
                execute_source(self.scope.scope_key, on_fetch=lambda: notifications.append(True))
        self.assertEqual(notifications, [True])
        self.assertFalse(IngestionRun.objects.exists())
