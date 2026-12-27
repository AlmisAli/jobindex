from django.core.management.base import BaseCommand
from jobindex.capabilities import require_isolated_environment
from postings.models import SourceScope
from indexing.ingestion import expire_source
from indexing.security import deny

class Command(BaseCommand):
    help = 'Apply explicit approved source expiration policy with per-posting audit.'
    def add_arguments(self, parser):
        parser.add_argument('--scope-key',required=True)
        parser.add_argument('--limit',type=int,default=100)
    def handle(self, *args, **options):
        require_isolated_environment('worker')
        if not 1 <= options['limit'] <= 100:
            deny('expiration_bound')
        count=expire_source(SourceScope.objects.get(scope_key=options['scope_key']),max_records=options['limit'])
        self.stdout.write('Expired observations: ' + str(count))
