from django.db import migrations
from ._unicode_controls import UNICODE_CONTROLS


HELPERS = r"""
CREATE FUNCTION public.postings_nonblank(value text) RETURNS boolean
LANGUAGE sql IMMUTABLE SET search_path = pg_catalog, public AS $$
 SELECT value IS NOT NULL AND length(btrim(value,U&' \0009\000A\000B\000C\000D\001C\001D\001E\001F\0085\00A0\1680\2000\2001\2002\2003\2004\2005\2006\2007\2008\2009\200A\2028\2029\202F\205F\3000')) > 0
$$;

CREATE FUNCTION public.postings_string_array(value jsonb) RETURNS boolean
LANGUAGE plpgsql IMMUTABLE SET search_path = pg_catalog, public AS $$
BEGIN
  IF jsonb_typeof(value) IS DISTINCT FROM 'array' THEN RETURN false; END IF;
  RETURN NOT EXISTS (SELECT FROM jsonb_array_elements(value) item WHERE jsonb_typeof(item) <> 'string');
END $$;

CREATE FUNCTION public.postings_hosts_valid(value jsonb, required boolean) RETURNS boolean
LANGUAGE plpgsql IMMUTABLE SET search_path = pg_catalog, public AS $$
DECLARE host text;
BEGIN
  IF NOT public.postings_string_array(value) THEN RETURN false; END IF;
  IF required AND jsonb_array_length(value) = 0 THEN RETURN false; END IF;
  FOR host IN SELECT jsonb_array_elements_text(value) LOOP
    IF length(host) > 253 OR host <> lower(host)
       OR host !~ '^[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?(\.[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?)+$'
       OR host ~ '\.[0-9]+$' OR host ~ '(^|\.)localhost$' THEN RETURN false; END IF;
  END LOOP;
  RETURN true;
END $$;

CREATE FUNCTION public.postings_safe_url(value text, hosts jsonb) RETURNS boolean
LANGUAGE plpgsql IMMUTABLE SET search_path = pg_catalog, public AS $$
DECLARE parts text[]; authority text[];
BEGIN
  IF value IS NULL OR length(value) NOT BETWEEN 1 AND 2048
     OR value !~ '^[!-~]+$' OR strpos(value, chr(92)) > 0
     OR NOT public.postings_hosts_valid(hosts, false) THEN RETURN false; END IF;
  parts := regexp_match(value, '^https://([^/?#]+)([/?#].*)?$', 'i');
  IF parts IS NULL THEN RETURN false; END IF;
  authority := regexp_match(lower(parts[1]), '^([a-z0-9.-]+)(:([0-9]+))?$');
  IF authority IS NULL OR NOT (hosts ? authority[1]) THEN RETURN false; END IF;
  IF authority[3] IS NOT NULL AND authority[3]::numeric NOT BETWEEN 1 AND 65535 THEN RETURN false; END IF;
  RETURN true;
END $$;

CREATE FUNCTION public.postings_public_allowed(
  p public.postings_sourceposting, s public.postings_sourcescope,
  r public.postings_ingestionrun, a public.postings_sourceauthorization, operation text
) RETURNS boolean LANGUAGE plpgsql STABLE SET search_path = pg_catalog, public AS $$
DECLARE policy jsonb; resource jsonb; attribution jsonb; age_limit text;
 forbidden constant int4multirange := '__UNICODE_CONTROLS__'::int4multirange;
BEGIN
  IF operation NOT IN ('display', 'api', 'notify') OR s.kind <> 'live' OR NOT s.enabled
     OR p.scope_id <> s.id OR p.validation_state <> 'valid' OR p.source_state <> 'open'
     OR p.geographic_eligibility <> 'eligible' OR p.technology_inclusion <> 'included'
     OR p.policy_version <> 'synthetic-classification-v2' OR p.last_observed_at > statement_timestamp()
     OR r.scope_id <> s.id OR r.outcome NOT IN ('succeeded', 'partial')
     OR r.observed_at <> p.last_observed_at OR r.authorization_id IS DISTINCT FROM a.id
     OR a.scope_id <> s.id OR a.status <> 'approved' OR a.decision_at IS NULL
     OR a.decision_at > p.last_observed_at OR a.decision_at > statement_timestamp()
     OR a.valid_until IS NULL OR a.valid_until <= statement_timestamp()
     OR NOT public.postings_nonblank(a.reviewed_method) OR NOT public.postings_nonblank(a.evidence_reference)
     OR NOT public.postings_nonblank(a.approver_role) THEN RETURN false; END IF;
  IF NOT public.postings_string_array(a.permitted_actions)
     OR NOT public.postings_string_array(a.permitted_fields) THEN RETURN false; END IF;
  IF NOT (a.permitted_actions ?& ARRAY['store', 'normalize', 'display', operation])
     OR NOT (a.permitted_fields ?& ARRAY['title', 'employer_name', 'application_url', 'application_link_kind']) THEN RETURN false; END IF;
  resource := a.resource_scope;
  IF jsonb_typeof(resource) IS DISTINCT FROM 'object'
     OR resource - ARRAY['scope_key','application_hosts','source_hosts'] <> '{}'::jsonb
     OR NOT (resource ?& ARRAY['scope_key','application_hosts','source_hosts'])
     OR resource->>'scope_key' IS DISTINCT FROM s.scope_key
     OR NOT public.postings_hosts_valid(resource->'application_hosts', true)
     OR NOT public.postings_hosts_valid(resource->'source_hosts', false)
     OR NOT public.postings_safe_url(p.application_url, resource->'application_hosts') THEN RETURN false; END IF;
  policy := a.retention->'publication';
  IF jsonb_typeof(a.retention) IS DISTINCT FROM 'object' OR jsonb_typeof(policy) IS DISTINCT FROM 'object'
     OR policy - ARRAY['version','max_age_seconds','open_state','content_kinds','removal_policy_reference'] <> '{}'::jsonb
     OR NOT (policy ?& ARRAY['version','max_age_seconds','open_state','content_kinds','removal_policy_reference'])
     OR policy->>'version' IS DISTINCT FROM 'publication-v1'
     OR policy->>'open_state' IS DISTINCT FROM 'explicit'
     OR jsonb_typeof(policy->'max_age_seconds') IS DISTINCT FROM 'number'
     OR jsonb_typeof(policy->'removal_policy_reference') IS DISTINCT FROM 'string'
     OR NOT public.postings_nonblank(policy->>'removal_policy_reference')
     OR NOT public.postings_string_array(policy->'content_kinds') THEN RETURN false; END IF;
  age_limit := policy->>'max_age_seconds';
  IF length(age_limit) > 4300 OR age_limit !~ '^[1-9][0-9]*$' THEN RETURN false; END IF;
  IF jsonb_array_length(policy->'content_kinds') = 0
     OR EXISTS (SELECT FROM jsonb_array_elements_text(policy->'content_kinds') kind WHERE kind NOT IN ('snippet','full_description'))
     OR NOT (policy->'content_kinds' ? p.content_kind)
     OR EXTRACT(epoch FROM (statement_timestamp() - p.last_observed_at)) >= age_limit::numeric THEN RETURN false; END IF;
  attribution := a.attribution;
  IF attribution = '{"mode":"none"}'::jsonb THEN RETURN true; END IF;
  IF jsonb_typeof(attribution) IS DISTINCT FROM 'object'
     OR attribution - ARRAY['mode','text'] <> '{}'::jsonb
     OR NOT (attribution ?& ARRAY['mode','text'])
     OR attribution->>'mode' IS DISTINCT FROM 'source_link'
     OR jsonb_typeof(attribution->'text') IS DISTINCT FROM 'string'
     OR NOT public.postings_nonblank(attribution->>'text') OR length(attribution->>'text') > 300
     OR attribution->>'text' ~ '[<>[:cntrl:]]' OR strpos(attribution->>'text', U&'\2028') > 0
     OR strpos(attribution->>'text', U&'\2029') > 0
     OR NOT (a.permitted_fields ? 'source_url')
     OR NOT public.postings_safe_url(p.source_url, resource->'source_hosts') THEN RETURN false; END IF;
  IF EXISTS (SELECT FROM regexp_split_to_table(attribution->>'text','') ch WHERE ascii(ch) <@ forbidden) THEN RETURN false; END IF;
  RETURN true;
END $$;

CREATE FUNCTION public.postings_worker_scope() RETURNS bigint
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, public AS $$
  SELECT scope_id FROM public.indexing_workeridentity WHERE db_role = SESSION_USER
$$;

CREATE FUNCTION public.postings_lock_source_scope(p_scope bigint) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, public AS $$
BEGIN
 IF SESSION_USER <> 'jobindex_ops'
    AND NOT (SESSION_USER='jobindex_migrator' AND current_database()='jobindex_test')
    AND public.postings_worker_scope() IS DISTINCT FROM p_scope THEN
  RAISE EXCEPTION 'scope_lock_not_authorized' USING ERRCODE='42501';
 END IF;
 PERFORM id FROM public.postings_sourcescope WHERE id=p_scope FOR NO KEY UPDATE;
 IF NOT FOUND THEN RAISE EXCEPTION 'scope_not_found' USING ERRCODE='42501'; END IF;
END $$;

CREATE FUNCTION public.postings_purge_source(p_scope bigint, p_authorization bigint, p_reference text)
RETURNS bigint LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, public AS $$
DECLARE s public.postings_sourcescope; a public.postings_sourceauthorization; removed bigint;
BEGIN
  IF SESSION_USER <> 'jobindex_ops' AND NOT (SESSION_USER = 'jobindex_migrator' AND current_database() = 'jobindex_test') THEN
    RAISE EXCEPTION 'purge_not_authorized' USING ERRCODE = '42501';
  END IF;
  PERFORM pg_advisory_xact_lock(p_scope);
  SELECT * INTO s FROM public.postings_sourcescope WHERE id = p_scope FOR UPDATE;
  SELECT * INTO a FROM public.postings_sourceauthorization WHERE scope_id = p_scope ORDER BY revision DESC LIMIT 1;
  IF s.id IS NULL OR s.kind <> 'live' OR s.enabled OR a.id IS DISTINCT FROM p_authorization
     OR a.status NOT IN ('revoked','suspended','rejected')
     OR jsonb_typeof(a.retention->'disposition') IS DISTINCT FROM 'object'
     OR a.retention->'disposition' IS DISTINCT FROM jsonb_build_object('action','delete','policy_reference',p_reference)
     OR NOT public.postings_nonblank(p_reference) THEN
    RAISE EXCEPTION 'purge_policy_not_authorized' USING ERRCODE = '42501';
  END IF;
  UPDATE public.indexing_removalaudit SET posting_id = NULL WHERE scope_id = p_scope;
  DELETE FROM public.postings_postingcompensation WHERE posting_id IN (SELECT id FROM public.postings_sourceposting WHERE scope_id = p_scope);
  DELETE FROM public.postings_postinglocation WHERE posting_id IN (SELECT id FROM public.postings_sourceposting WHERE scope_id = p_scope);
  DELETE FROM public.postings_sourceposting WHERE scope_id = p_scope;
  GET DIAGNOSTICS removed = ROW_COUNT;
  RETURN removed;
END $$;

REVOKE ALL ON FUNCTION public.postings_string_array(jsonb), public.postings_hosts_valid(jsonb,boolean),
 public.postings_safe_url(text,jsonb), public.postings_public_allowed(public.postings_sourceposting,public.postings_sourcescope,public.postings_ingestionrun,public.postings_sourceauthorization,text),
 public.postings_nonblank(text), public.postings_worker_scope(), public.postings_lock_source_scope(bigint),
 public.postings_purge_source(bigint,bigint,text) FROM PUBLIC;
""".replace('__UNICODE_CONTROLS__', UNICODE_CONTROLS)


def projection(operation):
    return f"""
CREATE VIEW public.postings_public_{operation} WITH (security_barrier=true) AS
SELECT p.id AS posting_id, p.job_id, p.title, p.employer_name,
 CASE WHEN a.permitted_fields ?& ARRAY['description_text','content_kind'] THEN p.description_text END AS description_text,
 CASE WHEN a.permitted_fields ? 'content_kind' THEN p.content_kind END AS content_kind,
 CASE WHEN a.permitted_fields ? 'seniority' THEN p.seniority END AS seniority,
 CASE WHEN a.permitted_fields ? 'source_seniority_text' THEN p.source_seniority_text END AS source_seniority_text,
 CASE WHEN a.permitted_fields ? 'work_authorization_text' THEN p.work_authorization_text END AS work_authorization_text,
 CASE WHEN a.permitted_fields ? 'sponsorship_text' THEN p.sponsorship_text END AS sponsorship_text,
 CASE WHEN a.permitted_fields ? 'source_published_at' THEN p.source_published_at END AS source_published_at,
 CASE WHEN a.permitted_fields ? 'source_updated_at' THEN p.source_updated_at END AS source_updated_at,
 p.first_observed_at, p.last_observed_at, p.last_content_changed_at, p.content_revision,
 p.application_url, p.application_link_kind,
 CASE WHEN a.permitted_fields ? 'source_url' AND public.postings_safe_url(p.source_url,a.resource_scope->'source_hosts') THEN p.source_url END AS source_url,
 s.provider AS source_name,
 CASE WHEN a.attribution->>'mode' = 'source_link' THEN a.attribution->>'text' END AS attribution_text,
 CASE WHEN a.permitted_fields ? 'locations' THEN coalesce(loc.items,'[]'::jsonb) ELSE '[]'::jsonb END AS locations,
 CASE WHEN a.permitted_fields ?& ARRAY['compensation','locations'] THEN coalesce(comp.items,'[]'::jsonb) ELSE '[]'::jsonb END AS compensation,
 a.permitted_actions ? 'index' AS index_allowed
FROM public.postings_sourceposting p
JOIN public.postings_sourcescope s ON s.id=p.scope_id
JOIN public.postings_ingestionrun r ON r.id=p.latest_valid_run_id
JOIN public.postings_sourceauthorization a ON a.id=(
 SELECT latest.id FROM public.postings_sourceauthorization latest WHERE latest.scope_id=s.id ORDER BY latest.revision DESC LIMIT 1
)
LEFT JOIN LATERAL (
 SELECT count(*) AS n, jsonb_agg(jsonb_build_object('location_key',l.location_key,'original_text',l.original_text,
 'city',l.city,'region',l.region,'country_code',l.country_code,'work_model',l.work_model) ORDER BY l.id) AS items
 FROM (SELECT * FROM public.postings_postinglocation WHERE posting_id=p.id ORDER BY id LIMIT 21) l
) loc ON true
LEFT JOIN LATERAL (
 SELECT count(*) AS n,jsonb_agg(jsonb_build_object('scope_kind',c.scope_kind,'scope_text',c.scope_text,
 'lower_amount',c.lower_amount::text,'upper_amount',c.upper_amount::text,'currency',c.currency,
 'period',c.period,'basis',c.basis,'location_key',l.location_key) ORDER BY c.id) AS items
 FROM (SELECT * FROM public.postings_postingcompensation WHERE posting_id=p.id ORDER BY id LIMIT 21) c
 LEFT JOIN public.postings_postinglocation l ON l.id=c.location_id AND l.posting_id=p.id
) comp ON true
WHERE public.postings_public_allowed(p,s,r,a,'{operation}') AND loc.n<=20 AND comp.n<=20;
REVOKE ALL ON public.postings_public_{operation} FROM PUBLIC;
"""


NOTIFICATIONS = """
CREATE VIEW public.notifications_recipients WITH (security_barrier=true) AS
 SELECT id AS user_id,email,is_active,verified_at,alerts_enabled,unsubscribe_nonce FROM public.accounts_user;
CREATE VIEW public.notifications_subscriptions WITH (security_barrier=true) AS
 SELECT saved.id,saved.user_id,saved.parameters,saved.created_at,saved.alerts_enabled
 FROM public.accounts_savedsearch saved JOIN public.accounts_user u ON u.id=saved.user_id
 WHERE saved.alerts_enabled AND u.alerts_enabled AND u.is_active AND u.verified_at IS NOT NULL;
CREATE VIEW public.notifications_queue_status WITH (security_barrier=true) AS
 SELECT state,count(*) AS count,min(created_at) AS oldest_created_at FROM public.notifications_outbox GROUP BY state;
REVOKE ALL ON public.notifications_recipients,public.notifications_subscriptions,public.notifications_queue_status FROM PUBLIC;
"""

# Session identity, never a caller-controlled scope GUC or SET ROLE, binds worker rows.
# The table owner bypasses RLS for security-barrier projections and migrations only.
SCOPE_EXPRESSIONS = {
    'postings_sourcescope': 'id',
    'postings_sourceauthorization': 'scope_id',
    'postings_ingestionrun': 'scope_id',
    'postings_sourceposting': 'scope_id',
    'postings_job': 'created_scope_id',
    'postings_postinglocation': '(SELECT scope_id FROM public.postings_sourceposting WHERE id=posting_id)',
    'postings_postingcompensation': '(SELECT scope_id FROM public.postings_sourceposting WHERE id=posting_id)',
    'indexing_sourceintegration': 'scope_id',
    'indexing_workeridentity': 'scope_id',
    'indexing_sourcecandidate': 'scope_id',
    'indexing_removalaudit': 'scope_id',
}


def row_policies():
    statements = []
    for table, scope in SCOPE_EXPRESSIONS.items():
        worker = ("db_role=SESSION_USER" if table == 'indexing_workeridentity'
                  else f"({scope})=public.postings_worker_scope()")
        synthetic = ("kind='synthetic'" if table == 'postings_sourcescope'
                     else f"EXISTS (SELECT FROM public.postings_sourcescope registry WHERE registry.id=({scope}) AND registry.kind='synthetic')")
        statements.append(f"""
ALTER TABLE public.{table} ENABLE ROW LEVEL SECURITY;
CREATE POLICY product_worker ON public.{table} FOR ALL USING (
 SESSION_USER LIKE 'jobindex_source_%' AND {worker}
) WITH CHECK (SESSION_USER LIKE 'jobindex_source_%' AND {worker});
CREATE POLICY product_synthetic ON public.{table} FOR ALL USING (
 SESSION_USER='jobindex_ingest' AND {synthetic}
) WITH CHECK (SESSION_USER='jobindex_ingest' AND {synthetic});
CREATE POLICY product_ops ON public.{table} FOR ALL USING (SESSION_USER='jobindex_ops') WITH CHECK (SESSION_USER='jobindex_ops');
CREATE POLICY product_backup ON public.{table} FOR SELECT USING (SESSION_USER='jobindex_backup');
""")
    statements.append("""
ALTER TABLE public.indexing_groupingaudit ENABLE ROW LEVEL SECURITY;
CREATE POLICY product_ops ON public.indexing_groupingaudit FOR ALL USING (SESSION_USER='jobindex_ops') WITH CHECK (SESSION_USER='jobindex_ops');
CREATE POLICY product_backup ON public.indexing_groupingaudit FOR SELECT USING (SESSION_USER='jobindex_backup');
""")
    return ''.join(statements)


FORWARD = HELPERS + ''.join(projection(op) for op in ('display','api','notify')) + NOTIFICATIONS + row_policies()

# A rollback removes the new surface, but never restores broad legacy access to
# live data. Regranting a prior capability requires an explicit operator review.
REVERSE = """
DO $$ DECLARE role_name text; table_name text; BEGIN
 FOR role_name IN SELECT rolname FROM pg_roles WHERE rolname IN ('jobindex_source_worker','jobindex_ingest') LOOP
  FOR table_name IN SELECT tablename FROM pg_tables WHERE schemaname='public' AND (tablename LIKE 'postings_%' OR tablename LIKE 'indexing_%') LOOP
   EXECUTE format('REVOKE ALL ON TABLE public.%I FROM %I',table_name,role_name);
  END LOOP;
 END LOOP;
END $$;
DROP VIEW public.postings_public_display,public.postings_public_api,public.postings_public_notify,
 public.notifications_recipients,public.notifications_subscriptions,public.notifications_queue_status;
""" + ''.join(
    f'DROP POLICY {policy} ON public.{table};\n'
    for table in SCOPE_EXPRESSIONS
    for policy in ('product_worker','product_synthetic','product_ops','product_backup')
) + """
DROP POLICY product_ops ON public.indexing_groupingaudit;
DROP POLICY product_backup ON public.indexing_groupingaudit;
DROP FUNCTION public.postings_purge_source(bigint,bigint,text);
DROP FUNCTION public.postings_lock_source_scope(bigint);
DROP FUNCTION public.postings_worker_scope();
DROP FUNCTION public.postings_public_allowed(public.postings_sourceposting,public.postings_sourcescope,public.postings_ingestionrun,public.postings_sourceauthorization,text);
DROP FUNCTION public.postings_safe_url(text,jsonb);
DROP FUNCTION public.postings_hosts_valid(jsonb,boolean);
DROP FUNCTION public.postings_string_array(jsonb);
DROP FUNCTION public.postings_nonblank(text);
"""


class Migration(migrations.Migration):
    dependencies = [
        ('postings','0004_catalog_models'), ('indexing','0001_initial'),
        ('accounts','0001_initial'), ('notifications','0001_initial'), ('catalog','0001_initial'),
    ]
    operations = [migrations.RunSQL(FORWARD, REVERSE)]
