"""Development-only loopback server, without migration-history read grants."""
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.core.servers.basehttp import ThreadedWSGIServer, WSGIRequestHandler, get_internal_wsgi_application

from postings.demo_access import DemoUnavailable, demo_snapshot
from postings.models import SyntheticDemoPosting


class DemoRequestHandler(WSGIRequestHandler):
    def log_message(self, format, *args):
        # Never retain user query strings or arbitrary request text in local logs.
        self.get_stderr().write("Synthetic demo HTTP request\n")


class Command(BaseCommand):
    help = "Serve original synthetic search/detail on 127.0.0.1 only; not for deployment."

    def add_arguments(self, parser):
        parser.add_argument("--port", type=int, default=8001)

    def handle(self, *args, **options):
        port = options["port"]
        if not 1 <= port <= 65535:
            raise CommandError("Synthetic demo port must be 1 through 65535.")
        if (settings.DATABASES["default"]["USER"] != "jobindex_demo"
                or settings.WSGI_APPLICATION != "jobindex.demo_wsgi.application"):
            raise CommandError("Use the isolated synthetic demo profile.")
        application = get_internal_wsgi_application()
        try:
            with demo_snapshot():
                list(SyntheticDemoPosting.objects.values_list("pk", flat=True)[:1])
        except DemoUnavailable:
            raise CommandError("Synthetic demo database unavailable; apply migrations and the opt-in role grant.") from None
        try:
            with ThreadedWSGIServer(("127.0.0.1", port), DemoRequestHandler) as server:
                server.set_app(application)
                self.stdout.write(f"Fictional postings only. Local synthetic demo: http://127.0.0.1:{port}/")
                self.stdout.flush()
                server.serve_forever()
        except KeyboardInterrupt:
            pass
        except OSError:
            raise CommandError("Synthetic demo could not bind its loopback port.") from None
