from django.core.management.base import BaseCommand
from indexing.grouping import group

class Command(BaseCommand):
    help = 'Audit exact live source-preserving merge, or explicitly split selected postings.'
    def add_arguments(self, parser):
        parser.add_argument('--posting',type=int,nargs='+',required=True)
        parser.add_argument('--reason',required=True)
        parser.add_argument('--unmerge',action='store_true')
    def handle(self, *args, **options):
        audit = group(options['posting'],reason=options['reason'],unmerge=options['unmerge'])
        self.stdout.write('Grouping audit: ' + str(audit.pk))
