from django.core.management.base import BaseCommand
from indexing.operations import read_manifest, discover

class Command(BaseCommand):
    help = 'Import explicit operator-supplied candidates only; use discover_source_worker for permission-gated automated discovery.'
    def add_arguments(self, parser):
        parser.add_argument('--scope-key', required=True)
        parser.add_argument('--manifest', required=True)
    def handle(self, *args, **options):
        count = discover(options['scope_key'], read_manifest(options['manifest']))
        self.stdout.write('Candidates added: ' + str(count))
