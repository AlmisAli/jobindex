from django.core.management.base import BaseCommand
from jobindex.capabilities import require_isolated_environment
from indexing.operations import read_manifest
from indexing.security import deny
from indexing.worker import execute_source
from postings.publication import _hosts


class Command(BaseCommand):
    help = 'Fetch one rights-approved careers HTML endpoint and store scoped candidate links; never follow or enable candidates.'

    def add_arguments(self, parser):
        parser.add_argument('--scope-key', required=True)
        parser.add_argument('--manifest', required=True)

    def handle(self, *args, **options):
        require_isolated_environment('worker')
        manifest = read_manifest(options['manifest'])
        if (set(manifest) != {'scope_key', 'allowed_hosts'}
                or manifest['scope_key'] != options['scope_key']
                or not _hosts(manifest['allowed_hosts'], required=True)):
            deny('discovery_scope')
        count = execute_source(options['scope_key'], discovery_hosts=manifest['allowed_hosts'])
        if count is None:
            self.stdout.write('Not due or leased; no request performed.')
        else:
            self.stdout.write('Candidates added: ' + str(count))
