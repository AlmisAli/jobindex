"""Private capability checks. Database RLS is an additional, independent boundary."""
from django.core.management.base import CommandError
from django.db import connection
from django.utils import timezone
from postings.models import SourceAuthorization
from postings.publication import _safe_url, _hosts, _publication_policy, _attribution, PUBLIC_FIELDS
from postings.validation import FixtureError
from .models import WorkerIdentity, SourceIntegration


def deny(code):
    raise CommandError('Source operation refused: ' + code + '.')


def identity():
    if connection.vendor != 'postgresql':
        deny('postgresql_required')
    with connection.cursor() as cursor:
        cursor.execute('SELECT session_user, current_user, current_database()')
        session, current, database = cursor.fetchone()
    if current != session:
        deny('changed_database_role')
    return session, database


def require_ops():
    role, database = identity()
    if role != 'jobindex_ops' and not (role == 'jobindex_migrator' and database == 'jobindex_test'):
        deny('operations_identity_required')
    return role


def require_worker(scope):
    role, database = identity()
    if role == 'jobindex_migrator' and database == 'jobindex_test':
        return role
    if not WorkerIdentity.objects.filter(scope=scope, db_role=role).exists():
        deny('worker_scope_identity')
    return role


def authorize(scope, expected_id=None):
    if connection.in_atomic_block:
        # The capability-scoped definer locks registry metadata without granting
        # source workers UPDATE privileges on the registry. Always Scope first.
        with connection.cursor() as cursor:
            cursor.execute('SELECT public.postings_lock_source_scope(%s)', [scope.pk])
    scope.refresh_from_db()
    if not scope.enabled or scope.kind != 'live':
        deny('scope_not_enabled_live')
    auth = SourceAuthorization.objects.filter(scope=scope).order_by('-revision').first()
    now = timezone.now()
    if (not auth or auth.status != 'approved' or not auth.decision_at or auth.decision_at > now
            or not auth.valid_until or auth.valid_until <= now
            or not auth.evidence_reference.strip() or not auth.approver_role
            or not isinstance(auth.permitted_actions, list) or not all(isinstance(v, str) for v in auth.permitted_actions)
            or not isinstance(auth.permitted_fields, list) or not all(isinstance(v, str) for v in auth.permitted_fields)
            or not {'fetch', 'store', 'normalize'} <= set(auth.permitted_actions)
            or (expected_id is not None and auth.pk != expected_id)):
        deny('authorization_required')
    resource = auth.resource_scope
    if (not isinstance(resource, dict) or set(resource) != {'scope_key', 'application_hosts', 'source_hosts'}
            or resource['scope_key'] != scope.scope_key
            or not _hosts(resource['application_hosts'], required=True)
            or not _hosts(resource['source_hosts'], required=True)
            or not _publication_policy(auth.retention) or not _attribution(auth.attribution)):
        deny('authorization_contract')
    integration = SourceIntegration.objects.filter(scope=scope, enabled=True).first()
    if (not integration or auth.reviewed_method != integration.adapter
            or not isinstance(integration.configuration, dict)
            or integration.configuration.get('rights_reference') != auth.evidence_reference):
        deny('reviewed_manifest_required')
    return auth


def require_record_fields(auth, raw):
    if isinstance(raw, dict):
        fields = set(raw) & PUBLIC_FIELDS
        if not fields <= set(auth.permitted_fields):
            deny('storage_fields_not_permitted')


def url_validator(auth):
    def validate(value, nullable=False, kind='application'):
        if value is None and nullable:
            return None
        hosts = auth.resource_scope['application_hosts' if kind == 'application' else 'source_hosts']
        if not _safe_url(value, hosts):
            raise FixtureError('source_url_policy')
        return value
    return validate
