"""Loopback development serving without migration-owner privileges."""
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.core.servers.basehttp import ThreadedWSGIServer, WSGIRequestHandler, get_internal_wsgi_application

from catalog.service import CatalogUnavailable, public_snapshot
from postings.models import PublicPosting


class LocalRequestHandler(WSGIRequestHandler):
    def log_message(self, format, *args):
        # Account capabilities and search terms must not appear in access logs.
        self.get_stderr().write("Local product HTTP request\n")


class Command(BaseCommand):
    help = "Serve the local product on 127.0.0.1 only; not for deployment."

    def add_arguments(self, parser):
        parser.add_argument("--port", type=int, default=8000)

    def handle(self, *args, **options):
        port = options["port"]
        if not 1 <= port <= 65535:
            raise CommandError("Local web port must be 1 through 65535.")
        if (settings.JOBINDEX_ENV != "local"
                or settings.DATABASES["default"]["USER"] != "jobindex_web"
                or settings.WSGI_APPLICATION != "jobindex.web_wsgi.application"):
            raise CommandError("Use the isolated local web profile.")
        application = get_internal_wsgi_application()
        try:
            with public_snapshot():
                list(PublicPosting.objects.values_list("pk", flat=True)[:1])
        except CatalogUnavailable:
            raise CommandError("Catalog unavailable; apply migrations and product role grants.") from None
        try:
            with ThreadedWSGIServer(("127.0.0.1", port), LocalRequestHandler) as server:
                server.set_app(application)
                self.stdout.write(f"Local product: http://127.0.0.1:{port}/")
                self.stdout.flush()
                server.serve_forever()
        except KeyboardInterrupt:
            pass
        except OSError:
            raise CommandError("Local web could not bind its loopback port.") from None
