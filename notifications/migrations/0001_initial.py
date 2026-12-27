import uuid
import django.db.models.deletion
import django.utils.timezone
from django.db import migrations, models

class Migration(migrations.Migration):
    initial = True
    dependencies = []
    operations = [
        migrations.CreateModel(name="Recipient",fields=[("user_id",models.BigIntegerField(primary_key=True,serialize=False)),("email",models.EmailField(max_length=254)),("is_active",models.BooleanField()),("verified_at",models.DateTimeField(null=True)),("alerts_enabled",models.BooleanField()),("unsubscribe_nonce",models.UUIDField())],options={"managed":False,"db_table":"notifications_recipients"}),
        migrations.CreateModel(name="Subscription",fields=[("id",models.BigIntegerField(primary_key=True,serialize=False)),("user_id",models.BigIntegerField()),("parameters",models.JSONField()),("created_at",models.DateTimeField()),("alerts_enabled",models.BooleanField())],options={"managed":False,"db_table":"notifications_subscriptions"}),
        migrations.CreateModel(name="Outbox",fields=[
            ("id",models.UUIDField(default=uuid.uuid4,editable=False,primary_key=True,serialize=False)),
            ("user_id",models.BigIntegerField()),("kind",models.CharField(max_length=16,choices=[(x,x) for x in ("verification","reset","alert")])),
            ("recipient",models.EmailField(max_length=254)),("subject",models.CharField(max_length=255)),("text_body",models.TextField()),("dedupe_key",models.CharField(max_length=200,unique=True)),("metadata",models.JSONField(default=dict)),
            ("state",models.CharField(max_length=16,default="pending",choices=[(x,x) for x in ("pending","leased","accepted","cancelled","failed")])),("attempts",models.PositiveIntegerField(default=0)),("available_at",models.DateTimeField(default=django.utils.timezone.now)),("expires_at",models.DateTimeField()),("lease_until",models.DateTimeField(null=True)),("lease_token",models.UUIDField(null=True)),("last_error",models.CharField(max_length=40,blank=True)),("provider_message_id",models.CharField(max_length=200,blank=True)),("created_at",models.DateTimeField(auto_now_add=True)),("accepted_at",models.DateTimeField(null=True))
        ],options={"indexes":[models.Index(fields=["state","available_at"],name="outbox_due_idx"),models.Index(fields=["user_id","state"],name="outbox_user_idx")]}),
        migrations.CreateModel(name="AlertDelivery",fields=[("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),("subscription_id",models.BigIntegerField()),("job_id",models.BigIntegerField()),("created_at",models.DateTimeField(auto_now_add=True)),("outbox",models.OneToOneField(null=True,on_delete=django.db.models.deletion.SET_NULL,to="notifications.outbox"))],options={"constraints":[models.UniqueConstraint(fields=("subscription_id","job_id"),name="alert_subscription_job_unique")]}),
    ]
