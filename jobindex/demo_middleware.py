"""Loopback-only, non-cacheable synthetic HTML; forwarded peers are never trusted."""
from ipaddress import ip_address

from django.core.exceptions import DisallowedHost
from django.http import HttpResponse


class SyntheticDemoBoundary:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        try:
            local_peer = ip_address(request.META.get("REMOTE_ADDR", "")).is_loopback
        except ValueError:
            local_peer = False
        try:
            # get_host validates ALLOWED_HOSTS; explicitly constrain even test overrides.
            host = request.get_host().split(":", 1)[0].lower().rstrip(".")
            local_host = host in ("localhost", "127.0.0.1")
        except DisallowedHost:
            local_host = False
        if not local_peer or not local_host:
            response = HttpResponse("Local synthetic demo only.\n", status=403, content_type="text/plain")
        else:
            response = self.get_response(request)
        response["Cache-Control"] = "no-store"
        response["X-Content-Type-Options"] = "nosniff"
        response["Referrer-Policy"] = "no-referrer"
        response["Content-Security-Policy"] = (
            "default-src 'none'; style-src 'self'; form-action 'self'; "
            "base-uri 'none'; frame-ancestors 'none'"
        )
        return response
