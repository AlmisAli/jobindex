"""Public-view-only read boundaries; snapshots are never permission tokens."""
from contextlib import contextmanager

from django.db import DatabaseError, connection, transaction


class CatalogUnavailable(Exception):
    """Safe non-diagnostic failure for a denied or inconsistent read."""


def _identity():
    with connection.cursor() as cursor:
        cursor.execute("SELECT current_user, current_database()")
        identity, database = cursor.fetchone()
    if identity != "jobindex_web" and not (identity == "jobindex_migrator" and database == "jobindex_test"):
        raise CatalogUnavailable


@contextmanager
def public_snapshot():
    if connection.vendor != "postgresql" or connection.in_atomic_block or not connection.get_autocommit():
        raise CatalogUnavailable
    try:
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
            _identity()
            yield
    except DatabaseError:
        raise CatalogUnavailable from None


def recheck_visible(model, rows):
    """Fresh statement after snapshot exit, comparing every returned visible fact.

    Any withdrawal, revision, operation denial or redaction invalidates the whole
    response. This deliberately fails closed rather than returning stale rows.
    """
    if connection.vendor != "postgresql" or connection.in_atomic_block or not connection.get_autocommit():
        raise CatalogUnavailable
    try:
        _identity()
        ids = [row["posting_id"] for row in rows]
        current = {row["posting_id"]: row for row in model.objects.filter(pk__in=ids).values()}
        for row in rows:
            fresh = current.get(row["posting_id"])
            if fresh is None:
                raise CatalogUnavailable
            for key, value in row.items():
                if key == "description_excerpt":
                    actual = (fresh.get("description_text") or "")[:260]
                else:
                    actual = fresh.get(key)
                if actual != value:
                    raise CatalogUnavailable
    except DatabaseError:
        raise CatalogUnavailable from None
