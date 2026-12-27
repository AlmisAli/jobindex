\set ON_ERROR_STOP on
-- Explicit bootstrap-only provisioning after migrations and 004-product-roles.sql:
-- JOBINDEX_WORKER_PASSWORD=... psql ... --set=scope_id=123 --file=005-source-worker-role.sql
-- scope_id is a reviewed EXISTING live SourceScope ID, never an environment-derived
-- default. This script neither creates/enables a source nor grants authorization.
\if :{?scope_id}
\else
    \echo 'Pass an explicitly reviewed positive integer using --set=scope_id=ID.'
    \quit 1
\endif
SELECT :'scope_id' ~ '^[1-9][0-9]{0,18}$'
    AND CASE WHEN :'scope_id' ~ '^[1-9][0-9]{0,18}$'
        THEN :'scope_id'::numeric <= 9223372036854775807 ELSE false END AS valid_scope_id \gset
\if :valid_scope_id
\else
    \echo 'scope_id must be a canonical positive bigint integer.'
    \quit 1
\endif
\set worker_password ''
\getenv worker_password JOBINDEX_WORKER_PASSWORD
SELECT length(:'worker_password') > 0 AS worker_password_present \gset
\if :worker_password_present
\else
    \echo 'JOBINDEX_WORKER_PASSWORD must be set and nonempty.'
    \quit 1
\endif

BEGIN;
SELECT 'public.indexing_workeridentity'::regclass, 'public.postings_sourcescope'::regclass,
    'public.postings_worker_scope()'::regprocedure,
    'public.postings_lock_source_scope(bigint)'::regprocedure;
DO $prerequisite$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM django_migrations WHERE app = 'postings' AND name = '0005_public_boundaries')
        OR NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'jobindex_source_worker'
            AND NOT rolcanlogin AND NOT rolsuper AND NOT rolcreatedb AND NOT rolcreaterole
            AND NOT rolreplication AND NOT rolbypassrls
            AND has_function_privilege(oid, 'public.postings_worker_scope()', 'EXECUTE')
            AND has_function_privilege(oid, 'public.postings_lock_source_scope(bigint)', 'EXECUTE'))
    THEN RAISE EXCEPTION 'Run product migrations and 004-product-roles.sql first'; END IF;
END
$prerequisite$;
-- Serialize identity bindings and lock the reviewed scope through provisioning.
-- Missing/foreign-kind scopes fail before role creation and before any INSERT.
LOCK TABLE indexing_workeridentity IN SHARE ROW EXCLUSIVE MODE;
WITH reviewed AS (
    SELECT id FROM postings_sourcescope WHERE id = :'scope_id'::bigint AND kind = 'live' FOR SHARE
)
SELECT EXISTS (SELECT 1 FROM reviewed) AS reviewed_live_scope \gset
\if :reviewed_live_scope
\else
    \echo 'The reviewed scope does not exist or is not live; nothing provisioned.'
    \quit 1
\endif
SELECT 'jobindex_source_' || :'scope_id' AS worker_role \gset
SELECT NOT EXISTS (
    SELECT 1 FROM indexing_workeridentity
    WHERE (scope_id = :'scope_id'::bigint OR db_role = :'worker_role')
        AND NOT (scope_id = :'scope_id'::bigint AND db_role = :'worker_role')
) AS binding_matches \gset
\if :binding_matches
\else
    \echo 'WorkerIdentity already has a conflicting role/scope binding; nothing provisioned.'
    \quit 1
\endif
-- Reject pre-existing object ownership rather than implicitly retaining DDL powers.
SELECT NOT EXISTS (
    SELECT 1 FROM pg_roles r WHERE r.rolname = :'worker_role' AND (
        EXISTS (SELECT 1 FROM pg_class c WHERE c.relowner = r.oid)
        OR EXISTS (SELECT 1 FROM pg_namespace n WHERE n.nspowner = r.oid)
        OR EXISTS (SELECT 1 FROM pg_proc p WHERE p.proowner = r.oid)
        OR EXISTS (SELECT 1 FROM pg_database d WHERE d.datdba = r.oid)
    )
) AS worker_unowned \gset
\if :worker_unowned
\else
    \echo 'Worker login owns database objects; remove ownership before provisioning.'
    \quit 1
\endif
SELECT format('CREATE ROLE %I LOGIN INHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS PASSWORD %L',
    :'worker_role', :'worker_password')
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = :'worker_role')
\gexec
-- Existing password is preserved; no password is placed in process-global settings.
SELECT format('ALTER ROLE %I LOGIN INHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS', :'worker_role') \gexec
SELECT format('REVOKE %I FROM %I', parent.rolname, :'worker_role')
FROM pg_auth_members m JOIN pg_roles parent ON parent.oid = m.roleid
JOIN pg_roles member ON member.oid = m.member WHERE member.rolname = :'worker_role'
\gexec
-- All effective application privileges come from the one reviewed capability group.
SELECT format('REVOKE ALL PRIVILEGES ON ALL TABLES IN SCHEMA public FROM %I', :'worker_role') \gexec
SELECT format('REVOKE ALL PRIVILEGES (%s) ON TABLE %I.%I FROM %I',
    string_agg(quote_ident(a.attname), ', ' ORDER BY a.attnum), n.nspname, c.relname, :'worker_role')
FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
JOIN pg_attribute a ON a.attrelid = c.oid AND a.attnum > 0 AND NOT a.attisdropped
WHERE n.nspname = 'public' AND c.relkind IN ('r','p','v','m','f')
GROUP BY n.nspname, c.relname
\gexec
SELECT format('REVOKE ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public FROM %I', :'worker_role') \gexec
SELECT format('REVOKE ALL PRIVILEGES ON ALL FUNCTIONS IN SCHEMA public FROM %I', :'worker_role') \gexec
SELECT format('REVOKE ALL PRIVILEGES ON SCHEMA public FROM %I', :'worker_role') \gexec
SELECT format('REVOKE ALL PRIVILEGES ON DATABASE %I FROM %I', current_database(), :'worker_role') \gexec
SELECT format('GRANT jobindex_source_worker TO %I', :'worker_role') \gexec
SELECT format('GRANT CONNECT ON DATABASE %I TO %I', current_database(), :'worker_role') \gexec
SELECT format('ALTER ROLE %I SET default_transaction_read_only = off', :'worker_role') \gexec
INSERT INTO indexing_workeridentity (scope_id, db_role)
SELECT :'scope_id'::bigint, :'worker_role'
WHERE NOT EXISTS (SELECT 1 FROM indexing_workeridentity
    WHERE scope_id = :'scope_id'::bigint AND db_role = :'worker_role');
COMMIT;
