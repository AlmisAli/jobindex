"""Read-only snapshots for the separately granted local synthetic view."""
from contextlib import contextmanager

from django.db import DatabaseError, connection, transaction


class DemoUnavailable(Exception):
    """A deliberately non-diagnostic browser failure."""


@contextmanager
def demo_snapshot():
    if connection.vendor != "postgresql":
        raise DemoUnavailable from None
    try:
        if connection.in_atomic_block or not connection.get_autocommit():
            raise DemoUnavailable
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
                cursor.execute("SELECT current_user, current_database(), transaction_timestamp()")
                identity, database, snapshot_at = cursor.fetchone()
            if identity != "jobindex_demo" and not (
                identity == "jobindex_migrator" and database == "jobindex_test"
            ):
                raise DemoUnavailable
            yield snapshot_at
    except DatabaseError:
        raise DemoUnavailable from None
