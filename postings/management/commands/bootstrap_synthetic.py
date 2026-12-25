import json

from django.core.management.base import BaseCommand, CommandError
from django.db import DatabaseError, connection, transaction

from postings.models import SourceScope


SCOPE_KEY = "synthetic:canada-tech:v1"
SCOPE_ATTRIBUTES = {
    "kind": SourceScope.Kind.SYNTHETIC,
    "provider": "original-fixture",
    "tenant": "local-demo",
    "region": None,
    "enabled": True,
}


class Command(BaseCommand):
    help = "Create or reuse the protected local synthetic source scope."
    requires_system_checks = []

    def handle(self, *args, **options):
        if connection.vendor != "postgresql":
            raise CommandError("Synthetic bootstrap requires PostgreSQL.")
        try:
            with transaction.atomic():
                with connection.cursor() as cursor:
                    cursor.execute("SELECT current_user")
                    if cursor.fetchone()[0] != "jobindex_migrator":
                        raise CommandError("Synthetic bootstrap requires the migration identity.")
                scope, created = SourceScope.objects.get_or_create(
                    scope_key=SCOPE_KEY, defaults=SCOPE_ATTRIBUTES
                )
                if any(getattr(scope, name) != value for name, value in SCOPE_ATTRIBUTES.items()):
                    raise CommandError("Existing synthetic scope is paused or does not match; no changes made.")
        except DatabaseError:
            raise CommandError("Synthetic bootstrap could not access the protected source registry.") from None
        self.stdout.write(json.dumps({"scope_id": scope.pk, "created": created}))
