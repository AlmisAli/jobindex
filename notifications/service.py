import hashlib
import json
import uuid
from datetime import timedelta
from django.conf import settings
from django.db import transaction
from django.db.models import Q
from django.urls import reverse
from django.utils import timezone
from accounts.security import user_lock
from postings.catalog import filtered_postings, parse_search
from postings.models import NotificationPosting
from .models import AlertDelivery, Outbox, Recipient, Subscription
from .queue import enqueue_email
from .tokens import unsubscribe_token
from .transports import DeliveryError, send


def generate_alerts(max_searches=100, max_jobs=100):
    # Each pass starts at the oldest unvisited subscription via an explicit bounded
    # caller cursor; the command rotates through all subscriptions across passes.
    return generate_alert_page(after_id=0,max_searches=max_searches,max_jobs=max_jobs)[0]

def generate_alert_page(*, after_id=0, max_searches=100, max_jobs=100):
    count, last = 0, after_id
    searches = list(Subscription.objects.filter(id__gt=after_id,alerts_enabled=True).order_by("id")[:max_searches])
    for search in searches:
        last = search.pk
        with user_lock(search.user_id):
            recipient = Recipient.objects.filter(user_id=search.user_id,is_active=True,alerts_enabled=True,verified_at__isnull=False).first()
            current = Subscription.objects.filter(pk=search.pk,alerts_enabled=True).first()
            if not recipient or not current:
                continue
            try:
                parameters = parse_search(current.parameters)
            except (ValueError,TypeError):
                continue
            # first observation AND publication must follow subscription. Unknown
            # publication dates are excluded rather than causing historical floods.
            jobs = filtered_postings(NotificationPosting.objects.filter(index_allowed=True,first_observed_at__gt=current.created_at,source_published_at__gt=current.created_at),parameters).exclude(job_id__in=AlertDelivery.objects.filter(subscription_id=current.pk).values("job_id")).order_by("job_id","posting_id")[:max_jobs]
            for job in jobs:
                delivery, created = AlertDelivery.objects.get_or_create(subscription_id=current.pk,job_id=job.job_id)
                if not created:
                    continue
                row = enqueue_email(user_id=recipient.user_id,kind="alert",recipient=recipient.email,subject="New matching job",text_body="",dedupe_key=f"alert:{current.pk}:{job.job_id}",metadata={"subscription_id":current.pk,"job_id":job.job_id,"nonce":str(recipient.unsubscribe_nonce)})
                delivery.outbox = row
                delivery.save(update_fields=["outbox"])
                count += 1
    return count, (last if len(searches)==max_searches else 0)

def claim_message():
    now = timezone.now()
    maximum = min(10,max(1,getattr(settings,"NOTIFICATION_MAX_ATTEMPTS",5)))
    with transaction.atomic():
        for _ in range(100):
            row = Outbox.objects.select_for_update(skip_locked=True).filter(
                Q(state="pending",available_at__lte=now) |
                Q(state="leased",lease_until__lte=now)
            ).order_by("available_at","created_at").first()
            if row is None:
                return None
            if row.expires_at <= now or row.attempts >= maximum:
                row.state = "cancelled" if row.expires_at <= now else "failed"
                row.last_error = "expired" if row.expires_at <= now else "lease_exhausted"
                row.recipient, row.text_body, row.metadata = "", "", {}
                row.lease_token, row.lease_until = None, None
                row.save()
                continue
            row.state, row.lease_token = "leased", uuid.uuid4()
            row.lease_until = now + timedelta(seconds=min(300,max(45,getattr(settings,"NOTIFICATION_LEASE_SECONDS",120))))
            row.attempts += 1
            row.save(update_fields=["state","lease_token","lease_until","attempts"])
            return row
        return None

def current_content(row, recipient):
    if row.recipient and row.kind != "alert" and row.recipient != recipient.email:
        return None
    if row.metadata.get("nonce") != str(recipient.unsubscribe_nonce):
        return None
    if row.kind == "verification":
        return None if recipient.verified_at else (row.subject,row.text_body,{})
    if row.kind == "reset":
        return (row.subject,row.text_body,{}) if recipient.verified_at else None
    if row.kind != "alert" or not recipient.verified_at or not recipient.alerts_enabled:
        return None
    search = Subscription.objects.filter(pk=row.metadata.get("subscription_id"),user_id=recipient.user_id,alerts_enabled=True).first()
    if not search:
        return None
    try:
        parameters = parse_search(search.parameters)
    except (ValueError,TypeError):
        return None
    job = filtered_postings(NotificationPosting.objects.filter(job_id=row.metadata.get("job_id"),index_allowed=True,first_observed_at__gt=search.created_at,source_published_at__gt=search.created_at),parameters).order_by("posting_id").first()
    if not job:
        return None
    link = settings.SITE_URL.rstrip("/")+reverse("catalog:detail",kwargs={"job_id":job.job_id})
    if "unsubscribe_token" not in row.metadata:
        row.metadata["unsubscribe_token"] = unsubscribe_token(recipient)
    unsubscribe = settings.SITE_URL.rstrip("/")+reverse("notifications:unsubscribe",kwargs={"token":row.metadata["unsubscribe_token"]})
    subject = "New matching job on JobIndexer"
    text = f"{job.title}\n{job.employer_name}\n{link}\n"
    if job.attribution_text:
        text += f"{job.attribution_text}\n"
    text += f"\nManage alerts: {settings.SITE_URL.rstrip('/')}{reverse('accounts:preferences')}\nUnsubscribe: {unsubscribe}\n"
    return subject,text,{"List-Unsubscribe":f"<{unsubscribe}>","List-Unsubscribe-Post":"List-Unsubscribe=One-Click"}

def deliver_message(claimed):
    # Lock order is always user advisory lock then outbox row. The HTTP/SMTP call
    # stays inside this transaction: a concurrent unsubscribe/deletion waits,
    # then cancels every send not already externally accepted.
    with user_lock(claimed.user_id):
        row = Outbox.objects.select_for_update().filter(pk=claimed.pk,state="leased",lease_token=claimed.lease_token).first()
        if not row:
            return "cancelled"
        recipient = Recipient.objects.filter(user_id=row.user_id,is_active=True).first()
        content = current_content(row,recipient) if recipient and row.expires_at>timezone.now() else None
        if not content:
            row.state = "cancelled"
            row.recipient, row.text_body, row.metadata = "", "", {}
        else:
            subject,text,headers = content
            fingerprint = hashlib.sha256(json.dumps([
                settings.JOBINDEX_EMAIL_PROVIDER, settings.DEFAULT_FROM_EMAIL,
                recipient.email, subject, text, headers,
            ],sort_keys=True).encode()).hexdigest()
            previous = row.metadata.get("request_fingerprint")
            # Resend retries must reuse identical request bytes. Changed current
            # content is cancelled, never sent using stale publication details.
            if previous and previous != fingerprint:
                row.state, row.last_error = "cancelled", "content_changed"
            else:
                row.metadata["request_fingerprint"] = fingerprint
                try:
                    row.provider_message_id = send(row=row,recipient=recipient.email,subject=subject,text=text,headers=headers)
                    row.state, row.accepted_at, row.last_error = "accepted", timezone.now(), ""
                except DeliveryError as exc:
                    row.last_error = exc.code
                    maximum = min(10,max(1,getattr(settings,"NOTIFICATION_MAX_ATTEMPTS",5)))
                    row.state = "pending" if exc.retryable and row.attempts<maximum else "failed"
                    row.available_at = timezone.now()+timedelta(seconds=min(3600,30*(2**(row.attempts-1))))
        if row.state in ("accepted", "cancelled", "failed"):
            row.recipient, row.text_body, row.metadata = "", "", {}
        row.lease_token, row.lease_until = None,None
        row.save()
        return row.state
