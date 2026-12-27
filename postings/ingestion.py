"""Sequential, checkpointed PostgreSQL ingestion of local synthetic observations."""
import hashlib
from datetime import datetime

from django.core.management.base import CommandError
from django.db import connection, transaction
from django.utils import timezone

from .classification import classify_role
from .models import (
    IngestionRun, Job, PostingCompensation, PostingLocation, SourcePosting, SourceScope,
)
from .validation import (
    FixtureError, NORMALIZER_VERSION, POLICY_VERSION, content_digest, geographic_decision,
    parse_envelope, safe_identity, text, validate_record,
)


def _error(code):
    # Codes are developer-controlled; never expose input, SQL, credentials or backend diagnostics.
    return CommandError(f"Synthetic ingestion refused: {code}.")


def _older(posting, run):
    previous = posting.latest_applied_run
    return (run.observed_at, run.pk) < (previous.observed_at, previous.pk)


def _count_error(run, code):
    codes = dict(run.error_codes)
    codes[code] = codes.get(code, 0) + 1
    run.error_codes = codes


def _replace_children(posting, locations, compensation):
    posting.compensation.all().delete()
    posting.locations.all().delete()
    by_key = {}
    for location in locations:
        obj = PostingLocation.objects.create(posting=posting, **location)
        by_key[obj.location_key] = obj
    for values in compensation:
        fields = dict(values)
        key = fields.pop("location_key")
        PostingCompensation.objects.create(posting=posting, location=by_key.get(key), **fields)


def _classification(facts, observed_at):
    geography, evidence = geographic_decision(facts)
    technology, seniority, role_evidence = classify_role(
        facts["title"], facts["source_seniority_text"],
    )
    return {
        "geographic_eligibility": geography, "technology_inclusion": technology,
        "seniority": seniority, "classification_evidence": evidence | role_evidence,
        "policy_version": POLICY_VERSION, "classified_at": observed_at,
    }


def _apply_valid(run, facts, posting):
    if posting is not None and _older(posting, run):
        run.stale_count += 1
        return
    digest = content_digest(facts)
    fields = {key: value for key, value in facts.items() if key not in ("locations", "compensation", "external_id")}
    changed = posting is None or posting.content_digest != digest
    if posting is None:
        classification = _classification(facts, run.observed_at)
        posting = SourcePosting.objects.create(
            scope=run.scope, external_id=facts["external_id"], job=Job.objects.create(created_scope=run.scope),
            **fields, **classification,
            validation_state="valid", content_digest=digest, content_revision=1,
            first_observed_at=run.observed_at, last_observed_at=run.observed_at,
            last_content_changed_at=run.observed_at, latest_valid_run=run, latest_applied_run=run,
        )
        _replace_children(posting, facts["locations"], facts["compensation"])
        run.created_count += 1
    else:
        if changed:
            for key, value in fields.items():
                setattr(posting, key, value)
            posting.content_digest = digest
            posting.content_revision += 1
            posting.last_content_changed_at = run.observed_at
            _replace_children(posting, facts["locations"], facts["compensation"])
            run.changed_count += 1
        else:
            # Source clocks are facts, but do not define a semantic revision.
            posting.source_published_at = facts["source_published_at"]
            posting.source_updated_at = facts["source_updated_at"]
        if changed or posting.validation_state != "valid" or posting.policy_version != POLICY_VERSION:
            for key, value in _classification(facts, run.observed_at).items():
                setattr(posting, key, value)
        posting.validation_state = "valid"
        posting.last_observed_at = run.observed_at
        posting.latest_valid_run = run
        posting.latest_applied_run = run
        posting.save(update_fields=tuple(fields) + (
            "content_digest", "content_revision", "last_content_changed_at",
            "geographic_eligibility", "technology_inclusion", "seniority",
            "classification_evidence", "policy_version", "classified_at",
            "validation_state", "last_observed_at", "latest_valid_run", "latest_applied_run",
        ))
    run.accepted_count += 1


def _apply_record(run, raw, *, url_validator=None):
    identity = safe_identity(raw)
    posting = None
    if identity is not None:
        posting = SourcePosting.objects.select_for_update(of=("self",)).select_related("latest_applied_run").filter(
            scope=run.scope, external_id=identity,
        ).first()
    try:
        facts = validate_record(raw, **({"url_validator": url_validator} if url_validator else {}))
    except FixtureError as exc:
        if posting is not None and _older(posting, run):
            run.stale_count += 1
            return
        run.rejected_count += 1
        _count_error(run, exc.code)
        if posting is not None:
            posting.validation_state = "invalid"
            posting.latest_applied_run = run
            posting.save(update_fields=("validation_state", "latest_applied_run"))
        return
    _apply_valid(run, facts, posting)


def _get_run(scope, run_key, digest, observed_at, envelope):
    with transaction.atomic():
        run = IngestionRun.objects.select_for_update().filter(scope=scope, run_key=run_key).first()
        if run is not None:
            if (run.input_digest != digest or run.normalizer_version != NORMALIZER_VERSION
                    or run.policy_version != POLICY_VERSION
                    or (observed_at is not None and run.observed_at != observed_at)):
                raise _error("run_mismatch")
            return run
        return IngestionRun.objects.create(
            scope=scope, run_key=run_key, input_digest=digest,
            observed_at=observed_at or timezone.now(), total_count=len(envelope["records"]),
            coverage=envelope["coverage"], normalizer_version=NORMALIZER_VERSION,
            policy_version=POLICY_VERSION,
        )


def ingest_fixture(scope_key, run_key, payload: bytes, observed_at=None):
    """Apply complete observations; identical bytes resume a failed committed checkpoint."""
    if connection.vendor != "postgresql":
        raise _error("postgresql_required")
    if connection.in_atomic_block or not connection.get_autocommit():
        raise _error("outer_transaction_forbidden")
    try:
        text(scope_key, 160)
        text(run_key, 120)
        if observed_at is not None:
            if not isinstance(observed_at, datetime) or timezone.is_naive(observed_at):
                raise FixtureError("observed_at")
        envelope = parse_envelope(payload)
    except FixtureError as exc:
        raise _error(exc.code) from None
    digest = hashlib.sha256(payload).hexdigest()
    locked = False
    run = None
    scope = None
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT current_user, current_database()")
            identity, database = cursor.fetchone()
            if identity != "jobindex_ingest" and not (identity == "jobindex_migrator" and database == "jobindex_test"):
                raise _error("database_identity")
        scope = SourceScope.objects.filter(scope_key=scope_key).first()
        if scope is None or not scope.enabled or scope.kind != "synthetic":
            raise _error("scope_not_enabled_synthetic")
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_try_advisory_lock(%s)", [scope.pk])
            locked = cursor.fetchone()[0]
        if not locked:
            raise _error("scope_busy")
        # Recheck after acquiring the lock so a paused source cannot be silently repaired.
        scope.refresh_from_db()
        if not scope.enabled or scope.kind != "synthetic":
            raise _error("scope_not_enabled_synthetic")
        run = _get_run(scope, run_key, digest, observed_at, envelope)
        if run.outcome in ("succeeded", "partial", "cancelled"):
            return run
        run.outcome = "running"
        run.finished_at = None
        run.save(update_fields=("outcome", "finished_at"))
        for index in range(run.next_index, len(envelope["records"])):
            with transaction.atomic():
                # Re-read checkpoint so Python state from a rolled-back write is never reused.
                current_scope = SourceScope.objects.get(pk=scope.pk)
                if not current_scope.enabled or current_scope.kind != "synthetic":
                    raise FixtureError("scope_not_enabled_synthetic")
                run = IngestionRun.objects.select_for_update(of=("self",)).select_related("scope").get(pk=run.pk)
                _apply_record(run, envelope["records"][index])
                run.next_index = index + 1
                run.save()
        run.outcome = "partial" if run.rejected_count or run.coverage != "complete" else "succeeded"
        if run.rejected_count:
            run.coverage = "partial"
        run.finished_at = timezone.now()
        run.save(update_fields=("outcome", "coverage", "finished_at"))
        return run
    except CommandError:
        raise
    except (Exception, KeyboardInterrupt, SystemExit):
        if run is not None:
            try:
                with transaction.atomic():
                    failed = IngestionRun.objects.select_for_update().get(pk=run.pk)
                    failed.outcome = "failed"
                    failed.finished_at = timezone.now()
                    _count_error(failed, "interrupted")
                    failed.save(update_fields=("outcome", "finished_at", "error_codes"))
            except Exception:
                pass  # A disconnected backend cannot safely record additional state.
        raise _error("interrupted") from None
    finally:
        if locked:
            try:
                with connection.cursor() as cursor:
                    cursor.execute("SELECT pg_advisory_unlock(%s)", [scope.pk])
            except Exception:
                # Closing also releases session locks; never leak backend diagnostics or a lock.
                connection.close()
