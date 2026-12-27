from contextlib import contextmanager
from django.conf import settings
from django.core import signing
from django.db import connection, transaction
from catalog.throttle import consume_limit

@contextmanager
def user_lock(user_id):
    with transaction.atomic():
        if connection.vendor == "postgresql":
            with connection.cursor() as cursor:
                cursor.execute("SELECT pg_advisory_xact_lock(%s, %s)", [72104, int(user_id)])
        yield

def permitted(request, scope, limit=10):
    # Trust the socket address, never caller-controlled forwarded headers.
    identity = request.META.get("REMOTE_ADDR", "unknown")
    if not consume_limit(f"accounts:{scope}:ip:{identity}", limit=limit, window_seconds=3600):
        return False
    email = request.POST.get("email", request.POST.get("username", "")).strip().lower()[:254]
    return not email or consume_limit(f"accounts:{scope}:email:{email}", limit=limit, window_seconds=3600)

def token_for(user, purpose):
    data = {"uid":user.pk, "nonce":str(user.unsubscribe_nonce), "email":user.email}
    if purpose == "reset":
        data["password"] = signing.salted_hmac("reset-state", user.password).hexdigest()
    key = settings.UNSUBSCRIBE_SIGNING_KEY if purpose == "unsubscribe" else None
    return signing.dumps(data, key=key, salt=f"accounts.{purpose}", compress=True)

def token_data(token, purpose):
    ages = {"verification":86400,"reset":3600,"unsubscribe":2592000}
    key = settings.UNSUBSCRIBE_SIGNING_KEY if purpose == "unsubscribe" else None
    return signing.loads(token, key=key, salt=f"accounts.{purpose}", max_age=ages[purpose], fallback_keys=[])

def token_matches(user, data, purpose):
    valid = user.is_active and data.get("uid") == user.pk and data.get("email") == user.email and data.get("nonce") == str(user.unsubscribe_nonce)
    if purpose == "reset":
        valid = valid and data.get("password") == signing.salted_hmac("reset-state",user.password).hexdigest()
    if purpose == "verification":
        valid = valid and user.verified_at is None
    return valid
