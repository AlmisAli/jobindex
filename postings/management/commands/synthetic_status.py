"""Inspect committed synthetic run state without resuming work or exposing payloads."""
import json

from django.core.management.base import BaseCommand, CommandError
from django.db import DatabaseError, connection, transaction

from postings.models import IngestionRun, SourceScope
from postings.validation import FixtureError, text


SCOPE_KEY = "synthetic:canada-tech:v1"
RUN_FIELDS = (
    "id", "outcome", "coverage", "observed_at", "started_at", "finished_at",
    "normalizer_version", "policy_version", "total_count", "next_index",
    "accepted_count", "created_count", "changed_count", "rejected_count", "stale_count",
)


def _refuse(code):
    return CommandError(f"Synthetic status refused: {code}.")


class Command(BaseCommand):
    help = "Read a bounded snapshot of committed run state for the original synthetic scope."
    requires_system_checks = []

    def add_arguments(self, parser):
        selection = parser.add_mutually_exclusive_group()
        selection.add_argument("--run-key", help="Look up one exact coordinator run key; never echoed")
        selection.add_argument("--before-id", type=int, help="Exclusive run-ID cursor from the previous page")
        parser.add_argument("--limit", type=int, default=20, help="Maximum runs per page, 1 through 100")

    def handle(self, *args, **options):
        limit = options["limit"]
        before_id = options["before_id"]
        run_key = options["run_key"]
        if type(limit) is not int or not 1 <= limit <= 100:
            raise _refuse("limit")
        if before_id is not None and (type(before_id) is not int or not 1 <= before_id <= 9223372036854775807):
            raise _refuse("before_id")
        if run_key is not None:
            try:
                text(run_key, 120)
            except FixtureError:
                raise _refuse("run_key") from None
        if run_key is not None and before_id is not None:
            raise _refuse("conflicting_selection")
        if connection.vendor != "postgresql":
            raise _refuse("postgresql_required")
        try:
            if connection.in_atomic_block or not connection.get_autocommit():
                raise _refuse("outer_transaction_forbidden")
            with transaction.atomic():
                with connection.cursor() as cursor:
                    cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
                    cursor.execute("SELECT current_user, current_database(), transaction_timestamp()")
                    identity, database, snapshot_at = cursor.fetchone()
                if identity != "jobindex_ingest" and not (
                    identity == "jobindex_migrator" and database == "jobindex_test"
                ):
                    raise _refuse("database_identity")
                scope = (SourceScope.objects.filter(scope_key=SCOPE_KEY)
                         .values("id", "kind", "enabled").first())
                if scope is None:
                    raise _refuse("scope_missing")
                if scope["kind"] != "synthetic":
                    raise _refuse("scope_not_synthetic")
                runs = IngestionRun.objects.filter(scope_id=scope["id"])
                if run_key is not None:
                    runs = runs.filter(run_key=run_key)
                if before_id is not None:
                    runs = runs.filter(pk__lt=before_id)
                rows = list(runs.order_by("-pk").values(*RUN_FIELDS)[:limit + 1])
                if run_key is not None and not rows:
                    raise _refuse("run_not_found")
                has_more = len(rows) > limit
                rows = rows[:limit]
                next_before_id = rows[-1]["id"] if has_more else None
                for row in rows:
                    row["run_id"] = row.pop("id")
                    for field in ("observed_at", "started_at", "finished_at"):
                        if row[field] is not None:
                            row[field] = row[field].isoformat()
                result = {
                    "snapshot_at": snapshot_at.isoformat(),
                    "scope": {"scope_key": SCOPE_KEY, "enabled": scope["enabled"]},
                    "runs": rows,
                    "next_before_id": next_before_id,
                }
        except DatabaseError:
            raise _refuse("database_unavailable") from None
        self.stdout.write(json.dumps(result, sort_keys=True))
