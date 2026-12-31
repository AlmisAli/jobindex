import json
import time
from django.core.management.base import BaseCommand
from django.db import connection
from jobindex.capabilities import require_isolated_environment
from postings.models import SourceScope
from indexing.models import WorkerIdentity, RemovalAudit
from indexing.security import identity, require_worker, deny
from indexing.worker import execute_source
from indexing.security import authorize
from indexing.reporting import run_metrics
from indexing.ingestion import expire_source

class Command(BaseCommand):
    help = 'Run the single source bound to the actual database login; never expands discovery.'
    def add_arguments(self, parser):
        parser.add_argument('--once', action='store_true')
        parser.add_argument('--scope-key')
        parser.add_argument('--local-file')
        parser.add_argument('--poll-seconds',type=int,default=30)
        parser.add_argument('--json', action='store_true', help='Bounded private one-attempt metrics; requires --once.')
    def handle(self, *args, **options):
        require_isolated_environment('worker')
        if options['json'] and not options['once']:
            deny('json_requires_once')
        if not 5 <= options['poll_seconds'] <= 300:
            deny('poll_bound')
        if options['scope_key']:
            scope = SourceScope.objects.get(scope_key=options['scope_key'])
        else:
            role, _ = identity()
            binding = WorkerIdentity.objects.select_related('scope').filter(db_role=role).first()
            if not binding:
                deny('worker_binding_required')
            scope = binding.scope
        require_worker(scope)
        if options['json']:
            try:
                authorization = authorize(scope)
            except Exception:
                self.stdout.write(json.dumps({'status': 'permission_skipped', 'attempted': False,
                    'reason': 'authorization_or_enabled_integration_required'}))
                return
            attempted = []
            try:
                run = execute_source(scope.scope_key, local_file=options['local_file'],
                    on_fetch=lambda: attempted.append(True))
                report = run_metrics(run) if run else {'status': 'not_due', 'attempted': False}
                if run:
                    report['snapshot_closed'] = RemovalAudit.objects.filter(run=run, reason='verified_complete').count()
                if isinstance(authorization.retention.get('expiration'), dict) and 'remove' in authorization.permitted_actions:
                    try:
                        report['expired'] = expire_source(scope)
                    except Exception:
                        report['expiration_error'] = 'expiration_refused_or_failed'
            except Exception:
                report = {'status': 'failed', 'attempted': bool(attempted), 'reason': 'source_attempt_refused_or_failed'}
            self.stdout.write(json.dumps(report))
            return
        while True:
            try:
                run = execute_source(scope.scope_key,local_file=options['local_file'])
                if run:
                    self.stdout.write('Run ' + str(run.pk) + ': ' + run.outcome)
                elif options['once']:
                    self.stdout.write('Not due or leased; no request performed.')
            except Exception:
                # No exception diagnostics can contain endpoints/credentials/input content.
                if options['once']:
                    deny('source_worker_failed')
                self.stderr.write('Source attempt refused or failed; inspect private status.')
                connection.close()
            if options['once']:
                return
            time.sleep(options['poll_seconds'])
