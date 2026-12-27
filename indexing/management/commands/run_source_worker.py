import time
from django.core.management.base import BaseCommand
from django.db import connection
from jobindex.capabilities import require_isolated_environment
from postings.models import SourceScope
from indexing.models import WorkerIdentity
from indexing.security import identity, require_worker, deny
from indexing.worker import execute_source

class Command(BaseCommand):
    help = 'Run the single source bound to the actual database login; never expands discovery.'
    def add_arguments(self, parser):
        parser.add_argument('--once', action='store_true')
        parser.add_argument('--scope-key')
        parser.add_argument('--local-file')
        parser.add_argument('--poll-seconds',type=int,default=30)
    def handle(self, *args, **options):
        require_isolated_environment('worker')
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
