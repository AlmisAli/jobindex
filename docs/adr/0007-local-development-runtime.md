# ADR 0007: Host Django with local containerized PostgreSQL

Status: layout accepted by the owner after the explicit runtime choice. Implementation status: local Django readiness and PostgreSQL runtime implemented and smoke-verified. This is not deployment or full job-indexer acceptance.

## Problem

The project needs a runnable local Django/PostgreSQL environment before implementing the separately reviewed posting schema. Windows already has Python and Docker Desktop. The development environment must not introduce public database exposure, a runtime superuser or a silent SQLite substitute.

## Alternatives

1. **Host virtual environment and containerized PostgreSQL:** direct Python debugging, reuse installed tools, and a reproducible database image without an application image. Host interpreter/platform differences remain.
2. **Django and PostgreSQL in Docker Compose:** a more uniform Linux application runtime, but an additional image and Windows bind-mount/debugging configuration before deployment design needs them.

## Decision and reasoning

Choose option 1. Run Django in a project-local Python virtual environment. Compose manages only the local database, bound to `127.0.0.1`; run the development HTTP server on loopback too. This does not select application containerization, hosting, CI, a queue or deployment tooling.

Implementation choices use Python 3.12, Django 5.2 LTS, Psycopg 3 binary wheels for Windows, and the official PostgreSQL 18.7 Bookworm image pinned to its observed manifest digest. Pip-tools generates hash-locked runtime/development requirements, and pip-audit checks known Python-package advisories. See the [local instructions and upstream support references](../local-development.md). The installed Python 3.12.10 is an explicitly documented older micro release, not a production interpreter approval.

Bootstrap, schema migration and runtime database identities are separate. This initial runtime gave web only connect/schema usage and a read-only transaction default, with no automatic future-table/function grants. Migration ownership grants no superuser, database creation or role management. [ADR 0008](0008-synthetic-posting-ingestion.md) later adds explicit migration-metadata SELECT and a separate synthetic ingestion role, not web access to posting facts. Launch each process with only its own database password and the application secret.

The local `/health/ready/` endpoint executes a database query. It permits GET/HEAD, returns non-cacheable 200 or 503, and never returns backend diagnostics. No job API, admin, authentication or posting models are mounted/implemented by this feature.

## Consequences and boundaries

- Local PostgreSQL initialization and readiness can be exercised without source access or third-party job data.
- Initialization SQL applies only to an empty data directory. A retained volume needs its original credentials; changing environment values does not rotate passwords or rerun grants.
- Docker administrators can inspect local container state/secrets. This is not untrusted-multi-user isolation or a selected production secret store.
- Local HTTP/database connections do not configure TLS. Keep this environment disposable, loopback-only and free of personal/live-source data; operated/public environments retain their security gates.
- Posting/schema recovery was separately approved and implemented in ADR 0008. Live source approvals, public representation and production database roles still require their own review.

## Verification obligations

Verify fresh initialization, actual runtime identity and denied privileged operations, real HTTP readiness, database outage/recovery, absent-secret startup refusal and dependency integrity/advisories. Evidence and limitations are recorded in [executed local verification](../local-development.md#executed-verification). No public deployment, production security assessment or indexer benchmark is implied.

Previous: [ADR 0006](0006-posting-identity.md). Next: [ADR 0008](0008-synthetic-posting-ingestion.md). Return to [architecture](../architecture.md).
