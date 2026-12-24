# Local Django and PostgreSQL development

## Scope and safety

The owner selected **host Python in a virtual environment, with PostgreSQL in Docker**, not an application container. This feature provides a working local database-readiness endpoint and isolated database identities. It does not implement the posting schema, ingestion, search, accounts or deployment. No source is approved or enabled.

Use only disposable local development data. The database port is bound to `127.0.0.1`; run Django on `127.0.0.1` too. These settings intentionally do not configure TLS, production serving, authentication, private remote administration or backups. Do not use this environment for live-source content, personal data, shared hosting or public exposure. Those require the existing security gates and separate approval.

## Prerequisites and dependency policy

- Windows with Python 3.12 and Docker Desktop in Linux-container mode. Use `py -3.12` explicitly: on the reviewed workstation, plain `python` selects 3.11.7 instead.
- Docker Compose v2 or newer. Start Docker Desktop before database commands; `docker desktop start` is supported by the installed CLI.
- Django 5.2 LTS, supported through April 2028 according to the [official release policy](https://www.djangoproject.com/download/); Python compatibility is documented in the [installation FAQ](https://docs.djangoproject.com/en/5.2/faq/install/#what-python-version-can-i-use-with-django).
- PostgreSQL 18.7 in the digest-pinned official Debian Bookworm image. Version 18 is supported through November 2030 according to the [PostgreSQL policy](https://www.postgresql.org/support/versioning/). The [official image documentation](https://github.com/docker-library/docs/blob/master/postgres/README.md) specifies initialization behavior and the PostgreSQL 18+ data-volume location.
- Psycopg 3 binary distribution for local Windows development; no local compiler or PostgreSQL client installation required. Its [installation guidance](https://www.psycopg.org/psycopg3/docs/basic/install.html) distinguishes this from a deployment driver/build choice.

The reviewed installed Python is 3.12.10. It demonstrates local compatibility, **not that the interpreter is the current security patch**. Django officially supports the latest micro release of each supported Python series. Upgrade/review the interpreter before using an operated environment; the dependency audit below does not audit Python, Docker Desktop or operating-system vulnerabilities. No machine-wide interpreter upgrade is performed by this feature.

## Create the host environment

From the repository root in PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip --isolated install --require-hashes --only-binary=:all: --index-url https://pypi.org/simple -r requirements-dev.txt
```

Activation is optional; using the explicit executable avoids execution-policy changes and interpreter ambiguity. `.venv`, bytecode and local `.env` files are ignored. The application does not automatically load `.env` files. Never put real secrets in committed files, shell commands shared as evidence, issue text or URLs.

`requirements.txt` locks runtime dependencies; `requirements-dev.txt` additionally locks pip-tools and pip-audit. Input constraints live in the corresponding `.in` files. Locks include hashes and were generated on Windows/Python 3.12. A future deployment target needs its own dependency/platform review, not an assumption that a local lock proves deployment compatibility.

## Supply local secrets

For a **fresh, disposable database**, generate independent values in the current PowerShell session without printing them:

```powershell
function New-LocalSecret {
    $bytes = New-Object byte[] 48
    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    try {
        $rng.GetBytes($bytes)
        [Convert]::ToBase64String($bytes)
    } finally {
        $rng.Dispose()
    }
}
$env:DJANGO_SECRET_KEY = New-LocalSecret
$env:JOBINDEX_POSTGRES_PASSWORD = New-LocalSecret
$env:JOBINDEX_MIGRATION_PASSWORD = New-LocalSecret
$env:JOBINDEX_DB_PASSWORD = New-LocalSecret
```

`DJANGO_SECRET_KEY` and `JOBINDEX_DB_PASSWORD` are required by Django; missing values fail startup rather than falling back to an example secret. Compose separately requires all three database passwords. `JOBINDEX_DB_PORT` optionally changes the host port from 55432; Django and Compose read the same variable. The database name and runtime username are fixed to `jobindex_dev` and `jobindex_runtime` for this local environment.

Secrets are session-local, not persisted by the project. Keep the original database credentials in an appropriate private password store if retaining the volume across sessions. **Do not regenerate credentials against an existing volume and expect rotation:** official image initialization runs only on an empty data directory. Updating environment values does not change existing role passwords or apply edited initialization SQL. Changing existing credentials/permissions needs an explicit database change; a destructive volume reset is not an automatic repair.

Docker daemon administrators can inspect container environment values and access the database volume. This is a local development arrangement, not a secret-management or untrusted-multi-user isolation solution. Do not print `docker compose config`, inspect environment sections or attach raw diagnostic output to public issues. Use `docker compose config --quiet` for syntax validation without resolved secrets.

## Start and exercise the runtime

In the same PowerShell session:

```powershell
docker desktop start
docker compose config --quiet
docker compose up -d --wait --wait-timeout 120 db
$databaseControlSecrets = @{}
foreach ($name in "JOBINDEX_POSTGRES_PASSWORD", "JOBINDEX_MIGRATION_PASSWORD") {
    $databaseControlSecrets[$name] = [Environment]::GetEnvironmentVariable($name)
    [Environment]::SetEnvironmentVariable($name, $null, "Process")
}
try {
    .\.venv\Scripts\python.exe manage.py check
    if ($LASTEXITCODE -ne 0) { throw "Django checks failed" }
    .\.venv\Scripts\python.exe manage.py test tests
    if ($LASTEXITCODE -ne 0) { throw "Django tests failed" }
    .\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000 --noreload
} finally {
    foreach ($name in $databaseControlSecrets.Keys) {
        [Environment]::SetEnvironmentVariable($name, $databaseControlSecrets[$name], "Process")
    }
}
```

The block removes bootstrap/migration credentials from the environment inherited by Django and restores them to the database-control shell after the server exits. Do not launch the web process with all database-control secrets or use its runtime identity for schema operations.

Use a second terminal to inspect the endpoint:

```powershell
Invoke-WebRequest http://127.0.0.1:8000/health/ready/ -UseBasicParsing
```

The real endpoint executes `SELECT 1` using the runtime role. It returns `200` with `{"status":"ready"}` only after the query succeeds; database errors return `503` with `{"status":"unavailable"}` without backend details. Both responses are non-cacheable. Only GET and HEAD are allowed. Connection and statement timeouts are three seconds for bounded local diagnostics, not a production SLO. No administration, accounts, posting content or public search route is mounted. Unknown hosts are rejected; debugging disclosures are disabled.

Django's development server is not a production server. Stop it with Ctrl+C. Stop only this project's database with `docker compose stop db`; `docker compose start --wait db` restarts the same initialized data. Restarting does not require deleting the volume or regenerating credentials.

## Database privilege boundary

The initialization SQL creates:

| Identity | Purpose | Effective scope |
| --- | --- | --- |
| `postgres` | Local container bootstrap/maintenance only | Superuser inside this disposable container; never the Django runtime credential |
| `jobindex_migrator` | Future explicitly approved schema operations | Owns the application schema; no superuser, role creation, database creation, replication or RLS bypass |
| `jobindex_runtime` | Local readiness and later explicitly granted published reads | Database connect and schema usage; read-only transaction default; no schema ownership, object creation, migration membership or automatic grants to future tables/functions |

There are no job/account models or migrations in this feature, so no application tables or migration command using the protected role are introduced. The migration identity is not used by web settings. Future published views/table grants require a field-level design; there is deliberately no blanket default SELECT grant to every future table. Ingestion credentials remain a later approved feature.

## Maintain dependencies

After reviewing dependency changes, regenerate both locks in the Windows/Python 3.12 environment:

```powershell
.\.venv\Scripts\python.exe -m piptools compile --generate-hashes --allow-unsafe --strip-extras --index-url https://pypi.org/simple --output-file requirements.txt requirements.in
.\.venv\Scripts\python.exe -m piptools compile --generate-hashes --allow-unsafe --strip-extras --index-url https://pypi.org/simple --output-file requirements-dev.txt requirements-dev.in
.\.venv\Scripts\python.exe -m pip --isolated install --require-hashes --only-binary=:all: --index-url https://pypi.org/simple -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m pip_audit -r requirements-dev.txt --disable-pip --no-deps
```

Review advisories and licenses, rerun the actual PostgreSQL/HTTP checks after updates, and commit cohesive dependency changes. An audit reports known advisories at that time, not proof of a vulnerability-free system. Refresh the PostgreSQL image digest deliberately after reviewing its upstream patch/image changes and repeating the smoke run; digest pinning must not mean indefinite stale-image use. No automated updater or CI provider is selected here.

Installed metadata identifies Django and pip-tools as BSD-3-Clause, and Psycopg/Psycopg-binary as LGPL-3.0-only. Pip-audit supplies an Apache Software License classifier, without a license expression/version in that metadata. These are observed dependency metadata, not a legal clearance or a project license selection. No third-party package sources or wheels are vendored into the repository.

## Data and cleanup

The named Compose volume persists across container recreation. This feature stores no jobs or personal records. Stop the database when not in use. Local demonstration data may be removed only from a disposable dataset you own; `docker compose down` removes this project's containers/network but preserves its volume. Adding `--volumes` deletes the database and is destructive: do not run it against useful or unrelated data as troubleshooting advice.

There is no backup, restoration, shared deployment or production retention policy in this local-only feature. Those remain gates before operating real workloads.

## Executed verification

The coordinating assistant exercised the working feature on Windows using Python 3.12.10, Django 5.2.20, Psycopg 3.3.11, Docker client 29.2.1, Compose 5.0.2 and PostgreSQL 18.7. Credentials were independently generated in memory for a uniquely named disposable Compose project; no secret values or third-party job data were stored in the repository.

| Check | Actual result |
| --- | --- |
| Hash-locked installation; `pip check` | Runtime/development locks installed successfully; no broken requirements |
| `pip_audit -r requirements-dev.txt --disable-pip --no-deps` | No known vulnerabilities reported; Python/OS/Docker/image vulnerabilities are not covered by this package audit |
| `manage.py check` | No issues, none silenced |
| `manage.py test tests --verbosity 2` | One focused database-error regression passed; no test database needed. Initial connection-proxy patch interfered with Django test teardown; replacing only the view module's connection reference fixed test isolation, then the regression passed. |
| Required secret missing | Startup failed for each absent required value; diagnostic output did not contain credential values |
| Fresh PostgreSQL initialization and identity | Healthy fresh container; actual identity `jobindex_runtime`; PostgreSQL 18.7; runtime read-only default on |
| Privilege boundary | Migration role created a disposable probe table. Runtime was denied reads of that table, `CREATE TABLE` even after disabling its read-only default, and `SET ROLE jobindex_migrator`. Neither application role had superuser/create-database/create-role/replication/RLS-bypass flags. Probe table removed afterward. |
| Actual loopback HTTP | `manage.py runserver --noreload` served GET/HEAD readiness as 200/non-cacheable; POST returned 405; unapproved Host returned 400; database port mapping was loopback-only. The web process did not inherit bootstrap/migration credentials. |
| Actual database outage/recovery | Stopping only the smoke database changed readiness to 503 with the bounded generic response; restarting the same initialized database restored 200 without a volume reset |

The smoke HTTP process and its assistant-created Compose container/network/volume were removed afterward; default development resources and user databases were not targeted. The virtual environment remains available, and Docker Desktop was not stopped globally. No application UI, posting ingestion, worker isolation, public/private deployed network assessment, TLS, backup/restore, full image/OS scan or performance benchmark was exercised. Passing these checks does not satisfy those future gates.


## Feature issue brief — not created on GitHub

- **Title:** Run host Django against loopback-only containerized PostgreSQL.
- **Approved scope:** The owner selected host virtualenv plus Docker PostgreSQL. Implement the corresponding local runtime, readiness response, explicit credentials, separated database roles, dependency locks, local instructions and a real smoke run. Do not infer full schema, source, public deployment, CI or account-feature approval.
- **Acceptance:** Locked dependencies install in the virtualenv; fresh PostgreSQL initialization creates separate roles; Django connects using the non-owner runtime identity; GET/HEAD readiness works and database failure is private/non-cacheable 503; runtime cannot perform DDL/read private migration-owned tables; missing secrets fail startup; both server and database bind locally; actual commands/results and limitations are reported.
- **Security mapping:** SEC-001/002/003 for local boundaries, SEC-022 for secret handling, SEC-025 for dependency provenance and auditing; broader I/P/A/O gates remain unsatisfied and are not waived by local smoke evidence.
- **Verification plan:** Real isolated Compose project plus HTTP requests and PostgreSQL role/denial checks; a focused database-failure regression test; dependency integrity/advisory checks; Markdown/link validation. No source requests, production data, global package installation, push, merge or deployment.
- **AI disclosure:** Implemented and checked by the coordinating AI assistant; owner-approved layout is distinct from human acceptance of the finished feature. No independent review, issue number or remote issue publication is claimed.
