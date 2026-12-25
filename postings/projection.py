"""Internal permitted-field JSON snapshots; not HTTP delivery or a permission token."""
import json
from dataclasses import dataclass, replace
from datetime import datetime

from django.db import DatabaseError, connection, transaction

from postings.models import SourcePosting
from postings.publication import PublicationDecision, evaluate_publication


_LOCATION_FIELDS = (
    "location_key", "original_text", "city", "region", "country_code", "work_model",
)
_COMPENSATION_FIELDS = (
    "scope_kind", "scope_text", "lower_amount", "upper_amount", "currency", "period", "basis",
    "location__location_key",
)
_NESTED_FIELDS = frozenset({"locations", "compensation", "geography"})


class ProjectionError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(f"Posting projection refused: {code}.")


@dataclass(frozen=True)
class PostingProjection:
    # Decision contains private identifiers. Only payload_json is the permitted-field representation.
    decision: PublicationDecision
    payload_json: str | None


def _rows(query, fields):
    rows = list(query.order_by("pk").values(*fields)[:21])
    if len(rows) > 20:
        raise ProjectionError("child_limit")
    return rows


def _geography(value):
    if not isinstance(value, dict):
        raise ProjectionError("invalid_geography")
    result = {"eligible_countries": value.get("eligible_countries"),
              "excluded_countries": value.get("excluded_countries", []),
              "worldwide": value.get("worldwide"), "restriction_text": value.get("restriction_text")}
    for key in ("eligible_countries", "excluded_countries"):
        countries = result[key]
        if countries is None and key == "eligible_countries":
            continue
        if not isinstance(countries, list) or not all(
            isinstance(country, str) and len(country) == 2 and country.isascii()
            and country.isalpha() and country == country.upper() for country in countries
        ):
            raise ProjectionError("invalid_geography")
    if result["worldwide"] is not None and type(result["worldwide"]) is not bool:
        raise ProjectionError("invalid_geography")
    restriction = result["restriction_text"]
    if restriction is not None and (not isinstance(restriction, str) or len(restriction) > 4000):
        raise ProjectionError("invalid_geography")
    return result


def project_posting(posting_id, *, operation, fields, now=None):
    """Evaluate and materialize one requested representation from the same DB snapshot.

    Denied policy returns no payload. Infrastructure/unsupported stored shape raises
    a bounded ProjectionError. Call again for each use; no cached decision is accepted.
    Snapshot consistency does not implement concurrent withdrawal/removal at delivery.
    """
    if connection.vendor != "postgresql":
        raise ProjectionError("postgresql_required")
    try:
        if connection.in_atomic_block or not connection.get_autocommit():
            raise ProjectionError("outer_transaction_forbidden")
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
                cursor.execute("SELECT current_user, current_database()")
                identity, database = cursor.fetchone()
            if identity != "jobindex_ingest" and not (
                identity == "jobindex_migrator" and database == "jobindex_test"
            ):
                raise ProjectionError("database_identity")
            decision = evaluate_publication(posting_id, operation=operation, fields=fields, now=now)
            if "compensation" in decision.fields and "locations" not in decision.fields:
                decision = replace(decision, eligible=False,
                                   reasons=decision.reasons + ("compensation_requires_locations",))
            if not decision.eligible:
                return PostingProjection(decision, None)
            requested = decision.fields
            scalar_fields = requested - _NESTED_FIELDS
            source = SourcePosting.objects.only(*sorted(requested - {"locations", "compensation"})).get(pk=posting_id)
            posting = {field: getattr(source, field) for field in scalar_fields}
            for key, value in posting.items():
                if isinstance(value, datetime):
                    posting[key] = value.isoformat()
            if "geography" in requested:
                posting["geography"] = _geography(source.geography)
            if "locations" in requested:
                posting["locations"] = _rows(source.locations, _LOCATION_FIELDS)
            if "compensation" in requested:
                amounts = _rows(source.compensation, _COMPENSATION_FIELDS)
                for amount in amounts:
                    amount["location_key"] = amount.pop("location__location_key")
                    for key in ("lower_amount", "upper_amount"):
                        if amount[key] is not None:
                            amount[key] = str(amount[key])
                posting["compensation"] = amounts
            attribution = {"mode": decision.attribution.mode}
            if decision.attribution.text is not None:
                attribution["text"] = decision.attribution.text
            payload = json.dumps({"posting": posting, "attribution": attribution}, sort_keys=True)
            return PostingProjection(decision, payload)
    except DatabaseError:
        raise ProjectionError("database_unavailable") from None
