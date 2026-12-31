"""Single-request HTTPS, pinned public address, verified hostname; no redirects/proxies."""
import http.client
import ipaddress
import socket
import ssl
import time
import queue
import threading
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from django.core.management.base import CommandError
from urllib.parse import urlsplit
from .security import deny

_resolver_slot = threading.BoundedSemaphore(1)


class SourceRateLimited(CommandError):
    def __init__(self, retry_at=None):
        super().__init__('Source operation refused: rate_limited.')
        self.retry_at = retry_at


def retry_deadline(value):
    """Interpret Retry-After without ever exposing a remote header in diagnostics."""
    if not isinstance(value, str):
        return None
    value = value.strip()
    try:
        if value.isascii() and value.isdigit():
            if len(value) > 12:
                return datetime.max.replace(tzinfo=timezone.utc)
            return datetime.now(timezone.utc) + timedelta(seconds=int(value))
        parsed = parsedate_to_datetime(value)
        return parsed if parsed.tzinfo is not None else None
    except OverflowError:
        return datetime.max.replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        return None


def resolve_public(host, port, timeout):
    if not _resolver_slot.acquire(blocking=False):
        deny('resolver_busy')
    results = queue.Queue(maxsize=1)
    def resolve():
        try:
            results.put(socket.getaddrinfo(host, port, type=socket.SOCK_STREAM))
        except Exception:
            results.put(None)
        finally:
            _resolver_slot.release()
    threading.Thread(target=resolve, daemon=True).start()
    try:
        addresses = results.get(timeout=timeout)
    except queue.Empty:
        deny('dns_timeout')
    if not addresses or any(not ipaddress.ip_address(item[4][0]).is_global for item in addresses):
        deny('nonpublic_address')
    return addresses


class WireBudget:
    """Cap status/headers/chunk framing/trailers as well as decoded body bytes."""
    def __init__(self, raw, limit=294912):
        self.raw, self.remaining = raw, limit

    def _read(self, method, size=-1):
        if self.remaining < 0:
            deny('wire_size')
        size = self.remaining + 1 if size is None or size < 0 else min(size, self.remaining + 1)
        result = getattr(self.raw, method)(size)
        self.remaining -= len(result)
        if self.remaining < 0:
            deny('wire_size')
        return result

    def read(self, size=-1):
        return self._read('read', size)

    def read1(self, size=-1):
        return self._read('read1', size)

    def readline(self, size=-1):
        return self._read('readline', size)

    def __getattr__(self, name):
        return getattr(self.raw, name)


class BoundedResponse(http.client.HTTPResponse):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fp = WireBudget(self.fp)


class PinnedHTTPS(http.client.HTTPSConnection):
    response_class = BoundedResponse
    def __init__(self, host, address, port, timeout):
        super().__init__(host, port=port, timeout=timeout, context=ssl.create_default_context())
        self.address = address

    def connect(self):
        deadline = time.monotonic() + self.timeout
        raw = socket.create_connection((self.address, self.port), self.timeout)
        raw.settimeout(max(0.001, deadline - time.monotonic()))
        try:
            self.sock = self._context.wrap_socket(raw, server_hostname=self.host)
        except BaseException:
            raw.close()
            raise


def fetch(endpoint, *, max_bytes, timeout, headers=None):
    parts = urlsplit(endpoint)
    if parts.scheme != 'https' or not parts.hostname or parts.username or parts.password or parts.fragment:
        deny('endpoint_policy')
    port = parts.port or 443
    started = time.monotonic()
    addresses = resolve_public(parts.hostname, port, timeout)
    remaining = timeout - (time.monotonic() - started)
    if remaining <= 0:
        deny('response_timeout')
    client = PinnedHTTPS(parts.hostname, addresses[0][4][0], port, remaining)
    active_socket = [None]
    def abort():
        sock = active_socket[0] or client.sock
        if sock:
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            sock.close()
    deadline = threading.Timer(remaining, abort)
    deadline.daemon = True
    deadline.start()
    try:
        target = parts.path or '/'
        if parts.query:
            target += '?' + parts.query
        client.request('GET', target, headers={'Accept': 'application/json, text/html;q=0.9',
                                               'Accept-Encoding': 'identity', **(headers or {})})
        active_socket[0] = client.sock
        response = client.getresponse()
        if response.status == 429:
            raise SourceRateLimited(retry_deadline(response.getheader('Retry-After')))
        if response.status != 200:
            deny('http_status')
        if response.getheader('Content-Encoding', 'identity') != 'identity':
            deny('content_encoding')
        length = response.getheader('Content-Length')
        if length and (not length.isdigit() or int(length) > max_bytes):
            deny('response_size')
        chunks, count = [], 0
        while True:
            remaining = timeout - (time.monotonic() - started)
            if remaining <= 0:
                deny('response_timeout')
            sock = active_socket[0] or client.sock
            if sock:
                sock.settimeout(remaining)
            block = response.read1(min(16384, max_bytes + 1 - count))
            if not block:
                break
            count += len(block)
            if count > max_bytes:
                deny('response_size')
            chunks.append(block)
        if length and count != int(length):
            deny('incomplete_response')
        return b''.join(chunks)
    finally:
        deadline.cancel()
        client.close()
