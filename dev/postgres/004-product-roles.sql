\set ON_ERROR_STOP on
-- Run explicitly as the bootstrap administrator AFTER product migrations, not initdb.
-- Secrets are read from this psql process only; existing passwords are never changed.
\set web_password ''
\set notify_password ''
\set ops_password ''
\set backup_password ''
\getenv web_password JOBINDEX_WEB_PASSWORD
\getenv notify_password JOBINDEX_NOTIFY_PASSWORD
\getenv ops_password JOBINDEX_OPS_PASSWORD
\getenv backup_password JOBINDEX_BACKUP_PASSWORD
SELECT length(:'web_password') > 0 AND length(:'notify_password') > 0
    AND length(:'ops_password') > 0 AND length(:'backup_password') > 0 AS secrets_present \gset
\if :secrets_present
\else
    \echo 'Set nonempty JOBINDEX_WEB_PASSWORD, JOBINDEX_NOTIFY_PASSWORD, JOBINDEX_OPS_PASSWORD and JOBINDEX_BACKUP_PASSWORD.'
    \quit 1
\endif

BEGIN;
-- Resolving every required relation/function fails before any role changes if migrations
-- are absent. The public views and functions are the migration0005 ABI.
SELECT 'public.postings_public_display'::regclass, 'public.postings_public_api'::regclass,
    'public.postings_public_notify'::regclass, 'public.notifications_recipients'::regclass,
    'public.notifications_subscriptions'::regclass, 'public.notifications_queue_status'::regclass,
    'public.indexing_workeridentity'::regclass, 'public.catalog_requestlimit'::regclass,
    'public.postings_worker_scope()'::regprocedure,
    'public.postings_lock_source_scope(bigint)'::regprocedure,
    'public.postings_purge_source(bigint,bigint,text)'::regprocedure;
DO $check$
BEGIN
    IF (SELECT count(*) FROM django_migrations WHERE
        (app, name) IN (('postings','0005_public_boundaries'), ('accounts','0001_initial'),
            ('catalog','0001_initial'), ('notifications','0001_initial'), ('indexing','0001_initial'))) <> 5
    THEN RAISE EXCEPTION 'Complete product migrations before granting capabilities'; END IF;
    IF EXISTS (
        SELECT required.name FROM (VALUES ('postings_public_allowed'), ('postings_safe_url'),
            ('postings_hosts_valid'), ('postings_string_array'), ('postings_nonblank')) AS required(name)
        WHERE NOT EXISTS (SELECT 1 FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace
            WHERE n.nspname = 'public' AND p.proname = required.name)
    ) THEN RAISE EXCEPTION 'Product safe-view helpers are not migrated'; END IF;
END
$check$;

SELECT format('CREATE ROLE %I LOGIN NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS PASSWORD %L', name, secret)
FROM (VALUES ('jobindex_web', :'web_password'), ('jobindex_notify', :'notify_password'),
    ('jobindex_ops', :'ops_password'), ('jobindex_backup', :'backup_password')) AS roles(name, secret)
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = roles.name)
\gexec
SELECT 'CREATE ROLE jobindex_source_worker NOLOGIN INHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS'
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'jobindex_source_worker')
\gexec
-- Reassert attributes without rotating passwords. These roles never own schema objects.
ALTER ROLE jobindex_web LOGIN NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
ALTER ROLE jobindex_notify LOGIN NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
ALTER ROLE jobindex_ops LOGIN NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
ALTER ROLE jobindex_backup LOGIN NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
ALTER ROLE jobindex_source_worker NOLOGIN INHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
-- Remove inherited/SET ROLE capabilities on reruns; memberships INTO the worker
-- group are preserved, while the group itself cannot inherit other capabilities.
SELECT format('REVOKE %I FROM %I', parent.rolname, member.rolname)
FROM pg_auth_members m JOIN pg_roles parent ON parent.oid = m.roleid
JOIN pg_roles member ON member.oid = m.member
WHERE member.rolname IN ('jobindex_web','jobindex_notify','jobindex_ops','jobindex_backup','jobindex_source_worker')
\gexec
DO $ownership$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_class c JOIN pg_roles r ON r.oid = c.relowner
        WHERE r.rolname IN ('jobindex_web','jobindex_notify','jobindex_ops','jobindex_backup','jobindex_source_worker'))
       OR EXISTS (SELECT 1 FROM pg_namespace n JOIN pg_roles r ON r.oid = n.nspowner
        WHERE r.rolname IN ('jobindex_web','jobindex_notify','jobindex_ops','jobindex_backup','jobindex_source_worker'))
       OR EXISTS (SELECT 1 FROM pg_proc p JOIN pg_roles r ON r.oid = p.proowner
        WHERE r.rolname IN ('jobindex_web','jobindex_notify','jobindex_ops','jobindex_backup','jobindex_source_worker'))
       OR EXISTS (SELECT 1 FROM pg_database d JOIN pg_roles r ON r.oid = d.datdba
        WHERE r.rolname IN ('jobindex_web','jobindex_notify','jobindex_ops','jobindex_backup','jobindex_source_worker'))
    THEN RAISE EXCEPTION 'Capability roles must not own database objects'; END IF;
END
$ownership$;

-- Reset old object/column grants before applying this exact allowlist. No default
-- privileges are added: future migrations require an explicit grant review.
REVOKE ALL PRIVILEGES ON ALL TABLES IN SCHEMA public FROM jobindex_web, jobindex_notify, jobindex_ops, jobindex_backup, jobindex_source_worker;
SELECT format('REVOKE ALL PRIVILEGES (%s) ON TABLE %I.%I FROM jobindex_web, jobindex_notify, jobindex_ops, jobindex_backup, jobindex_source_worker',
    string_agg(quote_ident(a.attname), ', ' ORDER BY a.attnum), n.nspname, c.relname)
FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
JOIN pg_attribute a ON a.attrelid = c.oid AND a.attnum > 0 AND NOT a.attisdropped
WHERE n.nspname = 'public' AND c.relkind IN ('r','p','v','m','f')
GROUP BY n.nspname, c.relname
\gexec
REVOKE ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public FROM jobindex_web, jobindex_notify, jobindex_ops, jobindex_backup, jobindex_source_worker;
REVOKE ALL PRIVILEGES ON ALL FUNCTIONS IN SCHEMA public FROM jobindex_web, jobindex_notify, jobindex_ops, jobindex_backup, jobindex_source_worker;
REVOKE ALL PRIVILEGES ON SCHEMA public FROM jobindex_web, jobindex_notify, jobindex_ops, jobindex_backup, jobindex_source_worker;
SELECT format('REVOKE ALL PRIVILEGES ON DATABASE %I FROM jobindex_web, jobindex_notify, jobindex_ops, jobindex_backup, jobindex_source_worker', current_database()) \gexec
SELECT format('GRANT CONNECT ON DATABASE %I TO jobindex_web, jobindex_notify, jobindex_ops, jobindex_backup, jobindex_source_worker', current_database()) \gexec
GRANT USAGE ON SCHEMA public TO jobindex_web, jobindex_notify, jobindex_ops, jobindex_backup, jobindex_source_worker;
ALTER ROLE jobindex_web SET default_transaction_read_only = off;
ALTER ROLE jobindex_notify SET default_transaction_read_only = off;
ALTER ROLE jobindex_ops SET default_transaction_read_only = off;
ALTER ROLE jobindex_backup SET default_transaction_read_only = on;

GRANT SELECT ON postings_public_display, postings_public_api TO jobindex_web;
GRANT SELECT, INSERT, UPDATE, DELETE ON accounts_user, accounts_savedjob, accounts_savedsearch,
    django_session, catalog_requestlimit TO jobindex_web;
-- Django's account deletion collector reads/removes empty permission/group links.
GRANT SELECT, DELETE ON accounts_user_groups, accounts_user_user_permissions TO jobindex_web;
GRANT SELECT, INSERT, UPDATE ON notifications_outbox TO jobindex_web;
GRANT SELECT, DELETE ON notifications_alertdelivery TO jobindex_web;
GRANT USAGE ON SEQUENCE accounts_user_id_seq, accounts_savedjob_id_seq, accounts_savedsearch_id_seq TO jobindex_web;

GRANT SELECT ON postings_public_notify, notifications_recipients, notifications_subscriptions TO jobindex_notify;
GRANT SELECT, INSERT, UPDATE ON notifications_outbox, notifications_alertdelivery TO jobindex_notify;
GRANT USAGE ON SEQUENCE notifications_alertdelivery_id_seq TO jobindex_notify;

-- Operations sees source configuration, immutable reviews and audit metadata, not
-- account data, mail bodies or source descriptions. Facts remain worker-owned.
GRANT SELECT, INSERT ON postings_sourcescope, postings_sourceauthorization TO jobindex_ops;
GRANT UPDATE (enabled) ON postings_sourcescope TO jobindex_ops;
GRANT SELECT, INSERT, UPDATE ON indexing_sourceintegration TO jobindex_ops;
GRANT SELECT ON indexing_workeridentity, postings_ingestionrun, indexing_removalaudit, notifications_queue_status TO jobindex_ops;
GRANT SELECT, INSERT ON indexing_sourcecandidate, indexing_groupingaudit, postings_job TO jobindex_ops;
GRANT SELECT (id, scope_id, job_id, application_url, employer_name, title, validation_state)
    ON postings_sourceposting TO jobindex_ops;
GRANT UPDATE (job_id) ON postings_sourceposting TO jobindex_ops;
GRANT SELECT (id, posting_id, original_text, city, region, country_code, work_model)
    ON postings_postinglocation TO jobindex_ops;
GRANT USAGE ON SEQUENCE postings_sourcescope_id_seq, postings_sourceauthorization_id_seq,
    indexing_sourceintegration_id_seq, indexing_sourcecandidate_id_seq, indexing_groupingaudit_id_seq,
    postings_job_id_seq TO jobindex_ops;
GRANT EXECUTE ON FUNCTION postings_purge_source(bigint,bigint,text) TO jobindex_ops;

-- The group has row-scoped rights only; migration0005 RLS derives scope from
-- SESSION_USER via WorkerIdentity, never a caller-controlled GUC.
GRANT SELECT ON postings_sourcescope, postings_sourceauthorization, indexing_sourceintegration,
    indexing_workeridentity, postings_job, postings_ingestionrun, postings_sourceposting,
    postings_postinglocation, postings_postingcompensation, indexing_removalaudit TO jobindex_source_worker;
GRANT INSERT ON postings_job, postings_ingestionrun, postings_sourceposting,
    postings_postinglocation, postings_postingcompensation, indexing_removalaudit TO jobindex_source_worker;
-- Discovery records candidates only; RLS binds inserts/reads to the worker scope.
GRANT SELECT, INSERT ON indexing_sourcecandidate TO jobindex_source_worker;
GRANT UPDATE ON postings_ingestionrun TO jobindex_source_worker;
GRANT UPDATE (employer_name, title, description_text, content_kind, application_url,
    application_link_kind, source_url, work_authorization_text, sponsorship_text,
    source_seniority_text, source_published_at, source_updated_at, geography,
    geographic_eligibility, technology_inclusion, seniority, classification_evidence,
    policy_version, classified_at, source_state, validation_state,
    last_observed_at, last_content_changed_at, content_revision, content_digest,
    latest_valid_run_id, latest_applied_run_id) ON postings_sourceposting TO jobindex_source_worker;
GRANT DELETE ON postings_postinglocation, postings_postingcompensation TO jobindex_source_worker;
GRANT UPDATE (next_due_at, lease_until, lease_token, consecutive_failures, quota_day,
    requests_today, last_error, last_run_id) ON indexing_sourceintegration TO jobindex_source_worker;
GRANT USAGE ON SEQUENCE postings_job_id_seq, postings_ingestionrun_id_seq,
    postings_sourceposting_id_seq, postings_postinglocation_id_seq,
    postings_postingcompensation_id_seq, indexing_removalaudit_id_seq,
    indexing_sourcecandidate_id_seq TO jobindex_source_worker;
GRANT EXECUTE ON FUNCTION postings_worker_scope() TO jobindex_source_worker, jobindex_ingest, jobindex_ops, jobindex_backup;
GRANT EXECUTE ON FUNCTION postings_lock_source_scope(bigint) TO jobindex_source_worker, jobindex_ops;

-- Safe immutable helpers read no private relations; views may invoke these as
-- the caller. Grant only these named migration-owned functions, not future ones.
SELECT format('GRANT EXECUTE ON FUNCTION %I.%I(%s) TO jobindex_web, jobindex_notify, jobindex_source_worker',
    n.nspname, p.proname, pg_get_function_identity_arguments(p.oid))
FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace
WHERE n.nspname = 'public' AND p.proname IN
    ('postings_public_allowed','postings_safe_url','postings_hosts_valid','postings_string_array','postings_nonblank')
\gexec

-- pg_dump needs all persisted product data and sequence state, but no writes,
-- nextval, DDL or BYPASSRLS. RLS backup SELECT policies must cover raw tables.
GRANT SELECT ON django_migrations, django_content_type, django_session,
    auth_permission, auth_group, auth_group_permissions, accounts_user,
    accounts_user_groups, accounts_user_user_permissions, accounts_savedjob,
    accounts_savedsearch, catalog_requestlimit, notifications_outbox,
    notifications_alertdelivery, postings_sourcescope, postings_sourceauthorization,
    postings_job, postings_ingestionrun, postings_sourceposting, postings_postinglocation,
    postings_postingcompensation, indexing_sourceintegration, indexing_workeridentity,
    indexing_sourcecandidate, indexing_groupingaudit, indexing_removalaudit TO jobindex_backup;
GRANT SELECT ON SEQUENCE django_migrations_id_seq, django_content_type_id_seq,
    auth_permission_id_seq, auth_group_id_seq, auth_group_permissions_id_seq,
    accounts_user_id_seq, accounts_user_groups_id_seq, accounts_user_user_permissions_id_seq,
    accounts_savedjob_id_seq, accounts_savedsearch_id_seq, notifications_alertdelivery_id_seq,
    postings_sourcescope_id_seq, postings_sourceauthorization_id_seq, postings_job_id_seq,
    postings_ingestionrun_id_seq, postings_sourceposting_id_seq, postings_postinglocation_id_seq,
    postings_postingcompensation_id_seq, indexing_sourceintegration_id_seq,
    indexing_workeridentity_id_seq, indexing_sourcecandidate_id_seq,
    indexing_groupingaudit_id_seq, indexing_removalaudit_id_seq TO jobindex_backup;
COMMIT;
