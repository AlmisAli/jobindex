"""Live ingestion reuses synthetic per-record normalization/upsert/checkpoints, not its entry point."""
import hashlib
from datetime import timedelta
from django.db import connection, transaction
from django.utils import timezone
from postings.models import IngestionRun, SourceScope, SourcePosting
from postings.ingestion import _apply_record, _count_error
from postings.validation import POLICY_VERSION, parse_envelope, text
from .security import authorize, require_worker, url_validator, deny, require_record_fields
from .models import RemovalAudit

LIVE_NORMALIZER_VERSION = 'live-normalizer-v1'


def ingest_live(scope_key, run_key, payload, authorization_id, observed_at=None, *, before_write=None):
    if connection.in_atomic_block or not connection.get_autocommit():
        deny('outer_transaction_forbidden')
    text(scope_key, 160)
    text(run_key, 120)
    if observed_at is not None and (not hasattr(observed_at, 'tzinfo') or timezone.is_naive(observed_at)):
        deny('observation_time')
    envelope = parse_envelope(payload)
    identities = [row.get('external_id') for row in envelope['records'] if isinstance(row, dict)]
    if any(not isinstance(value, str) for value in identities) or len(set(identities)) != len(identities):
        deny('duplicate_or_invalid_snapshot_identity')
    scope = SourceScope.objects.get(scope_key=scope_key)
    require_worker(scope)
    auth = authorize(scope, authorization_id)
    digest = hashlib.sha256(payload).hexdigest()
    locked, run, active = False, None, False
    try:
        with connection.cursor() as cursor:
            cursor.execute('SELECT pg_try_advisory_lock(%s)', [scope.pk])
            locked = cursor.fetchone()[0]
        if not locked:
            deny('scope_busy')
        with transaction.atomic():
            authorize(scope, authorization_id)
            if before_write:
                before_write()
            run = IngestionRun.objects.select_for_update().filter(scope=scope, run_key=run_key).first()
            if run:
                if (run.input_digest != digest or run.authorization_id != auth.pk
                        or run.normalizer_version != LIVE_NORMALIZER_VERSION or run.policy_version != POLICY_VERSION
                        or (observed_at is not None and run.observed_at != observed_at)):
                    deny('run_mismatch')
                if run.outcome in ('succeeded', 'partial', 'cancelled'):
                    return run
            else:
                run = IngestionRun.objects.create(scope=scope, run_key=run_key, input_digest=digest,
                    authorization=auth, observed_at=observed_at or timezone.now(), coverage=envelope['coverage'],
                    total_count=len(envelope['records']), normalizer_version=LIVE_NORMALIZER_VERSION, policy_version=POLICY_VERSION)
            run.outcome, run.finished_at = 'running', None
            run.save(update_fields=['outcome', 'finished_at'])
        active = True
        for index in range(run.next_index, len(envelope['records'])):
            with transaction.atomic():
                require_worker(scope)
                current = authorize(scope, authorization_id)
                require_record_fields(current, envelope['records'][index])
                if before_write:
                    before_write()
                run = IngestionRun.objects.select_for_update(of=('self',)).select_related('scope').get(pk=run.pk)
                _apply_record(run, envelope['records'][index], url_validator=url_validator(current))
                run.next_index = index + 1
                run.save()
        with transaction.atomic():
            authorize(scope, authorization_id)
            if before_write:
                before_write()
            run.outcome = 'partial' if run.rejected_count or run.coverage != 'complete' else 'succeeded'
            if run.rejected_count:
                run.coverage = 'partial'
            run.finished_at = timezone.now()
            run.save(update_fields=['outcome', 'coverage', 'finished_at'])
        return run
    except BaseException:
        if run and active:
            try:
                with transaction.atomic():
                    failed = IngestionRun.objects.select_for_update().get(pk=run.pk)
                    failed.outcome, failed.finished_at = 'failed', timezone.now()
                    _count_error(failed, 'interrupted')
                    failed.save(update_fields=['outcome', 'finished_at', 'error_codes'])
            except Exception:
                connection.close()
        raise
    finally:
        if locked:
            try:
                with connection.cursor() as cursor:
                    cursor.execute('SELECT pg_advisory_unlock(%s)', [scope.pk])
            except Exception:
                connection.close()


def apply_removals(scope, run, integration):
    """Only explicit, reviewed authoritative snapshots can close missing source facts."""
    require_worker(scope)
    integration.refresh_from_db()
    run.refresh_from_db()
    config = integration.configuration
    if config.get('removal_mode') != 'verified_complete':
        return 0
    auth = authorize(scope, run.authorization_id)
    if ('remove' not in auth.permitted_actions or not config.get('authoritative_snapshot')
            or run.outcome != 'succeeded' or run.coverage != 'complete' or run.rejected_count
            or run.scope_id != scope.pk or integration.scope_id != scope.pk
            or config.get('removal_policy_reference') != auth.retention['publication']['removal_policy_reference']):
        deny('removal_not_authorized')
    changed = 0
    with transaction.atomic():
        with connection.cursor() as cursor:
            cursor.execute('SELECT pg_advisory_xact_lock(%s)', [scope.pk])
        require_worker(scope)
        authorize(scope, auth.pk)
        # A newer observation must never be closed by an older snapshot.
        rows = SourcePosting.objects.select_for_update().filter(scope=scope, source_state='open',
            last_observed_at__lte=run.observed_at).exclude(latest_valid_run=run).order_by('pk')[:integration.max_records + 1]
        rows = list(rows)
        if len(rows) > integration.max_records:
            deny('removal_bound')
        for posting in rows:
            authorize(scope, auth.pk)
            posting.source_state = 'closed'
            posting.save(update_fields=['source_state'])
            RemovalAudit.objects.create(scope=scope, run=run, posting=posting,
                policy_reference=config['removal_policy_reference'], reason='verified_complete')
            changed += 1
    return changed


def expire_source(scope, *, max_records=100):
    """Explicit audited expiration; public freshness already hides aged observations."""
    if type(max_records) is not int or not 1 <= max_records <= 100:
        deny('expiration_bound')
    require_worker(scope)
    auth = authorize(scope)
    policy = auth.retention.get('expiration')
    if (not isinstance(policy, dict) or set(policy) != {'after_seconds', 'policy_reference'}
            or type(policy['after_seconds']) is not int or policy['after_seconds'] <= 0
            or not isinstance(policy['policy_reference'], str) or not policy['policy_reference'].strip()
            or 'remove' not in auth.permitted_actions):
        deny('expiration_not_authorized')
    cutoff = timezone.now() - timedelta(seconds=policy['after_seconds'])
    with transaction.atomic():
        with connection.cursor() as cursor:
            cursor.execute('SELECT pg_advisory_xact_lock(%s)', [scope.pk])
        authorize(scope, auth.pk)
        rows = list(SourcePosting.objects.select_for_update().filter(scope=scope, source_state='open', last_observed_at__lt=cutoff).order_by('pk')[:max_records])
        for posting in rows:
            authorize(scope, auth.pk)
            posting.source_state = 'closed'
            posting.save(update_fields=['source_state'])
            RemovalAudit.objects.create(scope=scope, posting=posting, reason='expiration', policy_reference=policy['policy_reference'])
    return len(rows)
