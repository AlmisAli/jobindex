\set ON_ERROR_STOP on
\getenv demo_password JOBINDEX_DEMO_PASSWORD
\if :{?demo_password}
    SELECT length(:'demo_password') > 0 AS demo_password_present \gset
\else
    \set demo_password_present false
\endif
\if :demo_password_present
\else
    \echo 'JOBINDEX_DEMO_PASSWORD must be set and nonempty.'
    \quit 1
\endif

-- Explicit opt-in AFTER migrations; never runs as ordinary database initialization.
-- Reapplying does not rotate the existing role password or grant raw-table access.
SELECT format(
    'CREATE ROLE jobindex_demo LOGIN NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS PASSWORD %L',
    :'demo_password'
)
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'jobindex_demo')
\gexec

GRANT CONNECT ON DATABASE jobindex_dev TO jobindex_demo;
GRANT USAGE ON SCHEMA public TO jobindex_demo;
GRANT SELECT ON public.postings_synthetic_demo TO jobindex_demo;
ALTER ROLE jobindex_demo SET default_transaction_read_only = on;
