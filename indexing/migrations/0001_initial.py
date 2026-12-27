from django.db import migrations, models
import django.db.models.deletion
import django.utils.timezone

class Migration(migrations.Migration):
    initial = True
    dependencies = [('postings', '0004_catalog_models')]
    operations = [
migrations.CreateModel(name='SourceIntegration', fields=[('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
('scope', models.OneToOneField('postings.SourceScope', on_delete=django.db.models.deletion.PROTECT, related_name='integration')),
('adapter', models.CharField(max_length=32)),
('endpoint', models.TextField()),
('configuration', models.JSONField(default=dict)),
('enabled', models.BooleanField(default=False)),
('interval_seconds', models.PositiveIntegerField(default=3600)),
('max_bytes', models.PositiveIntegerField(default=262144)),
('max_records', models.PositiveIntegerField(default=100)),
('timeout_seconds', models.PositiveIntegerField(default=15)),
('daily_request_limit', models.PositiveIntegerField(default=24)),
('max_attempts', models.PositiveIntegerField(default=3)),
('lease_seconds', models.PositiveIntegerField(default=300)),
('next_due_at', models.DateTimeField(default=django.utils.timezone.now)),
('lease_until', models.DateTimeField(null=True)),
('lease_token', models.UUIDField(null=True)),
('consecutive_failures', models.PositiveIntegerField(default=0)),
('quota_day', models.DateField(null=True)),
('requests_today', models.PositiveIntegerField(default=0)),
('last_error', models.CharField(max_length=64, blank=True)),
('last_run', models.ForeignKey('postings.IngestionRun', null=True, on_delete=django.db.models.deletion.PROTECT))]),
migrations.CreateModel(name='WorkerIdentity', fields=[('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
('scope', models.OneToOneField('postings.SourceScope', on_delete=django.db.models.deletion.PROTECT, related_name='worker_identity')),
('db_role', models.CharField(max_length=63, unique=True))]),
migrations.CreateModel(name='SourceCandidate', fields=[('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
('scope', models.ForeignKey('postings.SourceScope', on_delete=django.db.models.deletion.PROTECT)),
('url', models.TextField()),
('provider', models.CharField(max_length=80)),
('evidence_reference', models.TextField()),
('created_at', models.DateTimeField(default=django.utils.timezone.now))], options={'constraints': [models.UniqueConstraint(fields=['scope', 'url'], name='candidate_scope_url_unique')]}),
migrations.CreateModel(name='GroupingAudit', fields=[('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
('operation', models.CharField(max_length=16)),
('posting_ids', models.JSONField()),
('previous_jobs', models.JSONField()),
('target_job', models.ForeignKey('postings.Job', null=True, on_delete=django.db.models.deletion.PROTECT)),
('reason', models.TextField()),
('actor', models.CharField(max_length=63)),
('created_at', models.DateTimeField(default=django.utils.timezone.now))]),
migrations.CreateModel(name='RemovalAudit', fields=[('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
('scope', models.ForeignKey('postings.SourceScope', on_delete=django.db.models.deletion.PROTECT)),
('run', models.ForeignKey('postings.IngestionRun', null=True, on_delete=django.db.models.deletion.PROTECT)),
('posting', models.ForeignKey('postings.SourcePosting', null=True, on_delete=django.db.models.deletion.SET_NULL)),
('policy_reference', models.TextField()),
('reason', models.CharField(max_length=24)),
('created_at', models.DateTimeField(default=django.utils.timezone.now))])
]
