from django.core.management.base import BaseCommand
from indexing.operations import read_manifest, review

class Command(BaseCommand):
    help = 'Append an evidence-backed source rights decision; requires private ops identity.'
    def add_arguments(self, parser):
        parser.add_argument('--manifest', required=True)
    def handle(self, *args, **options):
        auth = review(read_manifest(options['manifest']))
        self.stdout.write('Recorded decision revision: ' + str(auth.revision))
