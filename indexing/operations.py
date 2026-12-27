"""Explicit operator manifests. Candidates and provider names convey no authority."""
import json
from django.db import connection, transaction
from django.utils import timezone
from postings.models import SourceScope, SourceAuthorization
from postings.validation import _pairs, _constant, _depth
from postings.publication import _safe_url, _hosts, _publication_policy, _attribution
from .models import SourceIntegration, WorkerIdentity, SourceCandidate
from .security import require_ops, deny
from .worker import validate_integration


def read_manifest(path):
    with open(path, 'rb') as stream:
        payload = stream.read(262145)
    if len(payload) > 262144:
        deny('manifest_size')
    try:
        result = json.loads(payload, object_pairs_hook=_pairs, parse_constant=_constant)
        _depth(result)
    except (ValueError, UnicodeError, RecursionError):
        deny('manifest_json')
    if not isinstance(result, dict):
        deny('manifest_object')
    return result


def configure(manifest):
    require_ops()
    required = {'scope_key', 'provider', 'tenant', 'region', 'adapter', 'endpoint', 'configuration', 'budgets'}
    if (not isinstance(manifest, dict) or not required <= set(manifest)
            or set(manifest) - required - {'worker_role'}
            or not all(isinstance(manifest[k], str) and 0 < len(manifest[k]) <= limit
                       for k, limit in [('scope_key',160),('provider',80),('tenant',160)])
            or (manifest['region'] is not None
                and (not isinstance(manifest['region'], str) or not 1 <= len(manifest['region']) <= 40))):
        deny('configure_manifest')
    budget_keys = {'interval_seconds','max_bytes','max_records','timeout_seconds','daily_request_limit','max_attempts','lease_seconds'}
    if not isinstance(manifest['budgets'], dict) or set(manifest['budgets']) != budget_keys:
        deny('explicit_budgets_required')
    values = {k: manifest[k] for k in ('adapter','endpoint','configuration')}
    values.update(manifest['budgets'])
    proposed = SourceIntegration(**values)
    validate_integration(proposed)
    with transaction.atomic():
        existing = SourceScope.objects.filter(scope_key=manifest['scope_key']).values_list('pk', flat=True).first()
        if existing is not None:
            with connection.cursor() as cursor:
                cursor.execute('SELECT pg_advisory_xact_lock(%s)', [existing])
        scope = SourceScope.objects.select_for_update().filter(scope_key=manifest['scope_key']).first()
        if scope:
            if (scope.kind,scope.provider,scope.tenant,scope.region) != ('live',manifest['provider'],manifest['tenant'],manifest['region']):
                deny('immutable_scope_identity')
            scope.enabled = False
            scope.save(update_fields=['enabled'])
        else:
            scope = SourceScope.objects.create(scope_key=manifest['scope_key'],kind='live',provider=manifest['provider'],tenant=manifest['tenant'],region=manifest['region'])
        if 'worker_role' in manifest:
            expected_role = 'jobindex_source_' + str(scope.pk)
            if (manifest['worker_role'] != expected_role
                    or not WorkerIdentity.objects.filter(scope=scope, db_role=expected_role).exists()):
                deny('privileged_worker_provisioning_required')
        SourceIntegration.objects.update_or_create(scope=scope, defaults={**values, 'enabled':False,'consecutive_failures':0,'last_error':'','lease_token':None,'lease_until':None,'next_due_at':timezone.now()})
    return scope


def review(manifest):
    actor = require_ops()
    required = {'scope_key','status','reviewed_method','resource_scope','permitted_actions','permitted_fields','attribution','retention','evidence_reference','valid_until'}
    if not isinstance(manifest, dict) or set(manifest) != required:
        deny('review_manifest')
    from postings.validation import timestamp
    valid_until = timestamp(manifest['valid_until'])
    if manifest['status'] not in {'approved','rejected','suspended','revoked'}:
        deny('review_status')
    if not isinstance(manifest['evidence_reference'], str) or not manifest['evidence_reference'].strip():
        deny('rights_evidence_required')
    for name in ('permitted_actions','permitted_fields'):
        if not isinstance(manifest[name], list) or not all(isinstance(v,str) for v in manifest[name]):
            deny('review_arrays')
    with transaction.atomic():
        scope_id = SourceScope.objects.values_list('pk', flat=True).get(scope_key=manifest['scope_key'], kind='live')
        with connection.cursor() as cursor:
            cursor.execute('SELECT pg_advisory_xact_lock(%s)', [scope_id])
        scope = SourceScope.objects.select_for_update().get(scope_key=manifest['scope_key'], kind='live')
        integration = SourceIntegration.objects.select_for_update().get(scope=scope)
        if manifest['status'] == 'approved':
            validate_integration(integration)
            resource = manifest['resource_scope']
            if (not isinstance(resource,dict) or set(resource) != {'scope_key','application_hosts','source_hosts'} or resource['scope_key'] != scope.scope_key
                    or not _hosts(resource['application_hosts'],required=True) or not _hosts(resource['source_hosts'],required=True)
                    or not _publication_policy(manifest['retention']) or not _attribution(manifest['attribution'])
                    or not {'fetch','store','normalize'} <= set(manifest['permitted_actions'])
                    or manifest['reviewed_method'] != integration.adapter
                    or manifest['evidence_reference'] != integration.configuration['rights_reference']
                    or not valid_until or valid_until <= timezone.now()):
                deny('approval_contract')
            if integration.endpoint and not _safe_url(integration.endpoint,resource['source_hosts']):
                deny('endpoint_not_approved')
        latest = SourceAuthorization.objects.filter(scope=scope).order_by('-revision').first()
        values = {k:manifest[k] for k in required - {'scope_key','valid_until'}}
        auth = SourceAuthorization.objects.create(scope=scope,revision=latest.revision+1 if latest else 1,
            approver_role=actor,decision_at=timezone.now(),valid_until=valid_until,**values)
        scope.enabled = manifest['status'] == 'approved'
        scope.save(update_fields=['enabled'])
        integration.enabled = scope.enabled
        integration.consecutive_failures = 0
        integration.next_due_at = timezone.now()
        integration.save(update_fields=['enabled','consecutive_failures','next_due_at'])
    return auth


def discover(scope_key, manifest):
    require_ops()
    scope = SourceScope.objects.get(scope_key=scope_key,kind='live')
    # Exact scope and explicit host set, provided on every discovery invocation. No requests.
    if set(manifest) != {'scope_key','allowed_hosts','candidates'} or manifest['scope_key'] != scope_key or not _hosts(manifest['allowed_hosts'],required=True):
        deny('discovery_scope')
    rows = manifest['candidates']
    if not isinstance(rows,list) or len(rows)>100:
        deny('discovery_limit')
    for row in rows:
        if (not isinstance(row,dict) or set(row) != {'url','provider','evidence_reference'} or not _safe_url(row['url'],manifest['allowed_hosts'])
                or not isinstance(row['provider'],str) or not 1<=len(row['provider'])<=80
                or not isinstance(row['evidence_reference'],str) or not 1<=len(row['evidence_reference'])<=4000):
            deny('discovery_candidate')
    with transaction.atomic():
        return sum(SourceCandidate.objects.get_or_create(scope=scope,url=row['url'],defaults={k:row[k] for k in ('provider','evidence_reference')})[1] for row in rows)


def purge(manifest):
    """Destructive rights disposition, distinct from expiration/closure.

    The private metadata boundary never reads source bodies or issues DELETE.
    PostgreSQL rechecks the complete disposition and performs the erasure through
    an ops-only security-definer function; audits and source history are retained.
    """
    from django.db import connection, DatabaseError
    require_ops()
    expected = {'scope_key', 'authorization_revision', 'policy_reference', 'confirm_scope_key'}
    if (not isinstance(manifest, dict) or set(manifest) != expected
            or not isinstance(manifest['scope_key'], str) or not 1 <= len(manifest['scope_key']) <= 160
            or manifest['confirm_scope_key'] != manifest['scope_key']
            or type(manifest['authorization_revision']) is not int or manifest['authorization_revision'] <= 0
            or not isinstance(manifest['policy_reference'], str)
            or not 1 <= len(manifest['policy_reference']) <= 4000
            or not manifest['policy_reference'].strip()):
        deny('purge_manifest_confirmation')
    try:
        with transaction.atomic():
            identity = SourceScope.objects.only('id').filter(scope_key=manifest['scope_key']).first()
            if not identity:
                deny('purge_disabled_live_scope_required')
            # Match ingestion's session lock before touching registry row locks:
            # the reverse order can deadlock with an in-flight Job scope FK.
            with connection.cursor() as cursor:
                cursor.execute('SELECT pg_advisory_xact_lock(%s)', [identity.pk])
            scope = SourceScope.objects.select_for_update().get(pk=identity.pk)
            if not scope or scope.kind != 'live' or scope.enabled:
                deny('purge_disabled_live_scope_required')
            latest = SourceAuthorization.objects.filter(scope=scope).order_by('-revision').first()
            if (not latest or latest.revision != manifest['authorization_revision']
                    or latest.status not in {'revoked', 'suspended', 'rejected'}
                    or not isinstance(latest.retention, dict)
                    or latest.retention.get('disposition') != {
                        'action': 'delete', 'policy_reference': manifest['policy_reference']}):
                deny('purge_exact_disposition_required')
            with connection.cursor() as cursor:
                cursor.execute('SELECT public.postings_purge_source(%s, %s, %s)',
                               [scope.pk, latest.pk, manifest['policy_reference']])
                removed = cursor.fetchone()[0]
            if type(removed) is not int or removed < 0:
                deny('purge_result_invalid')
            return removed
    except DatabaseError:
        deny('purge_database_refused')
