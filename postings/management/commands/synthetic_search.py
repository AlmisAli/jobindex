"""Search original synthetic facts privately; never authorize public publication."""
import json

from django.contrib.postgres.search import SearchQuery, SearchRank, SearchVector
from django.core.management.base import BaseCommand, CommandError
from django.db import DatabaseError, connection, transaction
from django.db.models import Exists, F, OuterRef

from postings.models import SourcePosting, SourceScope
from postings.validation import FixtureError, POLICY_VERSION, text


SCOPE_KEY = "synthetic:canada-tech:v1"
_RESULT_FIELDS = (
    "external_id", "title", "employer_name", "content_kind", "seniority", "rank",
)


def _refuse(code):
    return CommandError(f"Synthetic search refused: {code}.")


class Command(BaseCommand):
    help = "Search eligible original synthetic postings privately using PostgreSQL full-text search."
    requires_system_checks = []

    def add_arguments(self, parser):
        parser.add_argument("query", help="Plain full-text terms, all required; at most 256 characters")
        parser.add_argument("--limit", type=int, default=20, help="Maximum results, 1 through 100")

    def handle(self, *args, **options):
        try:
            query_text = text(options["query"], 256)
        except FixtureError:
            raise _refuse("query") from None
        limit = options["limit"]
        if type(limit) is not int or not 1 <= limit <= 100:
            raise _refuse("limit")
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
                         .values("id", "kind", "provider", "tenant", "region", "enabled").first())
                if scope is None:
                    raise _refuse("scope_missing")
                if (scope["kind"], scope["provider"], scope["tenant"], scope["region"]) != (
                    "synthetic", "original-fixture", "local-demo", None,
                ):
                    raise _refuse("scope_not_original")
                if not scope["enabled"]:
                    raise _refuse("scope_paused")
                other_contribution = SourcePosting.objects.filter(
                    job_id=OuterRef("job_id"),
                ).exclude(pk=OuterRef("pk"))
                candidates = SourcePosting.objects.filter(
                    scope_id=scope["id"], validation_state="valid", source_state="open",
                    geographic_eligibility="eligible", technology_inclusion="included",
                    policy_version=POLICY_VERSION, last_observed_at__lte=snapshot_at,
                    latest_valid_run__scope_id=scope["id"],
                    latest_valid_run__outcome__in=("succeeded", "partial"),
                    latest_valid_run__observed_at=F("last_observed_at"),
                ).filter(~Exists(other_contribution))
                # SQL parameters carry query text; plain search has no user tsquery syntax.
                query = SearchQuery(query_text, search_type="plain", config="simple")
                vector = (SearchVector("title", weight="A", config="simple")
                          + SearchVector("employer_name", weight="B", config="simple")
                          + SearchVector("description_text", weight="C", config="simple"))
                rows = list(candidates.alias(search_vector=vector).filter(search_vector=query)
                            .annotate(rank=SearchRank(vector, query))
                            .order_by("-rank", "pk")
                            .values("id", *_RESULT_FIELDS)[:limit + 1])
                has_more = len(rows) > limit
                rows = rows[:limit]
                for row in rows:
                    row["posting_id"] = row.pop("id")
                result = {
                    "synthetic": True, "scope_key": SCOPE_KEY,
                    "snapshot_at": snapshot_at.isoformat(),
                    "results": rows, "has_more": has_more,
                }
        except DatabaseError:
            raise _refuse("database_unavailable") from None
        self.stdout.write(json.dumps(result, sort_keys=True))
