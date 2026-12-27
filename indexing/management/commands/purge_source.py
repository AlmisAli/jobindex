from django.core.management.base import BaseCommand
from jobindex.capabilities import require_isolated_environment
from indexing.operations import read_manifest, purge


class Command(BaseCommand):
    help = ('Permanently erase a disabled live source under its exact latest revoked/suspended/rejected '
            'delete disposition. Requires private ops identity and explicit manifest confirmation. '
            'Unlike expire_source, this removes source content, not only publication eligibility.')

    def add_arguments(self, parser):
        parser.add_argument('--manifest', required=True)

    def handle(self, *args, **options):
        require_isolated_environment('ops')
        count = purge(read_manifest(options['manifest']))
        self.stdout.write('Source postings permanently erased: ' + str(count))
