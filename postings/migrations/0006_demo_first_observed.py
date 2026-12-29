from importlib import import_module

from django.db import migrations, models


ORIGINAL_VIEW = import_module("postings.migrations.0003_synthetic_demo").FORWARD_SQL
FORWARD_SQL = ORIGINAL_VIEW.replace("CREATE VIEW", "CREATE OR REPLACE VIEW", 1).replace(
    "AS compensation\nFROM", "AS compensation, p.first_observed_at\nFROM", 1
)
REVERSE_SQL = "DROP VIEW public.postings_synthetic_demo;\n" + ORIGINAL_VIEW + """
DO $$ BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'jobindex_demo') THEN
        GRANT SELECT ON public.postings_synthetic_demo TO jobindex_demo;
    END IF;
END $$;
"""


class Migration(migrations.Migration):
    dependencies = [("postings", "0005_public_boundaries")]
    operations = [
        migrations.SeparateDatabaseAndState(
            database_operations=[migrations.RunSQL(FORWARD_SQL, REVERSE_SQL)],
            state_operations=[migrations.AddField(
                model_name="syntheticdemoposting", name="first_observed_at",
                field=models.DateTimeField(),
            )],
        ),
    ]
