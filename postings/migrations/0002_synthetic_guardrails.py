from django.db import migrations


FORWARD_SQL = """
ALTER TABLE public.postings_postingcompensation
    ADD CONSTRAINT compensation_location_same_posting
    FOREIGN KEY (location_id, posting_id)
    REFERENCES public.postings_postinglocation (id, posting_id)
    ON DELETE CASCADE DEFERRABLE INITIALLY DEFERRED;

CREATE FUNCTION public.postings_protect_authorization_revision()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'Source authorization revisions are immutable; append a revision.'
        USING ERRCODE = '23514';
END;
$$;
REVOKE ALL ON FUNCTION public.postings_protect_authorization_revision() FROM PUBLIC;
CREATE TRIGGER authorization_revision_immutable
    BEFORE UPDATE ON public.postings_sourceauthorization
    FOR EACH ROW EXECUTE FUNCTION public.postings_protect_authorization_revision();

CREATE FUNCTION public.postings_protect_scope_identity()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF ROW(NEW.scope_key, NEW.kind, NEW.provider, NEW.tenant, NEW.region)
       IS DISTINCT FROM ROW(OLD.scope_key, OLD.kind, OLD.provider, OLD.tenant, OLD.region) THEN
        RAISE EXCEPTION 'Source scope identity is immutable; create a distinct scope.'
            USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END;
$$;
REVOKE ALL ON FUNCTION public.postings_protect_scope_identity() FROM PUBLIC;
CREATE TRIGGER scope_identity_immutable
    BEFORE UPDATE ON public.postings_sourcescope
    FOR EACH ROW EXECUTE FUNCTION public.postings_protect_scope_identity();

GRANT SELECT ON TABLE public.postings_sourcescope,
    public.postings_sourceauthorization TO jobindex_ingest;
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public.postings_job,
    public.postings_ingestionrun, public.postings_sourceposting,
    public.postings_postinglocation, public.postings_postingcompensation TO jobindex_ingest;
GRANT USAGE ON SEQUENCE public.postings_job_id_seq,
    public.postings_ingestionrun_id_seq, public.postings_sourceposting_id_seq,
    public.postings_postinglocation_id_seq,
    public.postings_postingcompensation_id_seq TO jobindex_ingest;
GRANT SELECT ON TABLE public.django_migrations TO jobindex_runtime, jobindex_ingest;
"""

REVERSE_SQL = """
REVOKE SELECT ON TABLE public.django_migrations FROM jobindex_runtime, jobindex_ingest;
REVOKE USAGE ON SEQUENCE public.postings_job_id_seq,
    public.postings_ingestionrun_id_seq, public.postings_sourceposting_id_seq,
    public.postings_postinglocation_id_seq,
    public.postings_postingcompensation_id_seq FROM jobindex_ingest;
REVOKE SELECT, INSERT, UPDATE, DELETE ON TABLE public.postings_job,
    public.postings_ingestionrun, public.postings_sourceposting,
    public.postings_postinglocation, public.postings_postingcompensation FROM jobindex_ingest;
REVOKE SELECT ON TABLE public.postings_sourcescope,
    public.postings_sourceauthorization FROM jobindex_ingest;
DROP TRIGGER scope_identity_immutable ON public.postings_sourcescope;
DROP FUNCTION public.postings_protect_scope_identity();
DROP TRIGGER authorization_revision_immutable ON public.postings_sourceauthorization;
DROP FUNCTION public.postings_protect_authorization_revision();
ALTER TABLE public.postings_postingcompensation
    DROP CONSTRAINT compensation_location_same_posting;
"""


class Migration(migrations.Migration):
    dependencies = [("postings", "0001_initial")]
    operations = [migrations.RunSQL(FORWARD_SQL, REVERSE_SQL)]
