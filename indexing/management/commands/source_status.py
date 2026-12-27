import json
from django.core.management.base import BaseCommand
from indexing.security import require_ops
from indexing.models import SourceIntegration
from postings.models import SourceAuthorization

class Command(BaseCommand):
    help = 'Show private bounded source state without URLs, credentials or approval evidence.'
    def add_arguments(self, parser):
        parser.add_argument('--scope-key')
        parser.add_argument('--limit', type=int, default=100)
    def handle(self, *args, **options):
        require_ops()
        if not 1 <= options['limit'] <= 100:
            from indexing.security import deny
            deny('status_limit')
        rows = SourceIntegration.objects.select_related('scope').order_by('pk')
        if options['scope_key']:
            rows = rows.filter(scope__scope_key=options['scope_key'])
        for row in rows[:options['limit']]:
            auth = SourceAuthorization.objects.filter(scope=row.scope).order_by('-revision').first()
            self.stdout.write(json.dumps(dict(scope_key=row.scope.scope_key, enabled=row.enabled and row.scope.enabled,
                adapter=row.adapter, decision=auth.status if auth else 'unverified', revision=auth.revision if auth else None,
                valid_until=str(auth.valid_until) if auth else None, next_due_at=str(row.next_due_at),
                failures=row.consecutive_failures,requests_today=row.requests_today,last_error=row.last_error,last_run=row.last_run_id)))
