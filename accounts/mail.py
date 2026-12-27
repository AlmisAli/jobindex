import hashlib
from django.conf import settings
from django.urls import reverse
from notifications.queue import enqueue_email
from .security import token_for

def queue_account_email(user, purpose):
    token = token_for(user, purpose)
    route = "accounts:verify" if purpose == "verification" else "accounts:password_reset_confirm"
    link = settings.SITE_URL.rstrip("/") + reverse(route, kwargs={"token":token})
    enqueue_email(user_id=user.pk,kind=purpose,recipient=user.email,
        subject="Verify your JobIndexer email" if purpose == "verification" else "Reset your JobIndexer password",
        text_body=f"Open this link to {purpose}:\n{link}\nThis link expires in {'24 hours' if purpose == 'verification' else '1 hour'}. If you did not request this, ignore this email.",
        dedupe_key=f"{purpose}:{user.pk}:{hashlib.sha256(token.encode()).hexdigest()}",metadata={"nonce":str(user.unsubscribe_nonce)})
