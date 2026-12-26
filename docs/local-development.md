# Local Django and PostgreSQL development

## Scope and safety

The owner selected **host Python in a virtual environment, with PostgreSQL in Docker**, then approved source-neutral persistence, network-free synthetic ingestion, classification, private synthetic PostgreSQL search and a separate local-only synthetic browser. Readiness, protected migrations, original fixtures, checkpoint recovery, private run status/search, internal eligibility, permission-filtered JSON projection and the browser are implemented. No live source, public posting/search route, account feature or deployment is implemented or approved.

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
$env:JOBINDEX_INGEST_PASSWORD = New-LocalSecret
$env:JOBINDEX_DEMO_PASSWORD = New-LocalSecret
```

Every Django profile requires `DJANGO_SECRET_KEY` and only its own database password: runtime `JOBINDEX_DB_PASSWORD`, migration `JOBINDEX_MIGRATION_PASSWORD`, ingestion `JOBINDEX_INGEST_PASSWORD`, opt-in browser `JOBINDEX_DEMO_PASSWORD`. Missing required values fail startup. Compose requires the original four database passwords, including `JOBINDEX_POSTGRES_PASSWORD`; the demo password is passed only to its explicit role-setup process. `JOBINDEX_DB_PORT` defaults to 55432 and is shared by Django/Compose. Application profiles use fixed database `jobindex_dev`; tests use explicitly disposable `jobindex_test`.

Secrets are session-local, not persisted by the project. Keep the original database credentials in an appropriate private password store if retaining the volume across sessions. **Do not regenerate credentials against an existing volume and expect rotation:** official image initialization runs only on an empty data directory. Updating environment values does not change existing role passwords or apply edited initialization SQL. Changing existing credentials/permissions needs an explicit database change; a destructive volume reset is not an automatic repair.

Docker daemon administrators can inspect container environment values and access the database volume. This is a local development arrangement, not a secret-management or untrusted-multi-user isolation solution. Do not print `docker compose config`, inspect environment sections or attach raw diagnostic output to public issues. Use `docker compose config --quiet` for syntax validation without resolved secrets.

## Initialize schema and synthetic scope

Start/update this project's container without deleting its volume. For a retained original-runtime volume, `up` installs the new SQL mount but PostgreSQL does not rerun initialization; the explicit additive `002` command below creates only the missing ingestion role and grants, never rotates an existing password. Keep the existing bootstrap/migration/runtime passwords; supply the ingestion role's original password if it already exists.

```powershell
docker desktop start
docker compose config --quiet
docker compose up -d --wait --wait-timeout 120 db
if ($LASTEXITCODE -ne 0) { throw "Database startup failed" }
docker compose exec -T -e JOBINDEX_INGEST_PASSWORD db psql -U postgres -d jobindex_dev -f /docker-entrypoint-initdb.d/002-ingestion-role.sql
if ($LASTEXITCODE -ne 0) { throw "Additive ingestion-role initialization failed" }

function Invoke-JobindexCapability {
    param(
        [ValidateSet("runtime", "migrate", "ingest", "demo")][string]$Capability,
        [string[]]$DjangoArguments
    )
    $profiles = @{
        runtime = "jobindex.settings"
        migrate = "jobindex.settings_migrate"
        ingest = "jobindex.settings_ingest"
        demo = "jobindex.settings_demo"
    }
    $passwordNames = @{
        runtime = "JOBINDEX_DB_PASSWORD"
        migrate = "JOBINDEX_MIGRATION_PASSWORD"
        ingest = "JOBINDEX_INGEST_PASSWORD"
        demo = "JOBINDEX_DEMO_PASSWORD"
    }
    $hidden = @{}
    foreach ($name in "JOBINDEX_POSTGRES_PASSWORD", "JOBINDEX_MIGRATION_PASSWORD", "JOBINDEX_DB_PASSWORD", "JOBINDEX_INGEST_PASSWORD", "JOBINDEX_DEMO_PASSWORD") {
        if ($name -ne $passwordNames[$Capability]) {
            $hidden[$name] = [Environment]::GetEnvironmentVariable($name)
            [Environment]::SetEnvironmentVariable($name, $null, "Process")
        }
    }
    try {
        & .\.venv\Scripts\python.exe manage.py @DjangoArguments "--settings=$($profiles[$Capability])"
        if ($LASTEXITCODE -ne 0) { throw "Django command failed for $Capability." }
    } finally {
        foreach ($name in $hidden.Keys) {
            [Environment]::SetEnvironmentVariable($name, $hidden[$name], "Process")
        }
    }
}

Invoke-JobindexCapability migrate @("migrate", "--noinput")
Invoke-JobindexCapability migrate @("bootstrap_synthetic")
```

The launcher temporarily removes all other database passwords from each Django child's environment and restores the control shell afterward. Keep it defined in this session for the commands below and the [fixture demonstration](data-model.md#implemented-synthetic-ingestion-path). Normal WSGI refuses privileged/demo profiles; demo WSGI requires its own profile and refuses inherited bootstrap/migration/ingestion/runtime passwords. Routine ingestion rejects the migration identity outside the test database.

Bootstrap creates only the fixed enabled original-fixture scope, not a source permission approval. A matching enabled scope is reused; a paused/mismatched scope fails without being repaired or reenabled. Operator pause checks occur at record boundaries. Do not change the immutable scope identity or insert fake live permission approvals to bypass the source gate.

## Start and exercise the runtime

In the same PowerShell session:

```powershell
Invoke-JobindexCapability runtime @("check")
Invoke-JobindexCapability runtime @("test", "tests")
Invoke-JobindexCapability runtime @("runserver", "127.0.0.1:8000", "--noreload")
```

The `tests` label above runs the focused readiness regression only; the complete PostgreSQL suite has its own protected test-database setup below. Do not use the runtime identity for migrations or fixture writes.

Use a second terminal to inspect the endpoint:

```powershell
Invoke-WebRequest http://127.0.0.1:8000/health/ready/ -UseBasicParsing
```

The real endpoint executes `SELECT 1` using the runtime role. It returns `200` with `{"status":"ready"}` only after the query succeeds; database errors return `503` with `{"status":"unavailable"}` without backend details. Both responses are non-cacheable. Only GET and HEAD are allowed. Connection and statement timeouts are three seconds for bounded local diagnostics, not a production SLO. No administration, accounts, posting content or public search route is mounted. Unknown hosts are rejected; debugging disclosures are disabled.

Django's development server is not a production server. Stop it with Ctrl+C. Stop only this project's database with `docker compose stop db`; `docker compose start --wait db` restarts the same initialized data. Restarting does not require deleting the volume or regenerating credentials.

## Inspect committed synthetic run status

After bootstrap and the [fixture demonstration](data-model.md#implemented-synthetic-ingestion-path), use the same capability launcher. The status command also works before the first run and while the synthetic scope is paused:

```powershell
Invoke-JobindexCapability ingest @("synthetic_status", "--run-key", "demo-baseline")
$page = Invoke-JobindexCapability ingest @("synthetic_status", "--limit", "2") | ConvertFrom-Json
$page
if ($null -ne $page.next_before_id) {
    Invoke-JobindexCapability ingest @("synthetic_status", "--limit", "2", "--before-id", "$($page.next_before_id)")
}
```

Omit both selectors for the latest runs. `--limit` is 1–100 (default 20); `--before-id` is the previous page's exclusive positive bigint cursor. Alternatively, `--run-key` looks up one exact case-sensitive key, at most 120 characters, and refuses a missing run. Do not combine the selectors. A missing bootstrap scope is an error, not an empty history or an instruction to auto-create it.

Output is one bounded JSON snapshot of scope enabled state and committed run IDs, outcomes, coverage, timestamps, versions, checkpoint and counters. It omits keys, digests, posting content, permission evidence and raw diagnostics. **Running does not mean alive**: a killed worker can leave a running checkpoint. Status never resumes work, refreshes posting observations or repairs a paused scope. It does not infer source health, ETA or replay compatibility; see the [full contract](data-model.md#private-operational-status).

Each page uses a PostgreSQL repeatable-read, read-only transaction without taking the producer lock. Routine status requires actual `jobindex_ingest`; runtime and normal-development migration identities are refused before private table reads. The migration identity is accepted only in `jobindex_test` for integration tests. The ingestion credential itself retains its existing write privileges outside this command; this adds no role, grant, public route or remote administration mechanism.

## Search original synthetic postings privately

After bootstrap and fixture ingestion, use the existing private ingest capability:

```powershell
Invoke-JobindexCapability ingest @("ingest_synthetic", "original-baseline.json", "--run-key", "search-baseline")
Invoke-JobindexCapability ingest @("synthetic_search", "telemetry", "--limit", "1")
Invoke-JobindexCapability ingest @("synthetic_search", "orchard")
Invoke-JobindexCapability ingest @("synthetic_search", "paper telescope")
```

With a fresh baseline, `telemetry` matches the two eligible fictional developer titles; limit 1 returns Aurora, which also matches in its description, and `has_more: true`. Equal scores use posting ID ascending, as exercised separately by controlled equal-content tests. `orchard` matches Cedar's employer/description. `paper telescope` returns no matches because the Drift record has unresolved geography/open state. Search is plain full-text AND matching with PostgreSQL `simple` configuration, not substring/web-query syntax; see the [full private contract](data-model.md#private-synthetic-full-text-search).

Output is one bounded JSON object marked `synthetic: true`, with database snapshot time, fixed scope, top results and `has_more`. Result fields are posting/external IDs, title/employer, content kind, seniority and rank; bodies, URLs, evidence and input query are not echoed as output fields. `--limit` is 1–100, default 20; query text must be nonblank, UTF-8-encodable, without NUL and at most 256 characters. No pagination, total count, structured filters, age-based expiry or full-description reconstruction.

Only the exact enabled original-fixture scope is accepted. Results require current valid/open Canadian-eligible included-role facts, singleton jobs and consistent completed/partial observation provenance. A paused/missing/mismatched scope fails without modification; unknown geography/role/open state, old policy or inconsistent observations are excluded. Unknown seniority alone does not exclude a role.

Like private status, this requires actual `jobindex_ingest` (or migrator only on disposable `jobindex_test`) and uses one repeatable-read/read-only snapshot; no row/advisory lock or write. The runtime and development migration identities are refused. The command adds no database grants, schema objects or persisted index. Its limit bounds returned rows, not query work; the existing three-second statement timeout still applies. Synthetic publication/projection remains denied, and public search/relevance/filter, source rights, delivery and deployment gates remain open.

## Browse the original synthetic postings locally

This is a **separate, opt-in local demo**, not a public search service or a change to the normal readiness server. Use the capability launcher above; direct launch from a shell containing other database passwords is deliberately refused. For a retained volume, keep the existing demo role's original password. Generate a new `JOBINDEX_DEMO_PASSWORD` with `New-LocalSecret` only when creating a missing role; the script never rotates a password.

After the schema/scope setup, run in the same PowerShell session:

```powershell
if (-not $env:JOBINDEX_DEMO_PASSWORD) { throw "Supply the demo role's original password, or a new value for a new role" }
Invoke-JobindexCapability migrate @("migrate", "--noinput")
docker compose exec -T -e JOBINDEX_DEMO_PASSWORD db psql -U postgres -d jobindex_dev -f /opt/jobindex/003-synthetic-demo-role.sql
if ($LASTEXITCODE -ne 0) { throw "Opt-in synthetic-demo role setup failed" }
Invoke-JobindexCapability ingest @("ingest_synthetic", "original-baseline.json", "--run-key", "browser-baseline")
Invoke-JobindexCapability demo @("run_synthetic_demo", "--port", "8001")
```

Open **<http://127.0.0.1:8001/>**. Browse the eligible fictional roles, search `telemetry` or `orchard`, and open a result. On fresh baseline data, Aurora and Cedar are eligible; Drift remains hidden. Results/detail preserve locations, exact compensation, predicted/snippet labels and unknowns; no application is actionable. Back navigation retains text and selected filters. At most 20 results are shown with a truthful refinement notice when more match, not a total or pagination token. See the [read-model/search contract](data-model.md#local-only-synthetic-browser-read-model).

The GET form combines location, work model and exact seniority with text search. On the original baseline:

- `telemetry` + `Ottawa` + **Hybrid** + **Mid level** returns Aurora.
- Change only work model to **Onsite**: no match. Ottawa's hybrid office cannot borrow Boston's onsite model.
- `telemetry` + `Canada` + **Remote** + **Unknown** returns Cedar, without inventing its missing career level.
- Open a result and use its back link: all four values remain selected. **Clear filters, keep search** resets only location/work model/seniority.

Location is a case-insensitive literal fragment of supplied text/city/region/country code, not inferred geography. Unknowns remain selectable. All filters apply before ranking and the result bound; detail parameters are navigation context, not a second visibility rule. See the [exact filter semantics](data-model.md#synthetic-browser-filter-semantics). For example, while the server is running:

```powershell
(Invoke-WebRequest -UseBasicParsing "http://127.0.0.1:8001/?q=telemetry&location=Ottawa&work_model=hybrid&seniority=mid").StatusCode
(Invoke-WebRequest -UseBasicParsing "http://127.0.0.1:8001/?q=telemetry&location=Ottawa&work_model=onsite&seniority=mid").StatusCode
```

Both return HTTP 200; the first contains Aurora and the second an honest empty state.

`run_synthetic_demo` binds only `127.0.0.1`, has no alternate-address option or autoreloader, and stops with Ctrl+C. Separate settings, WSGI and URL configuration never mount these pages in `jobindex.settings`. The demo identity can select only `postings_synthetic_demo`, not raw posting/registry/authorization/run tables or migration history; it has no write/DDL/sequence/role capability even if its read-only default is disabled. The mounted `003` SQL is outside automatic initialization and must run **after** migrations. If this view migration is reversed/reapplied, rerun the opt-in role script to grant the replacement view.

The local server checks actual loopback peers and localhost/127.0.0.1 Host, ignores forwarded identity headers, escapes source/query text, loads only its own CSS, permits GET/HEAD and sets `no-store`/restrictive CSP. Missing/hidden detail is 404, invalid queries are 400 and database failure is generic 503. Pausing the synthetic scope hides every view row on later requests without disclosing private operational metadata. These are not authentication or a remote-operation design. Browser history contains query URLs; enter no personal/secret text. No live-source rights, public delivery, TLS, deployment or representative relevance/performance is established.


## Database privilege boundary

The local SQL scripts create the following identities; the demo role is explicit opt-in after migration, not ordinary database initialization:

| Identity | Purpose | Effective scope |
| --- | --- | --- |
| `postgres` | Local container bootstrap/maintenance only | Superuser inside this disposable container; never the Django runtime credential |
| `jobindex_migrator` | Protected migrations and synthetic registry bootstrap | Owns application schema; no superuser, role/database creation, replication or RLS bypass. Fixture service, status and search commands accept this identity only on `jobindex_test`. |
| `jobindex_runtime` | Readiness web process | Connect/schema usage and migration-history SELECT; read-only transaction default; no private posting/registry/run reads, object creation or migration membership |
| `jobindex_ingest` | Sequential original-fixture ingestion and private status/search CLIs | Registry/authorization/migration metadata SELECT; CRUD on job/run/posting/location/compensation and necessary sequences; no registry/permission writes, DDL or role elevation |
| `jobindex_demo` | Separate loopback-only fictional search/detail browser | Application-object SELECT only on the synthetic security-barrier view; read-only transaction default; no raw/history/sequence/write/DDL/role access |

Migrations create seven posting-domain tables and enforce categorical/identity/observation/salary constraints, immutable scope identity and authorization revisions, plus same-posting salary/location ownership. The browser adds a security-barrier view and unmanaged read model, not another writable table. Classification/publication assessment and run status add no migration or database grant. There is no blanket future-table SELECT grant. See ADRs [0007](adr/0007-local-development-runtime.md#owner-approved-local-synthetic-browser-extension), [0008](adr/0008-synthetic-posting-ingestion.md), [0009](adr/0009-classification-publication-policy.md) and the [data contract](data-model.md).

The ingestion identity covers the **whole disposable synthetic dataset**, not separately protected live-source rows. No RLS, live-adapter authorization/acceptance path, worker egress sandbox or personal-data isolation assessment is implemented. The internal publication assessment does not grant database/public access or authorize retrieval. All live scopes are still refused by ingestion regardless of approval metadata. Do not introduce live/personal data into this environment.

## Run PostgreSQL regressions

Only on this owned disposable development instance, create the test database **once** through the bootstrap identity. If `jobindex_test` already exists, stop and verify its ownership/disposability instead of dropping or overwriting it; then omit creation and use the suite command. Tests flush its application data; `--keepdb` retains schema/database, not test records. The migration role deliberately stays `NOCREATEDB`.

```powershell
docker compose exec -T db psql -U postgres -d postgres -v ON_ERROR_STOP=1 -c "CREATE DATABASE jobindex_test OWNER jobindex_migrator;"
if ($LASTEXITCODE -ne 0) { throw "Test database creation failed; inspect existing ownership/data" }
docker compose exec -T db psql -U postgres -d postgres -v ON_ERROR_STOP=1 -c "REVOKE ALL ON DATABASE jobindex_test FROM PUBLIC; GRANT CONNECT, TEMPORARY ON DATABASE jobindex_test TO jobindex_migrator;"
if ($LASTEXITCODE -ne 0) { throw "Test database grants failed" }
Invoke-JobindexCapability migrate @("test", "tests", "postings", "--keepdb", "--noinput")
Invoke-JobindexCapability migrate @("makemigrations", "--check", "--dry-run", "--noinput")
```

`002` grants the migration role maintenance-database CONNECT for Django's existing-test-database inspection, not database creation. Tests use real PostgreSQL, not SQLite. The symlink test skips if Windows denies symbolic-link creation; do not describe that case as passed.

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

The named volume persists schema and synthetic rows across container recreation/restart. It contains no approved live jobs or personal records. Stop the database when unused. Remove demonstration data only from a disposable dataset you own; `docker compose down` preserves its volume, while `--volumes` deletes the database and is destructive. Never reset useful/unrelated data as automatic troubleshooting.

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

The original runtime smoke's HTTP process and assistant-created container/network/volume were removed afterward; default development resources and user databases were not targeted. The virtual environment remains, and Docker Desktop was not stopped globally. The following synthetic feature adds scoped evidence, not a public/deployed security assessment.

### Synthetic-ingestion verification

Verified 2026-12-25 UTC on `feat/synthetic-ingestion`, using the same locked Python/Django/Psycopg/PostgreSQL versions. The coordinating assistant ran a uniquely named fresh Compose project on an unused loopback port, with independently generated in-memory secrets and role-filtered child environments.

| Check | Actual result |
| --- | --- |
| Protected initial migration and bootstrap | Both migrations applied as actual `jobindex_migrator`; fixed original-fixture scope created; no source authorization approval created |
| Actual fixture CLI as `jobindex_ingest` | Baseline created three singleton jobs/postings; terminal replay returned the same run; new unchanged observation created/changed none; replacement changed one with partial coverage; invalid fixture rejected three; valid restoration reused identities |
| Stored facts and restart durability | Original Canadian/foreign locations, exact explicit/predicted location salaries, first observation and revision retained; database stop/restart preserved all five smoke postings/jobs, including two process-death examples; zero authorization approvals |
| Abrupt process death | Worker exited with code 23 during the second record's child write. First checkpoint committed; second posting/job rolled back; PostgreSQL released its session lock. Matching replay resumed running checkpoint 1 to 2 with stable first identity and exactly two created records |
| Real PostgreSQL regression suite | `manage.py test tests postings --keepdb --noinput --verbosity 1`: 33 discovered, 32 passed, one symlink-creation case skipped for missing Windows privilege |
| Policy-transition regression | Unchanged facts initially retained an older policy's wrong decision; focused regression failed before correction. After correction, new observation reevaluated current geography/evidence without incrementing content revision/change count; actual ingestion-role smoke and full suite passed |
| Schema consistency and reversible guards | `makemigrations --check --dry-run --noinput` reported no changes; guard migration reversed/reapplied successfully with five existing synthetic postings |
| Retained-volume additive SQL | Explicit `002` execution with a different supplied ingestion secret did not rotate the existing role; the original credential still executed the fixture CLI |
| Fixture checkout bytes | Windows automatic-CRLF checkout initially changed baseline bytes and would break exact replay. A fixtures-only LF attribute restored byte-identical checkout for all three original JSON files without weakening the input-digest check |
| Actual identity denials | Runtime denied posting/registry/authorization/run reads, role elevation and DDL even with read-only default turned off; ingestion denied registry/permission changes, trigger disabling, role elevation and DDL. Both roles had no superuser/create-database/create-role/replication/RLS-bypass flags |
| Capability-only startup | Every profile worked with only its own database password and Django secret; removing either required value failed without credential values in diagnostics. Migration/ingestion WSGI startup refused; runtime and normal-database migration profiles refused routine ingestion |
| Actual populated-schema HTTP | GET/HEAD readiness 200/non-cacheable, POST 405, unapproved Host 400; `/jobs/`, `/api/jobs/` and `/admin/` 404. Stopping only the smoke database returned private non-cacheable 503; restarting returned 200. Web inherited only the runtime database password |
| Documentation and hygiene | 21 Markdown documents rendered; 163 local links resolved; eight PowerShell blocks parsed. The documented launcher executed all three actual credential boundaries, protected bootstrap reuse and terminal fixture replay. No generated credential or private-workstation-path matches in 60 source/documentation/fixture/configuration files |

This evidence does not establish symlink creation/refusal on this Windows host, source-specific live-worker isolation, live permission/retention enforcement, external fetch/SSRF policy, a general technology/seniority classifier, public rendering/search, accounts, deployment/TLS, backup/restore, image/OS scanning or production performance. No live posting was requested or fetched. Test fixtures and process-failure injection were original/local; no fault flag or temporary smoke script was shipped.

The synthetic smoke HTTP process and its assistant-owned Compose container/network/volume were removed after verification. Default/user projects were not targeted; the virtual environment and global Docker Desktop remain available. No temporary repository smoke script or generated credential was retained.

### Classification and publication verification

Verified 2026-12-25 UTC on `feat/classification-policy`, based on merged `main` from [PR #1](https://github.com/AlmisAli/jobindex/pull/1). The owner selected technical plus adjacent roles at any employer. The coordinating assistant used a new uniquely named disposable Compose project, unused loopback port, in-memory secrets and capability-filtered child environments.

| Check | Actual result |
| --- | --- |
| Complete PostgreSQL suite | `manage.py test tests postings --keepdb --noinput --verbosity 1`: 58 discovered, 57 passed, one symlink-creation case skipped for missing Windows privilege |
| Actual fixture CLI and stored decisions | Ingestion identity accepted seven new original role/level cases plus the three original baseline records. Stored adjacent roles were included, Accountant excluded, Engineer unknown, and contradictory Senior/Junior unknown; Product/Technical Program Manager did not invent a managerial level. Baseline explicit intermediate annotation became mid. No source authorization rows were created |
| Exact terminal replay | Replaying the seven-record fixture returned the same run/counts and no duplicate rows |
| Retained-policy upgrade | Controlled disposable metadata represented the previous geography-only policy. Reusing its terminal run key was refused with `run_mismatch`; a new run accepted seven unchanged records with zero created/changed counts, restored labels, and retained identities/content revision 1 |
| Boundary correction | An actual probe exposed broad generic engineering/QA/security/graphic-title inclusions and incidental/negated seniority wording. After correction these examples remained unknown; explicit technical-domain and adjacent counterparts passed regressions |
| Actual eligibility assessment | Only in `jobindex_test`, a rolled-back original future-live fixture exercised complete fictional display/index/API approval, source-link obligation, freshness immediately before/at its deadline, scope pause, independent permission expiry while facts were fresh, and latest-revision withdrawal without fallback. Nothing was published; no real source permission was represented |
| Synthetic nonpublication | All ten actual development postings were denied by the evaluator as synthetic; development authorization count remained zero |
| Actual runtime boundary | Actual `jobindex_runtime` was denied private posting reads with SQLSTATE 42501, inherited no other capability passwords, served readiness 200/non-cacheable and returned 404 for `/jobs/`, `/api/jobs/` and `/admin/` |
| Schema | `makemigrations --check --dry-run --noinput` reported no changes; no migration, grant or live adapter was added |

The fictional assessment used controlled example deadlines solely to exercise boundaries, not to select a global TTL or approve any source's freshness/retention policy. Approval metadata is not legal truth; its scope and source evidence still need human review. Eligibility is a point-in-time assessment, not an authorization token, safe public serializer, concurrent withdrawal/removal implementation or delivery transaction.

The actual temporary HTTP process was stopped. Only the assistant-owned policy-smoke container/network/volume were removed; user/default projects were not targeted. Fictional future-live rows were rolled back before that cleanup. No throwaway script, generated credential file, source fetch or public route was shipped. The virtual environment/global Docker Desktop remain available.

Real-source classifier accuracy, source rights, live ingestion/egress and row isolation, retention/removal, public projection/rendering/index consistency, accounts, deployment and production performance remain unverified gates. See the [policy contract](data-model.md#eligibility-and-publication-boundary) and [ADR 0009](adr/0009-classification-publication-policy.md).

### Private run-status verification

Verified 2026-12-25 UTC on `feat/synthetic-ingestion-status`, based on the owner's merged [PR #2](https://github.com/AlmisAli/jobindex/pull/2). The coordinating assistant used another uniquely named fresh Compose project, unused loopback port, generated in-memory credentials and role-filtered child environments. No live posting or source was requested.

| Check | Actual result |
| --- | --- |
| Focused PostgreSQL regressions | Nine status tests passed: empty/missing scope, scoped ID pagination with intervening inserts and backdated observations, exact case-sensitive parameterized keys, paused/failed/running/partial state, nonmutation, private-data omission, selector/transaction limits, live-scope refusal and bounded connection failure |
| Complete PostgreSQL suite | `manage.py test tests postings --keepdb --noinput --verbosity 1`: 67 discovered, 66 passed, one symlink-creation case skipped for missing Windows privilege |
| Actual CLI and process death | Worker exited 23 during the second record's child write. Status reported running checkpoint 1 of 3, accepted/created 1 and null finish time. Separate matching fixture replay resumed the same run to succeeded checkpoint 3, retaining the first posting/job identities; status reflected completion |
| Actual partial result and paging | Invalid fixture rejected three with partial coverage/outcome. Exact-key status reported it without error maps; page size one and returned exclusive cursor selected the two distinct runs with no repeated boundary |
| Producer lock | A separate process holding the real scope advisory lock caused ingestion to refuse `scope_busy`; status for that scope still returned committed data |
| Concurrent snapshot and write guard | In disposable `jobindex_test`, a second database connection atomically paused the scope and cancelled a fixture run between the status scope/run reads. The first response retained both old states; the next saw both new states. An attempted write inside the command transaction was denied with SQLSTATE 25006 |
| Actual identity boundary | Runtime and normal-development migration profiles refused status with bounded `database_identity`; changing client-side user metadata on an already connected runtime session did not bypass the actual server-identity check |
| Outage/recovery | Stopping only the owned database produced bounded `database_unavailable`, no stdout or backend traceback. Restarting the same volume restored the committed two-run history |
| Schema | `makemigrations --check --dry-run --noinput` reported no changes; no migration, grant, live adapter or HTTP route was added |
| Documentation and hygiene | 22 Markdown documents rendered and 188 local links resolved; nine PowerShell fences and one inline command parsed. The documented capability launcher executed the new exact-key and cursor-page recipe against actual fixture runs. No generated credential or private-workstation-path matches in 68 repository files |

This is a local committed-state inspection proof, not a live-worker heartbeat, scheduler, production monitor, performance benchmark, new read-only credential or private remote-admin/authentication design. Worker failure injection and concurrency orchestration existed only in throwaway subprocess code, not a shipped fault flag. Live rights, retention/removal, worker/source-row isolation, public delivery and operated-environment gates remain unresolved.

Only the assistant-owned status-smoke container/network/volume were removed after verification. Default/user projects were not targeted; the virtual environment and global Docker Desktop remain available. No temporary repository script or generated credential file was retained.

### Permission-filtered projection verification

Verified 2026-12-25 UTC on `feat/posting-projection`, based on the owner's merged [PR #3](https://github.com/AlmisAli/jobindex/pull/3). The same locked runtime versions were exercised on another fresh uniquely named owned Compose project, unused loopback port and capability-filtered in-memory credentials. Positive future-live metadata was original and fictional, created only in disposable `jobindex_test`; nothing was fetched or published.

| Check | Actual result |
| --- | --- |
| Focused PostgreSQL regressions | Ten tests passed for exact requested-field projection, independent operation/field rights, source-link obligations, description labels, exact location-linked compensation/unknowns/plain text, strict freshness and permission deadlines, pause, nested privacy/type guards, child bounds, outer-transaction/database errors and concurrent withdrawal/content change |
| Complete PostgreSQL suite | Initial standalone smoke rows contaminated the existing test database: ingestion expected three jobs and found four. The assistant cleared only its owned disposable test state before rerunning; no product-code change was needed. Final `manage.py test tests postings --keepdb --noinput --verbosity 1`: 77 discovered, 76 passed, one Windows symlink-creation skip |
| Actual private API | All 18 requested/permitted fields materialized with Ottawa/Boston associations, exact `120000.10` salary, foreign country preserved, unknown bound null and original HTML-looking description retained as plain text. No private evidence/identity marker appeared in JSON |
| Actual concurrent commit | After eligibility read, a separate connection atomically changed title/location and appended a revoked authorization revision. First response contained old title and old location from the same snapshot; next call denied with authorization mismatch/withdrawal and no payload. This proves snapshot consistency, not immediate cancellation of an in-flight response |
| Actual transaction/capability boundary | A write attempted inside projection was denied with SQLSTATE 25006; read-only mode did not leak to later work. Runtime and normal-development migration identities were refused with bounded `database_identity` |
| Actual synthetic data | Original fixture ingestion created three private postings; all three projections denied `scope_not_live`; development authorization count remained zero |
| Actual outage and schema | Owned database stop returned bounded `database_unavailable`; same database restarted. `makemigrations --check --dry-run --noinput` reported no changes; no migration, grant, dependency or route was added |
| Documentation and hygiene | 22 Markdown documents rendered; 193 local links resolved; nine PowerShell fences and one inline command parsed. No generated credential or private-workstation-path matches in 70 repository files |

The [projection contract](data-model.md#internal-permission-filtered-projection) explicitly distinguishes private decision metadata from minimized JSON. No public renderer/browser/search/API, live authorization, source-row isolation, delivery-time revocation/removal, retained export/cache, operated authentication or performance benchmark was exercised. Runtime private-posting access remains absent. Throwaway API/concurrency orchestration is not a shipped script or fault flag.

Only the assistant-owned projection-smoke container/network/volume were removed after verification, and generated credential maps were cleared. Default/user projects were not targeted. The virtual environment/global Docker Desktop remain available; no temporary smoke script or credential file was committed.

### Private synthetic-search verification

Verified 2026-12-26 UTC on `feat/synthetic-search`, based on merged `main` after [PR #4](https://github.com/AlmisAli/jobindex/pull/4). A fresh uniquely named assistant-owned Compose project used an unused loopback port and independently generated in-memory credentials, with only the required Django/password capability inherited by each child. Observed Python 3.12.10, Django 5.2.20, Psycopg 3.3.11 and PostgreSQL 18.7.

| Check | Actual result |
| --- | --- |
| Complete real-PostgreSQL suite | `manage.py test tests postings --keepdb --noinput --verbosity 1`: 89 discovered, 88 passed, one Windows symlink-creation privilege skip. The 12 new search tests cover weighted/lexeme matching, ties/limits, eligibility/provenance/scope/singleton boundaries, content/closure transitions, minimized output, nonmutation and bounded errors. |
| Actual ingestion/search CLI | Original baseline created three private postings. `telemetry --limit 1` returned Aurora and `has_more: true`; `orchard` returned Cedar; `paper telescope` and punctuation-only `!!!` returned no matches. The draft recipe's mistaken baseline rank-tie explanation was corrected: Aurora also matches its description. Controlled equal-content tests separately prove the ID tie-break. |
| Actual concurrent ingestion | After search established its scope snapshot, a separate actual `ingest_synthetic original-replacement.json` process committed Aurora's updated description/title. In-flight `teapots` search retained the old matching facts; next call returned no old-term match, and `senior` returned the committed updated title/level without rebuilding an index. |
| Actual read-only/capability boundary | A write attempted inside the search snapshot failed with SQLSTATE 25006; read-only mode restored afterward. Actual runtime and development-migrator CLI processes refused `database_identity` with no JSON. |
| Actual explicit closure | Ingesting an original-fixture-derived closed observation removed Aurora from the next `telemetry` search, leaving Cedar. No absence/age-based expiry was inferred. |
| Synthetic nonpublication | Actual projection of an ingested synthetic posting returned no payload and `scope_not_live`; development authorization count remained zero. No fake live approvals, grants, routes or outbound source requests. |
| Actual outage/recovery | Stopping only the owned database made the CLI return bounded `database_unavailable` with no partial output; restarting the same database restored the expected Cedar result. |
| Django/schema checks | `check` reported no issues; `makemigrations --check --dry-run --noinput` reported no changes. No dependency, migration, database role/grant or HTTP route changed. |

This proves a private original-data diagnostic, not an operated search service, representative live relevance/latency, a persisted index, public schema/filter semantics or delivery-time permission/withdrawal enforcement. Result bounds do not establish bounded scan cost. Throwaway concurrent-writer/write-probe orchestration was not added to the repository; no fault flag or placeholder source integration ships.

Documentation verification rendered all 22 Markdown files and resolved all 200 local links/fragments. All 10 PowerShell fences parsed without syntax errors; the actual documented capability launcher and new four-command search recipe executed successfully against the owned database. The bounded 72-file scan found no private workstation paths, high-confidence credential/transient-URL patterns or generated credential values; it is not a full security audit. Only the assistant-owned search-smoke container/network/volume were then removed, and generated credential maps cleared. No temporary repository script, downloaded source data or credentials were retained.

### Local synthetic-browser verification

Verified 2026-12-26 UTC on `feat/synthetic-browser`, based on the private-search branch in [PR #7](https://github.com/AlmisAli/jobindex/pull/7). The owner explicitly selected a separate read-only demo role/view rather than a database-free viewer. Another uniquely named assistant-owned PostgreSQL 18.7 Compose project used unused loopback ports, in-memory independent credentials and capability-filtered children; no live posting was fetched.

| Check | Actual result |
| --- | --- |
| Complete PostgreSQL suite and schema | 96 discovered, 95 passed, one Windows symlink-privilege skip. Seven new database regressions cover fixed original-scope/eligibility/provenance/singleton predicates, lifecycle changes, minimized nested fields/decimal precision/foreign locations, child bounds and concurrent read-only snapshot/restoration. `makemigrations --check --dry-run --noinput`: no changes; demo `check`: no issues. |
| Actual browser | Chromium rendered and exercised browse, keyboard-submitted search, result/detail and query-preserving back navigation. Desktop 1280px and mobile 390px surfaces were inspected with screenshots; no horizontal overflow. Full description/snippet, unknowns, disabled applications, exact CAD/USD amounts, predicted basis and Boston location remained honest. |
| Bounds and safe text | Actual ingestion accepted 21 additional original probe records. Browser showed 20 matching cards plus refinement indication. HTML/script/image-looking body and query text remained literal: no active script/image/frame elements or execution. The inspected browser request log contained only this loopback origin. |
| Actual database grants/denials | Demo's only public-schema application grant was SELECT on the synthetic view; read-only default on. With that default turned off, seven raw-table reads, migration history, raw writes, sequence use, DDL, role assumption/elevation remained denied. View update was non-updatable and had no UPDATE privilege. Normal runtime and ingestion could not select the view; demo could not connect to maintenance/test databases. |
| Separate serving and credentials | Actual listener was `127.0.0.1`; non-demo command profiles, normal WSGI with demo profile, missing demo/application secrets and inherited ingestion password were refused. A direct nonloopback WSGI peer with forged forwarded loopback was refused; HTTP unapproved Host was 403 and forwarded Host/peer headers were ignored. |
| Actual HTTP/lifecycle | GET/HEAD search/detail/CSS were 200/non-cacheable with CSP/nosniff; POST/PUT/DELETE/OPTIONS were 405. Overlong/NUL/invalid-UTF-8 query returned 400, missing/out-of-range/hidden IDs 404. Actual replacement, invalidation/recovery, closure/reopen and registry pause/re-enable changed later browser/detail availability. |
| View/role lifecycle | View migration reversed and reapplied on populated data. Demo was unavailable until the explicit view grant was reapplied, then recovered. Reapplying with a different candidate secret preserved the original working role password. |
| Outage and normal-runtime compatibility | Stopping only the owned database produced a generic non-cacheable browser 503 in about 2.1 seconds; restarting the same volume restored browser results without app restart. A separate actual normal-runtime WSGI server kept readiness 200, root/detail 404 and no private-view grant. |
| Existing contracts | Actual private CLI retained its minimized ranked output/limit sentinel. Valid-field synthetic projection still denied `scope_not_live` with no payload; development authorization count remained zero. |

This is not live-source permission/row isolation, a public search/detail API, a general source-HTML sanitizer, remote authentication, immediate cancellation of in-flight snapshots, representative relevance/latency, production serving/TLS or deployment acceptance. No source URL/application was requested. Browser/role/failure orchestration is throwaway, not a shipped fault flag or script.


Documentation verification rendered all 22 Markdown files and resolved 206 local links/fragments; all 11 PowerShell fences parsed. The actual documented launcher checked all four capabilities and restored the control shell's credentials, then the browser recipe migrated, applied the opt-in grant, replayed the fixture and served HTTP 200 on an unused loopback port. The bounded 88-file path/credential/transient-URL scan and generated-secret-value scan found no matches; neither is a full security audit. The owned browser, HTTP/process trees and Compose container/network/volume were removed, and generated credential maps cleared. User/default projects were not targeted; no temporary repository script, downloaded source data or secret file was retained.

### Synthetic browser filter verification

Verified 2026-12-26 UTC on `feat/synthetic-search-filters`, based on owner-merged `main` at `3311412`. The owner selected location, work-model and seniority filters, not pagination. A uniquely named assistant-owned PostgreSQL 18.7 project and loopback-only demo server used disposable credentials and original fictional data; no live posting was fetched.

| Check | Actual result |
| --- | --- |
| PostgreSQL regressions and schema | Nine new filter regressions passed. Complete suite: 105 discovered, 104 passed, one Windows symlink-privilege skip. Same-office matching, literal fields/Unicode/metacharacters, unknown/missing facts, distinct seniority tracks, combined FTS/pre-limit ranking, validation and lifecycle changes are covered. `makemigrations --check --dry-run --noinput`: no changes; demo `check`: no issues. No migration, grant, role or application-dependency change. |
| Actual combined browser flow | `telemetry` + Ottawa + hybrid + mid returned Aurora; changing only to onsite returned no match. Canada + remote + unknown returned Cedar. Native keyboard submission, all four result/detail/back parameters and clear-filters-with-search-retained worked. Entry-level, junior and staff selections stayed distinct. |
| Literal/safe inputs and layout | Accented location text containing percent/underscore, brackets, regex-looking punctuation, quotes and a backslash matched literally and survived detail/back navigation. HTML/image/event-looking filter text stayed escaped, with no active script/image/frame or execution. Desktop 1280px and mobile 390px screenshots were inspected; no horizontal overflow, native selects stacked on mobile and keyboard focus reached each field then submit. Inspected browser requests used only the loopback origin. |
| Unknowns and bound | Explicit unknown and empty-location read-model facts remained selectable; nonblank location required a matching supplied office. Forty-four accepted original bound probes included 22 wrong-office title matches and 22 matching description matches. The browser returned 20 matching cards plus refinement, with no excluded-office cards; filtering occurs before ranking/bounding, not after the top 20. |
| Current-data transitions | Actual complete replacement changed location, work model and seniority together: old filters stopped matching and new filters matched. Explicit closure, identifiable invalidation and scope pause hid rows/details on later requests; reopen, valid recovery and re-enable restored them. Eligible detail with mismatching navigation filters remained 200; hidden detail remained 404. |
| Existing privileges and contracts | Demo's sole public-schema application grant remained SELECT on `postings_synthetic_demo`, with read-only default on. Actual demo base-table/history reads and runtime/ingestion view reads were denied. Actual private CLI retained its minimized ranked result and truthful limit sentinel. A separate normal-runtime WSGI server returned readiness 200, but root/detail/filtered root 404. Development authorization count remained zero. |
| Filtered HTTP and outage | GET/HEAD returned 200; filtered GET retained `no-store`, restrictive CSP and nosniff. Mutation methods returned 405, unapproved Host 403, overlong/NUL/malformed-UTF-8 location and invalid enum values 400. Stopping only the owned database returned a generic non-cacheable 503 in 2.08 seconds; the same server recovered filtered results after that volume restarted, without an app restart. |
| Documentation and hygiene | All 22 Markdown documents rendered and 217 local links/fragments resolved. All 12 PowerShell fences parsed; the actual new two-request filter recipe returned 200/200 on the owned loopback server. The bounded 90-file workstation-path/credential/transient-URL and retained-generated-secret scans found no matches; this is not a full security audit. |

The empty-location edge deliberately removed children from an already eligible owned probe; normal ingestion's geographic policy was not weakened and a newly ingested record without Canadian eligibility remained hidden from the demo. This evidence does not establish public/salary/pagination semantics, live-source permission, representative relevance/performance or deployment acceptance. The owned browser, demo/normal-runtime processes and Compose container/network/volume were removed; user/default projects were not targeted. No temporary repository script, secret file or downloaded source data was retained.

## Feature issue brief — not created on GitHub

- **Title:** Run host Django against loopback-only containerized PostgreSQL.
- **Approved scope:** The owner selected host virtualenv plus Docker PostgreSQL. Implement the corresponding local runtime, readiness response, explicit credentials, separated database roles, dependency locks, local instructions and a real smoke run. Do not infer full schema, source, public deployment, CI or account-feature approval.
- **Acceptance:** Locked dependencies install in the virtualenv; fresh PostgreSQL initialization creates separate roles; Django connects using the non-owner runtime identity; GET/HEAD readiness works and database failure is private/non-cacheable 503; runtime cannot perform DDL/read private migration-owned tables; missing secrets fail startup; both server and database bind locally; actual commands/results and limitations are reported.
- **Security mapping:** SEC-001/002/003 for local boundaries, SEC-022 for secret handling, SEC-025 for dependency provenance and auditing; broader I/P/A/O gates remain unsatisfied and are not waived by local smoke evidence.
- **Verification plan:** Real isolated Compose project plus HTTP requests and PostgreSQL role/denial checks; a focused database-failure regression test; dependency integrity/advisory checks; Markdown/link validation. No source requests, production data, global package installation, push, merge or deployment.
- **AI disclosure:** Implemented and checked by the coordinating AI assistant; owner-approved layout is distinct from human acceptance of the finished feature. No independent review, issue number or remote issue publication is claimed.

## Synthetic-ingestion feature issue brief — not created on GitHub

- **Title:** Persist source-neutral postings through a protected, resumable original-fixture CLI.
- **Approved scope:** Seven relational models and migrations; bounded network-free fixtures; separate capability credentials; stable singleton identity, replace/update/invalid-state semantics, structured Canadian geography and checkpoint recovery. No live adapter, public posting route, classifier taxonomy, scheduler, duplicate matching or deployment.
- **Acceptance and security:** Real PostgreSQL proves replay/update/ordering/atomicity and interrupted resume; salary locations cannot cross postings; scope/permission metadata cannot be rewritten by ingestion; web cannot read private data; actual processes receive only their own database credentials. FR-02–FR-05 and relevant SEC-002/003/011–016/022 controls are exercised locally, without waiving I/P/A/O gates.
- **Verification:** Actual migrations/CLI, process death, PostgreSQL regressions and role denials, populated-schema HTTP/outage/restart, additive retained-volume SQL and schema reverse/reapply; documented skip/limits above. No benchmark or live-source test.
- **AI disclosure:** Schema and pipeline/test slices were authored by delegated AI coding agents; the coordinating AI integrated, reviewed and exercised them, added integrity/geographic/policy regressions and corrected the observed policy-refresh defect. The branch was subsequently pushed under owner authorization and merged in [PR #1](https://github.com/AlmisAli/jobindex/pull/1). No independent human review or assistant merge is claimed.

## Classification/publication feature brief — no GitHub issue created

- **Title:** Classify selected Canadian technical/adjacent roles and assess current publication eligibility.
- **Owner decision:** Technical plus adjacent roles at any employer, including product, UX/UI/product design/research, technical program management and technical writing; not every role at a tech company. Deliver through a feature-branch PR, with the owner merging.
- **Scope:** Explicit title/source-level classification and evidence persisted through the existing transactional importer; a strict current-metadata evaluator for explicit display/index/API operations and fields; original fixtures and meaningful PostgreSQL/boundary coverage. No external retrieval, real approval, public projection/route, representative selection, scheduler, account feature or deployment.
- **Acceptance:** Selected adjacent roles work independently of employer industry; generic corporate/ambiguous roles do not leak into inclusion; missing/conflicting levels stay unknown; updates clear old labels and policy-only refresh preserves source revision. Current approval/run/field/action/freshness/link/attribution requirements apply without fallback or synthetic publication. Actual CLI, evaluator and runtime boundaries are exercised.
- **Traceability:** FR-03/04/05/17 and SEC-006/012/013/015/016 inform this local feature; it does not complete their live/public gates. Public projection, transaction consistency and real-source evaluation remain mandatory before exposure.
- **Evidence and AI disclosure:** Executed evidence and limits are above. Independent modules/tests were authored by delegated AI coding agents; the coordinating AI integrated/reviewed them, corrected observed classification boundaries and ran the real suite/CLI/policy/HTTP scenarios. The owner merged [PR #2](https://github.com/AlmisAli/jobindex/pull/2); no independent human review, GitHub issue number or assistant merge is claimed.

## Private run-status feature brief — no GitHub issue created

- **Title:** Inspect committed original-fixture ingestion progress without mutating it.
- **Direction and dependency:** The owner requested moving to the next work. This completes the source-independent private-status portion of M1/FR-16 using the existing synthetic schema/capability; the absent live-source permission evidence still blocks a real adapter.
- **Scope:** Bounded JSON CLI, fixed synthetic scope, exact run lookup or descending-ID keyset pages, coherent PostgreSQL read-only snapshot, stored outcomes/checkpoints/timestamps/counters and minimized diagnostics. No source fetch, public endpoint, new grant, scheduler, health/ETA inference, resume action or deployment.
- **Acceptance and security:** Empty, failed/partial/running and paused states remain honest; no repair/freshness refresh or private payload/permission disclosure; validate selector bounds and actual server identity; observe concurrent state consistently without blocking on the producer lock. FR-16 and SEC-002/003/018/024 inform this local subset, not completion of broader live/operated controls.
- **Evidence and AI disclosure:** The coordinating AI assistant authored the command/regressions and exercised the real PostgreSQL suite, actual CLI/process death, lock/concurrent-commit, role and outage scenarios recorded above. The owner merged [PR #3](https://github.com/AlmisAli/jobindex/pull/3); no independent reviewer, issue number, live approval or assistant merge is claimed.

## Permission-filtered projection feature brief — no GitHub issue created

- **Title:** Materialize only currently permitted posting fields from a consistent private snapshot.
- **Direction:** The owner requested continued work and PR notifications without waiting for each merge. This source-independent prerequisite implements the explicit-field projection already required by the publication/data contract; it does not authorize a live source or a public data contract.
- **Scope and acceptance:** Reuse the existing evaluator inside one read-only snapshot, preserve facts/unknowns/precise salary-location association and supported attribution, omit private metadata and unrequested fields, reject malformed nested/overflowing child shapes, return no payload on denial, and exercise concurrent permission/content changes. No grants, routes, retrieval, scheduler, representative policy or deployment.
- **Traceability and limits:** FR-04/17 and SEC-002/003/012/013/018 inform this private subset. Public rendering, reviewed public API, delivery-time authorization/withdrawal/removal and source-specific rights remain gates; snapshot consistency alone does not close them.
- **AI disclosure:** The coordinating AI authored the implementation/tests/docs and ran the listed actual PostgreSQL/API/capability/outage scenarios. No independent reviewer, GitHub issue or assistant merge is claimed.

## Private synthetic-search feature brief — no GitHub issue created

- **Owner decision:** Selected synthetic-only PostgreSQL search: a bounded private CLI over existing original fixtures, behavioral checks, documentation and a feature PR. No live data, public routes, deployment or production-search claim.
- **Contract:** `synthetic_search QUERY [--limit N]`; nonblank UTF-8 query up to 256 characters and integer limit 1–100 (default 20). Plain `simple` PostgreSQL full-text terms are ANDed, with title/employer/description weights A/B/C and posting-ID ascending tie-break. Return top N minimized synthetic summaries plus `has_more`, not a public pagination/filter API.
- **Eligibility and access:** Only the fixed original synthetic scope; require enabled original identity and current valid/open, Canadian-eligible, included-role, singleton postings with consistent successful/partial observation provenance. PostgreSQL repeatable-read/read-only transaction and the existing private ingest/test-only migration identity boundary; no grants or synthetic publication approvals.
- **Acceptance/security:** Prove title/employer/description matching and ranking, term/punctuation boundaries, ties/limits, eligibility/state transitions, scope/capability isolation, nonmutation and bounded errors with real PostgreSQL and the actual CLI. Existing publication/projection must continue to deny synthetic rows. Query text and private run/permission/body fields are not returned.
- **Non-goals:** Live-source indexing, a persisted search vector/GIN index, relevance/performance targets, scheduling, structured filters, public web/API/links/rendering or deployment. Those retain their existing approval gates.
- **Verification plan and AI disclosure:** A delegated AI writes isolated behavioral tests; the coordinating AI owns the command, integration, real disposable PostgreSQL CLI/capability/outage smoke, full suite and documentation checks. Report actual outcomes after execution; no independent human acceptance or issue number is implied.

## Local synthetic browser feature brief — no GitHub issue created

- **Owner decision:** Continue with a local browser search/results/detail experience; use a separately approved read-only PostgreSQL demo role and synthetic-only view, not a database-free viewer or ingestion credentials in WSGI.
- **Scope:** Separate loopback-only server/profile/routes, opt-in view-only grant, current original-fixture browse/search/detail, shared PostgreSQL full-text ranking, escaped Django templates and local responsive CSS. Explicit fictional notices, honest snippet/unknown/salary/location/observation facts and no actionable applications. Normal runtime and live-only publication checks remain unchanged.
- **Acceptance and security:** Exercise the actual browser, real demo-role grants/denials, search/detail state changes, no-source/no-outbound behavior, safe rendering, input/method/Host/peer boundaries, startup-secret isolation and bounded database failure/recovery. Preserve private CLI semantics and all existing behavioral regressions. No live source, public API, accounts, scheduler, relevance/performance target or deployment.
- **Traceability and AI disclosure:** FR-04/05/08/17 and SEC-002/003/012/013/018/022 inform this original-data demonstration, not completion of public/live gates. Delegated AI authors the presentation/shared-search slice and database-boundary regressions; the coordinating AI owns access/schema/runtime integration, actual browser/capability verification and documentation. The owner retains review and merging.

## Synthetic browser filters feature brief — no GitHub issue created

- **Owner decision:** After merging the prior PRs, selected location, work-model and seniority filters for the local synthetic browser, rather than pagination.
- **Contract:** Optional stripped location text, at most 128 characters, is a case-insensitive literal fragment of supplied location text/city/region/country code; no geocoding, abbreviation expansion, wildcard/regex operators or remote-country inference. Work model must match the same supplied location. Unknown work model also includes absent locations only when no location text is required. Seniority selects exact current policy labels, including unknown, without collapsing career tracks.
- **Scope and acceptance:** Combine all active filters with existing full-text search in PostgreSQL before ranking/result bounds, using only the already granted synthetic view. Preserve selected state through form/result/detail/back links; clear filters retains text search. Detail parameters are navigation context, not an additional authorization predicate. Prove same-office correlation, unknowns, literal input, combinations, eligibility/state changes, bounded output and actual desktop/mobile/keyboard flows.
- **Non-goals and security:** No salary filter, pagination, public API, source fetch, inferred eligibility, new database role/grant/migration, account or deployment. FR-10/11 and SEC-002/003/012/013 inform a fictional-data demonstration, not public/live acceptance.
- **AI disclosure:** Delegated AI implements the database-filter/regression and presentation slices; coordinating AI owns HTTP/state integration, real browser/PostgreSQL verification, documentation and the feature PR. Owner retains review/merging; no issue number or independent human acceptance is implied.
