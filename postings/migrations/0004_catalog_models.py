from django.db import migrations, models
import django.db.models.deletion


def catalog_fields():
    return [
        ("posting_id", models.BigIntegerField(primary_key=True, serialize=False)),
        ("job_id", models.BigIntegerField()),
        ("title", models.CharField(max_length=300)),
        ("employer_name", models.CharField(max_length=240)),
        ("description_text", models.TextField(null=True)),
        ("content_kind", models.CharField(max_length=16)),
        ("seniority", models.CharField(max_length=64, null=True)),
        ("source_seniority_text", models.TextField(null=True)),
        ("work_authorization_text", models.TextField(null=True)),
        ("sponsorship_text", models.TextField(null=True)),
        ("source_published_at", models.DateTimeField(null=True)),
        ("source_updated_at", models.DateTimeField(null=True)),
        ("first_observed_at", models.DateTimeField()),
        ("last_observed_at", models.DateTimeField()),
        ("last_content_changed_at", models.DateTimeField()),
        ("content_revision", models.PositiveIntegerField()),
        ("application_url", models.URLField(max_length=2048)),
        ("application_link_kind", models.CharField(max_length=10)),
        ("source_url", models.URLField(max_length=2048, null=True)),
        ("source_name", models.CharField(max_length=80)),
        ("attribution_text", models.TextField(null=True)),
        ("locations", models.JSONField()),
        ("compensation", models.JSONField()),
        ("index_allowed", models.BooleanField()),
    ]


class Migration(migrations.Migration):
    dependencies = [("postings", "0003_synthetic_demo")]
    operations = [
        migrations.AddField(
            model_name="job", name="created_scope",
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT,
                                    related_name="created_jobs", to="postings.sourcescope"),
        ),
        *[migrations.CreateModel(name=name, fields=catalog_fields(), options={"managed": False, "db_table": table})
          for name, table in (("PublicPosting", "postings_public_display"),
                              ("ApiPosting", "postings_public_api"),
                              ("NotificationPosting", "postings_public_notify"))],
    ]
