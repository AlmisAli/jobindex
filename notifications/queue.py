from datetime import timedelta
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.utils import timezone
from .models import Outbox

MAX_AGE = {"verification":86400, "reset":3600, "alert":21600}

def enqueue_email(*, user_id, kind, recipient, subject, text_body, dedupe_key, metadata=None):
    if kind not in MAX_AGE or not 0 < len(dedupe_key) <= 200:
        raise ValueError("Invalid email kind or dedupe key")
    validate_email(recipient)
    if len(subject) > 255 or any(c in subject for c in "\r\n") or len(text_body) > 100000:
        raise ValidationError("Invalid email content")
    row, _ = Outbox.objects.get_or_create(dedupe_key=dedupe_key, defaults={
        "user_id":user_id,"kind":kind,"recipient":recipient,"subject":subject,"text_body":text_body,
        "metadata":metadata or {},"expires_at":timezone.now()+timedelta(seconds=MAX_AGE[kind]),
    })
    return row

def cancel_pending(user_id, *, alerts_only=False):
    rows = Outbox.objects.filter(user_id=user_id, state__in=["pending","leased"])
    if alerts_only:
        rows = rows.filter(kind="alert")
    rows.update(state="cancelled", lease_token=None, lease_until=None, text_body="", recipient="", metadata={})
