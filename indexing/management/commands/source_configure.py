from django.core.management.base import BaseCommand
from indexing.operations import read_manifest, configure

class Command(BaseCommand):
    help = 'Privately configure one disabled exact source from a manifest; never approves it.'
    def add_arguments(self, parser):
        parser.add_argument('--manifest', required=True)
    def handle(self, *args, **options):
        scope = configure(read_manifest(options['manifest']))
        self.stdout.write('Configured disabled scope: ' + scope.scope_key)
