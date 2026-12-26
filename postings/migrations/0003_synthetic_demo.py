from django.db import migrations, models


# A policy bump requires a replacement view migration, not a wider runtime grant.
# The view owner is the protected migration role; callers have no base-table rights.
FORWARD_SQL = """
CREATE VIEW public.postings_synthetic_demo WITH (security_barrier = true) AS
SELECT p.id AS posting_id, p.title, p.employer_name, p.description_text,
       p.content_kind, p.seniority, p.source_seniority_text,
       p.work_authorization_text, p.sponsorship_text,
       p.source_published_at, p.source_updated_at, p.last_observed_at,
       COALESCE((
           SELECT jsonb_agg(jsonb_build_object(
               'location_key', l.location_key, 'original_text', l.original_text,
               'city', l.city, 'region', l.region, 'country_code', l.country_code,
               'work_model', l.work_model
           ) ORDER BY l.id)
           FROM public.postings_postinglocation l WHERE l.posting_id = p.id
       ), '[]'::jsonb) AS locations,
       COALESCE((
           SELECT jsonb_agg(jsonb_build_object(
               'scope_kind', c.scope_kind, 'scope_text', c.scope_text,
               'lower_amount', c.lower_amount::text, 'upper_amount', c.upper_amount::text,
               'currency', c.currency, 'period', c.period, 'basis', c.basis,
               'location_key', l.location_key
           ) ORDER BY c.id)
           FROM public.postings_postingcompensation c
           LEFT JOIN public.postings_postinglocation l
               ON l.id = c.location_id AND l.posting_id = c.posting_id
           WHERE c.posting_id = p.id
       ), '[]'::jsonb) AS compensation
FROM public.postings_sourceposting p
JOIN public.postings_sourcescope s ON s.id = p.scope_id
JOIN public.postings_ingestionrun r ON r.id = p.latest_valid_run_id
WHERE s.scope_key = 'synthetic:canada-tech:v1'
  AND s.kind = 'synthetic' AND s.provider = 'original-fixture'
  AND s.tenant = 'local-demo' AND s.region IS NULL AND s.enabled
  AND p.validation_state = 'valid' AND p.source_state = 'open'
  AND p.geographic_eligibility = 'eligible' AND p.technology_inclusion = 'included'
  AND p.policy_version = 'synthetic-classification-v2'
  AND p.last_observed_at <= transaction_timestamp()
  AND r.scope_id = s.id AND r.outcome IN ('succeeded', 'partial')
  AND r.observed_at = p.last_observed_at
  AND NOT EXISTS (
      SELECT 1 FROM public.postings_sourceposting other
      WHERE other.job_id = p.job_id AND other.id <> p.id
  )
  AND (SELECT count(*) FROM public.postings_postinglocation l WHERE l.posting_id = p.id) <= 20
  AND (SELECT count(*) FROM public.postings_postingcompensation c WHERE c.posting_id = p.id) <= 20;
"""


class Migration(migrations.Migration):
    dependencies = [("postings", "0002_synthetic_guardrails")]
    operations = [
        migrations.CreateModel(
            name="SyntheticDemoPosting",
            fields=[
                ("posting_id", models.BigIntegerField(primary_key=True, serialize=False)),
                ("title", models.CharField(max_length=300)),
                ("employer_name", models.CharField(max_length=240)),
                ("description_text", models.TextField()),
                ("content_kind", models.CharField(max_length=16)),
                ("seniority", models.CharField(max_length=16)),
                ("source_seniority_text", models.TextField(null=True)),
                ("work_authorization_text", models.TextField(null=True)),
                ("sponsorship_text", models.TextField(null=True)),
                ("source_published_at", models.DateTimeField(null=True)),
                ("source_updated_at", models.DateTimeField(null=True)),
                ("last_observed_at", models.DateTimeField()),
                ("locations", models.JSONField()),
                ("compensation", models.JSONField()),
            ],
            options={"managed": False, "db_table": "postings_synthetic_demo"},
        ),
        migrations.RunSQL(FORWARD_SQL, "DROP VIEW public.postings_synthetic_demo;"),
    ]
