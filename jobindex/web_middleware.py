"""Public request boundaries; never log URLs, tokens, addresses or payloads."""
import ipaddress
import json
import logging

from django.conf import settings
from django.core.exceptions import DisallowedHost, ImproperlyConfigured
from django.db import DatabaseError
from django.http import HttpResponse, JsonResponse

from catalog.throttle import consume_limit

PRODUCT_CSP = (
    "default-src 'none'; script-src 'self'; connect-src 'self'; "
    "style-src 'self'; font-src 'self'; img-src 'self'; "
    "form-action 'self'; base-uri 'none'; frame-ancestors 'none'; object-src 'none'"
)


class SafeEventFormatter(logging.Formatter):
    def format(self, record):
        return json.dumps({"level": record.levelname, "logger": record.name,
                           "event": "application_error" if record.levelno >= logging.ERROR else "application_event"})


class ProductHeadersMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if not request.path.startswith(settings.STATIC_URL):
            response["Cache-Control"] = "no-store"
        response["Content-Security-Policy"] = PRODUCT_CSP
        response["X-Content-Type-Options"] = "nosniff"
        response["Referrer-Policy"] = "same-origin"
        response["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        return response


class TrustedProxyMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response
        try:
            self.networks = tuple(ipaddress.ip_network(value) for value in settings.JOBINDEX_TRUSTED_PROXY_CIDRS)
        except ValueError:
            raise ImproperlyConfigured("Configure valid trusted proxy CIDRs.") from None

    def __call__(self, request):
        try:
            peer = ipaddress.ip_address(request.META.get("REMOTE_ADDR", ""))
        except ValueError:
            return HttpResponse("Invalid request.", status=400, content_type="text/plain")
        trusted = any(peer in network for network in self.networks)
        forwarded = request.META.pop("HTTP_X_FORWARDED_FOR", "")
        proto = request.META.pop("HTTP_X_FORWARDED_PROTO", "")
        request.META.pop("HTTP_X_FORWARDED_HOST", None)
        request.META.pop("HTTP_FORWARDED", None)
        request.client_ip = str(peer)
        if trusted:
            try:
                # Our proxy overwrites this header; an appended chain is rejected.
                request.client_ip = str(ipaddress.ip_address(forwarded))
            except ValueError:
                return HttpResponse("Invalid request.", status=400, content_type="text/plain")
            if proto not in {"http", "https"}:
                return HttpResponse("Invalid request.", status=400, content_type="text/plain")
            request.META["HTTP_X_FORWARDED_PROTO"] = proto
        try:
            request.get_host()
        except DisallowedHost:
            return HttpResponse("Invalid request.", status=400, content_type="text/plain")
        return self.get_response(request)


class RequestLimitMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path == "/health/ready/":
            return self.get_response(request)
        api = request.path.startswith("/api/")
        json_response = api or request.path == "/locations/"
        account = request.path.startswith(("/accounts/", "/notifications/"))
        group, limit = ("api", 60) if api else (("account", 20) if account else ("browse", 120))
        user = getattr(request, "user", None)
        principal = f"user:{user.pk}" if user is not None and user.is_authenticated else "ip:" + request.client_ip
        try:
            allowed = consume_limit(f"{group}:{principal}", limit=limit, window_seconds=60)
        except DatabaseError:
            return JsonResponse({"error": "unavailable"}, status=503) if json_response else HttpResponse(
                "Service temporarily unavailable.", status=503, content_type="text/plain")
        if not allowed:
            response = JsonResponse({"error": "rate_limited"}, status=429) if json_response else HttpResponse(
                "Too many requests. Please try again shortly.", status=429, content_type="text/plain")
            response["Retry-After"] = "60"
            return response
        return self.get_response(request)
