"""Reject nonlocal peers, hostnames and methods before serving any fixture asset."""
from ipaddress import ip_address

from django.conf import settings
from django.core.exceptions import DisallowedHost
from django.http import HttpResponse
from django.http.request import split_domain_port

from jobindex.web_middleware import PRODUCT_CSP


def visual_enabled():
    return (getattr(settings, "JOBINDEX_ENV", None) == "local"
            and getattr(settings, "LOCAL_VISUAL_FIXTURE", False) is True
            and settings.ROOT_URLCONF == "jobindex.visual_urls"
            and settings.DATABASES["default"]["ENGINE"] == "django.db.backends.dummy")


class LocalVisualBoundary:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        try:
            peer = ip_address(request.META.get("REMOTE_ADDR", "")).is_loopback
            host, _ = split_domain_port(request.get_host())
            local_host = host in {"localhost", "127.0.0.1", "[::1]"}
        except (ValueError, DisallowedHost):
            peer = local_host = False
        if not visual_enabled() or not peer or not local_host:
            response = HttpResponse("Local fictional visual testing only.\n", status=403, content_type="text/plain")
        elif request.method not in ("GET", "HEAD"):
            response = HttpResponse("Visual fixtures are read-only.\n", status=405, content_type="text/plain")
            response["Allow"] = "GET, HEAD"
        else:
            response = self.get_response(request)
        response["Cache-Control"] = "no-store"
        response["Content-Security-Policy"] = PRODUCT_CSP
        response["X-Content-Type-Options"] = "nosniff"
        response["Referrer-Policy"] = "no-referrer"
        response["X-Robots-Tag"] = "noindex, nofollow, noarchive"
        return response
