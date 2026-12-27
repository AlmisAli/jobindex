"""One privacy-minimized fixed-window counter for public and account endpoints."""
import hashlib
import hmac
from datetime import datetime, timezone as datetime_timezone

from django.conf import settings
from django.db import connection
from django.utils import timezone


def consume_limit(identity, *, limit, window_seconds, now=None):
    if (not isinstance(identity, str) or not identity or len(identity) > 2048
            or type(limit) is not int or not 1 <= limit <= 100000
            or type(window_seconds) is not int or not 1 <= window_seconds <= 86400):
        raise ValueError("Invalid rate-limit configuration")
    now = timezone.now() if now is None else now
    if timezone.is_naive(now):
        raise ValueError("Rate-limit time must be aware")
    seconds = int(now.timestamp())
    window = datetime.fromtimestamp(seconds - seconds % window_seconds, tz=datetime_timezone.utc)
    key = hmac.new(settings.SECRET_KEY.encode(), identity.encode(), hashlib.sha256).hexdigest()
    with connection.cursor() as cursor:
        cursor.execute(
            "INSERT INTO catalog_requestlimit (key, window_start, count) VALUES (%s, %s, 1) "
            "ON CONFLICT (key) DO UPDATE SET "
            "count = CASE WHEN catalog_requestlimit.window_start <> EXCLUDED.window_start THEN 1 "
            "ELSE LEAST(catalog_requestlimit.count + 1, %s) END, "
            "window_start = EXCLUDED.window_start RETURNING count",
            [key, window, limit + 1],
        )
        return cursor.fetchone()[0] <= limit
