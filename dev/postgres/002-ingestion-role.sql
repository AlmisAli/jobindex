\set ON_ERROR_STOP on
\getenv ingest_password JOBINDEX_INGEST_PASSWORD

-- Also runnable against an initialized volume as the bootstrap identity:
-- psql -U postgres -d jobindex_dev -f /docker-entrypoint-initdb.d/002-ingestion-role.sql
-- The existing role password is deliberately never changed.
SELECT length(:'ingest_password') > 0 AS ingest_password_present \gset
\if :ingest_password_present
\else
    \echo 'JOBINDEX_INGEST_PASSWORD must be set and nonempty.'
    \quit 1
\endif

SELECT format(
    'CREATE ROLE jobindex_ingest LOGIN NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS PASSWORD %L',
    :'ingest_password'
)
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'jobindex_ingest')
\gexec

GRANT CONNECT ON DATABASE jobindex_dev TO jobindex_ingest;
GRANT USAGE ON SCHEMA public TO jobindex_ingest;
GRANT CONNECT ON DATABASE postgres TO jobindex_migrator;
