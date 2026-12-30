"""One actual database login, one source, one bounded request per scheduled attempt."""
import json
import os
import uuid
from datetime import timedelta
from pathlib import Path
from urllib.parse import urlsplit
from django.db import connection, transaction
from django.utils import timezone
from postings.models import SourceScope
from postings.validation import FixtureError
from .models import SourceIntegration, SourceCandidate
from .security import require_worker, authorize, url_validator, deny
from .transport import fetch, SourceRateLimited
from .parsers import parse, parse_candidates
from .ingestion import ingest_live, apply_removals
from postings.publication import _hosts


ADAPTERS = {'licensed_json', 'greenhouse', 'lever', 'jsonld', 'jobicy'}


def validate_integration(integration):
    c = integration.configuration
    if integration.adapter not in ADAPTERS or not isinstance(c, dict):
        deny('unsupported_adapter')
    allowed = {'employer_name', 'authoritative_snapshot', 'removal_mode', 'removal_policy_reference',
               'local_file', 'secret_env', 'method_reference', 'rights_reference'}
    if set(c) - allowed or not all(isinstance(c.get(k), str) and c[k].strip() for k in ('employer_name', 'method_reference', 'rights_reference')):
        deny('manifest_configuration')
    if (not isinstance(integration.endpoint, str)
            or any(not isinstance(c[key], str) or not c[key].strip()
                   for key in ('local_file', 'secret_env', 'removal_mode', 'removal_policy_reference') if key in c)):
        deny('manifest_configuration')
    if type(c.get('authoritative_snapshot', False)) is not bool:
        deny('snapshot_policy')
    if c.get('removal_mode', 'none') not in ('none', 'verified_complete'):
        deny('removal_policy')
    if c.get('removal_mode') == 'verified_complete' and (not c.get('authoritative_snapshot') or not c.get('removal_policy_reference')):
        deny('removal_policy')
    for name, low, high in [('interval_seconds', 60, 604800), ('max_bytes', 1024, 262144),
                            ('max_records', 1, 100), ('timeout_seconds', 1, 30),
                            ('daily_request_limit', 1, 10000), ('max_attempts', 1, 8), ('lease_seconds', 60, 3600)]:
        value = getattr(integration, name)
        if type(value) is not int or not low <= value <= high:
            deny('manifest_bounds')
    if c.get('secret_env') and (not isinstance(c['secret_env'], str) or not c['secret_env'].startswith('JOBINDEX_SOURCE_') or not c['secret_env'].replace('_', '').isalnum()):
        deny('secret_name')
    if c.get('local_file'):
        if integration.adapter != 'licensed_json' or not Path(c['local_file']).is_absolute() or integration.endpoint:
            deny('local_file_manifest')
    else:
        if (len(integration.endpoint) > 2048 or '\\' in integration.endpoint
                or any(ord(ch) < 33 or ord(ch) > 126 for ch in integration.endpoint)):
            deny('endpoint_policy')
        try:
            parts = urlsplit(integration.endpoint)
            port = parts.port
        except ValueError:
            deny('endpoint_policy')
        if parts.scheme != 'https' or not parts.hostname or port not in (None, 443) or parts.fragment or parts.username or parts.password:
            deny('endpoint_policy')
        if integration.adapter == 'greenhouse':
            if parts.hostname != 'boards-api.greenhouse.io' or not parts.path.startswith('/v1/boards/') or not parts.path.endswith('/jobs') or parts.query != 'content=true' or len(parts.path.split('/')) != 5 or not parts.path.split('/')[3]:
                deny('greenhouse_endpoint')
        if integration.adapter == 'lever':
            if parts.hostname not in ('api.lever.co', 'api.eu.lever.co') or not parts.path.startswith('/v0/postings/') or len(parts.path.split('/')) != 4 or not parts.path.split('/')[-1] or parts.query != 'mode=json':
                deny('lever_endpoint')
        if integration.adapter == 'jobicy':
            # The free remote feed is a bounded discovery window, never a full snapshot.
            if integration.endpoint != 'https://jobicy.com/api/jobs?count=10&geo=canada&industry=engineering,data-science,cybersecurity':
                deny('jobicy_endpoint')
            if (c.get('authoritative_snapshot', False) or c.get('removal_mode', 'none') != 'none'
                    or c.get('secret_env') or integration.max_records != 10
                    or integration.interval_seconds < 3600 or integration.daily_request_limit > 24):
                deny('jobicy_feed_policy')

def execute_source(scope_key, local_file=None, *, discovery_hosts=None, on_fetch=None):
    scope = SourceScope.objects.get(scope_key=scope_key)
    require_worker(scope)
    authorization = authorize(scope)
    if discovery_hosts is not None:
        if (not _hosts(discovery_hosts, required=True)
                or not set(discovery_hosts) <= set(authorization.resource_scope['source_hosts'])
                or 'discover' not in authorization.permitted_actions
                or 'source_url' not in authorization.permitted_fields):
            deny('discovery_not_authorized')
    token = uuid.uuid4()
    now = timezone.now()
    with transaction.atomic():
        with connection.cursor() as cursor:
            cursor.execute('SELECT pg_advisory_xact_lock(%s)', [scope.pk])
        authorize(scope, authorization.pk)
        integration = SourceIntegration.objects.select_for_update().get(scope=scope)
        validate_integration(integration)
        if discovery_hosts is not None and (integration.adapter != 'jsonld' or integration.configuration.get('local_file')):
            deny('discovery_html_endpoint_required')
        if not integration.enabled:
            deny('integration_disabled')
        if integration.next_due_at > now or (integration.lease_until and integration.lease_until > now):
            return None
        if integration.quota_day != now.date():
            integration.quota_day, integration.requests_today = now.date(), 0
        if integration.requests_today >= integration.daily_request_limit:
            deny('daily_quota')
        if integration.consecutive_failures >= integration.max_attempts:
            deny('retry_exhausted_requires_review')
        integration.lease_token = token
        integration.lease_until = now + timedelta(seconds=integration.lease_seconds)
        integration.requests_today += 1
        integration.save(update_fields=['quota_day', 'requests_today', 'lease_token', 'lease_until'])
    run = None
    try:
        authorization = authorize(scope, authorization.pk)
        if authorization.reviewed_method != integration.adapter:
            deny('method_not_approved')
        configured_file = integration.configuration.get('local_file')
        if configured_file:
            if local_file is None or Path(local_file).resolve() != Path(configured_file).resolve():
                deny('explicit_approved_local_file_required')
            if on_fetch:
                on_fetch()
            with Path(configured_file).open('rb') as stream:
                payload = stream.read(integration.max_bytes + 1)
            if len(payload) > integration.max_bytes:
                deny('input_size')
        else:
            if local_file is not None:
                deny('local_file_not_approved')
            url_validator(authorization)(integration.endpoint, kind='source')
            headers = {}
            secret_name = integration.configuration.get('secret_env')
            if secret_name:
                secret = os.environ.get(secret_name)
                if not secret or any(ord(c) < 32 or ord(c) > 126 for c in secret):
                    deny('source_credential_required')
                headers['Authorization'] = 'Bearer ' + secret
            # Authorize immediately before a network request; never inherit proxy configuration.
            authorize(scope, authorization.pk)
            if on_fetch:
                on_fetch()
            payload = fetch(integration.endpoint, max_bytes=integration.max_bytes,
                            timeout=integration.timeout_seconds, headers=headers)
        if discovery_hosts is None:
            envelope = parse(integration.adapter, payload, integration.configuration,
                             max_records=integration.max_records, endpoint=integration.endpoint)
            if not integration.configuration.get('authoritative_snapshot'):
                envelope['coverage'] = 'partial'
            canonical = json.dumps(envelope, ensure_ascii=True, default=str).encode('utf-8')
            if len(canonical) > 262144:
                deny('normalized_input_size')
        else:
            candidates = parse_candidates(payload, endpoint=integration.endpoint,
                allowed_hosts=discovery_hosts, max_records=integration.max_records)
        def check_lease():
            current = SourceIntegration.objects.select_for_update().get(pk=integration.pk)
            if (not current.enabled or current.lease_token != token or not current.lease_until
                    or current.lease_until <= timezone.now()
                    or current.configuration != integration.configuration
                    or current.endpoint != integration.endpoint or current.adapter != integration.adapter):
                deny('lease_expired_or_configuration_changed')
        if discovery_hosts is None:
            run = ingest_live(scope_key, str(token), canonical, authorization.pk, before_write=check_lease)
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute('SELECT pg_advisory_xact_lock(%s)', [scope.pk])
            current_auth = authorize(scope, authorization.pk)
            check_lease()
            if discovery_hosts is None:
                apply_removals(scope, run, integration)
            else:
                if ('discover' not in current_auth.permitted_actions
                        or 'source_url' not in current_auth.permitted_fields
                        or not set(discovery_hosts) <= set(current_auth.resource_scope['source_hosts'])):
                    deny('discovery_not_authorized')
                added = sum(SourceCandidate.objects.get_or_create(scope=scope, url=url,
                    defaults={'provider': 'unclassified', 'evidence_reference': current_auth.evidence_reference})[1]
                    for url in candidates)
    except BaseException as error:
        with transaction.atomic():
            current = SourceIntegration.objects.select_for_update().get(pk=integration.pk)
            if current.lease_token == token:
                current.consecutive_failures += 1
                delay = min(86400, 60 * 2 ** min(current.consecutive_failures, 10))
                if integration.adapter == 'jobicy':
                    delay = max(delay, integration.interval_seconds)
                current.next_due_at = timezone.now() + timedelta(seconds=delay)
                if isinstance(error, SourceRateLimited) and error.retry_at is not None:
                    current.next_due_at = max(current.next_due_at, error.retry_at)
                current.last_error = 'source_attempt_failed'
                current.lease_until = current.lease_token = None
                current.save(update_fields=['consecutive_failures', 'next_due_at', 'last_error', 'lease_until', 'lease_token'])
        # Never leak URL, credentials, file path, input content or backend exception details.
        deny('source_attempt_failed')
    with transaction.atomic():
        current = SourceIntegration.objects.select_for_update().get(pk=integration.pk)
        if current.lease_token != token:
            deny('lease_lost')
        if run is not None:
            current.last_run = run
        current.last_error = ''
        current.consecutive_failures = 0
        current.next_due_at = timezone.now() + timedelta(seconds=current.interval_seconds)
        current.lease_until = current.lease_token = None
        current.save(update_fields=['last_run', 'last_error', 'consecutive_failures', 'next_due_at', 'lease_until', 'lease_token'])
    return added if discovery_hosts is not None else run
