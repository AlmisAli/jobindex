import uuid
from django.db import models
from django.utils import timezone

class Recipient(models.Model):
    user_id = models.BigIntegerField(primary_key=True)
    email = models.EmailField()
    is_active = models.BooleanField()
    verified_at = models.DateTimeField(null=True)
    alerts_enabled = models.BooleanField()
    unsubscribe_nonce = models.UUIDField()

    class Meta:
        managed = False
        db_table = "notifications_recipients"

class Subscription(models.Model):
    id = models.BigIntegerField(primary_key=True)
    user_id = models.BigIntegerField()
    parameters = models.JSONField()
    created_at = models.DateTimeField()
    alerts_enabled = models.BooleanField()

    class Meta:
        managed = False
        db_table = "notifications_subscriptions"

class Outbox(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user_id = models.BigIntegerField()
    kind = models.CharField(max_length=16, choices=[(x,x) for x in ("verification", "reset", "alert")])
    recipient = models.EmailField()
    subject = models.CharField(max_length=255)
    text_body = models.TextField()
    dedupe_key = models.CharField(max_length=200, unique=True)
    metadata = models.JSONField(default=dict)
    state = models.CharField(max_length=16, default="pending", choices=[(x,x) for x in ("pending", "leased", "accepted", "cancelled", "failed")])
    attempts = models.PositiveIntegerField(default=0)
    available_at = models.DateTimeField(default=timezone.now)
    expires_at = models.DateTimeField()
    lease_until = models.DateTimeField(null=True)
    lease_token = models.UUIDField(null=True)
    last_error = models.CharField(max_length=40, blank=True)
    provider_message_id = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    accepted_at = models.DateTimeField(null=True)

    class Meta:
        indexes = [models.Index(fields=["state", "available_at"], name="outbox_due_idx"), models.Index(fields=["user_id", "state"], name="outbox_user_idx")]

class AlertDelivery(models.Model):
    subscription_id = models.BigIntegerField()
    job_id = models.BigIntegerField()
    outbox = models.OneToOneField(Outbox, null=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["subscription_id", "job_id"], name="alert_subscription_job_unique")]
