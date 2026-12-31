"""Serve original fictional cards without any database or account capability."""
from django.core.management.base import BaseCommand, CommandError
from django.core.servers.basehttp import ThreadedWSGIServer, WSGIRequestHandler
from django.core.wsgi import get_wsgi_application

from catalog.visual_boundary import visual_enabled


class VisualRequestHandler(WSGIRequestHandler):
    def log_message(self, format, *args):
        self.get_stderr().write("Local fictional visual HTTP request\n")


class Command(BaseCommand):
    help = "Serve fictional visual fixtures on 127.0.0.1 only; no database or accounts."
    requires_system_checks = []

    def add_arguments(self, parser):
        parser.add_argument("--port", type=int, default=8001)

    def handle(self, *args, **options):
        if not visual_enabled():
            raise CommandError("Use explicit JOBINDEX_ENV=local and jobindex.settings_visual only.")
        port = options["port"]
        if not 1 <= port <= 65535:
            raise CommandError("Local visual port must be 1 through 65535.")
        application = get_wsgi_application()
        try:
            with ThreadedWSGIServer(("127.0.0.1", port), VisualRequestHandler) as server:
                server.set_app(application)
                self.stdout.write(f"FICTIONAL VISUAL TESTING ONLY: http://127.0.0.1:{port}/")
                self.stdout.flush()
                server.serve_forever()
        except KeyboardInterrupt:
            pass
        except OSError:
            raise CommandError("Local visual server could not bind its loopback port.") from None
