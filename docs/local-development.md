# Local Django, mail and deployment operations

## Scope and safety

The product is implemented for local development and isolated deployment verification. **No real source is approved, no production host is configured and no real email has been sent.** Use original fictional data and disposable accounts. Provider names, candidate URLs and fictional test approvals are not real permission evidence. An empty public catalog is correct until an exact source passes review.

Host development uses Python 3.12 and loopback PostgreSQL/Mailpit in Docker. `compose.production.yaml` supplies the separately operated container/TLS design; it is not permission to launch publicly. The protected operations tool runs on Linux/WSL and requires Docker Compose and `age` on PATH. Docker/host administrators are trusted and can inspect container credentials/volumes.

## Create the host environment

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip --isolated install --require-hashes --only-binary=:all: --index-url https://pypi.org/simple -r requirements-dev.txt
```

Use the explicit executable; activation is optional. Requirements are hash-locked; the image also installs those runtime hashes on Linux. Python/Docker/OS/image updates need their own ongoing security review. `.venv`, bytecode and filled `.env` files are ignored. The application does not automatically load `.env` files. Never print a resolved Compose configuration, filled environment or token-bearing account URL as public evidence.

## Supply local secrets

For a **new disposable volume**, generate independent session-local credentials without printing them:

```powershell
function New-LocalSecret {
    $bytes = New-Object byte[] 48
    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    try { $rng.GetBytes($bytes); [Convert]::ToBase64String($bytes) }
    finally { $rng.Dispose() }
}
$names = @(
    "DJANGO_SECRET_KEY", "JOBINDEX_POSTGRES_PASSWORD", "JOBINDEX_MIGRATION_PASSWORD",
    "JOBINDEX_DB_PASSWORD", "JOBINDEX_INGEST_PASSWORD", "JOBINDEX_DEMO_PASSWORD",
    "JOBINDEX_WEB_PASSWORD", "JOBINDEX_NOTIFY_PASSWORD", "JOBINDEX_OPS_PASSWORD",
    "JOBINDEX_BACKUP_PASSWORD", "JOBINDEX_NOTIFY_SECRET_KEY", "JOBINDEX_WORKER_SECRET_KEY",
    "JOBINDEX_OPS_SECRET_KEY", "JOBINDEX_MIGRATION_SECRET_KEY", "JOBINDEX_UNSUBSCRIBE_SIGNING_KEY"
)
foreach ($name in $names) {
    [Environment]::SetEnvironmentVariable($name, (New-LocalSecret), "Process")
}
$env:JOBINDEX_ENV = "local"
$env:JOBINDEX_SITE_URL = "http://localhost:8000"
$env:JOBINDEX_ALLOWED_HOSTS = "localhost,127.0.0.1"
$env:JOBINDEX_DB_HOST = "127.0.0.1"
$env:JOBINDEX_DB_PORT = "55432"
$env:JOBINDEX_DB_NAME = "jobindex_dev"
$env:JOBINDEX_EMAIL_PROVIDER = "smtp"
$env:JOBINDEX_FROM_EMAIL = "jobindex@localhost"
$env:JOBINDEX_SMTP_HOST = "127.0.0.1"
$env:JOBINDEX_SMTP_PORT = "1025"
$env:JOBINDEX_SMTP_USE_TLS = "false"
```

Do not regenerate passwords against a retained volume and expect rotation: PostgreSQL initialization runs only on an empty data directory. Keep original values in private storage; SQL grant scripts create missing roles but do not rotate existing passwords. Do not delete a user's retained volume as a repair. `.env.example` is a blank template for protected external configuration, not a credential source to fill and commit.

### Isolated host capability launcher

The control shell may hold several credentials; each application child must receive only its own. Define this launcher in that shell:

```powershell
$script:JobindexKeys = @{
    web = $env:DJANGO_SECRET_KEY
    notify = $env:JOBINDEX_NOTIFY_SECRET_KEY
    worker = $env:JOBINDEX_WORKER_SECRET_KEY
    ops = $env:JOBINDEX_OPS_SECRET_KEY
    migrate = $env:JOBINDEX_MIGRATION_SECRET_KEY
    runtime = New-LocalSecret
    ingest = New-LocalSecret
    demo = New-LocalSecret
}
function Invoke-Jobindex {
    param(
        [ValidateSet("runtime","migrate","ingest","demo","web","notify","ops","worker")][string]$Capability,
        [string[]]$DjangoArguments
    )
    $profiles = @{
        runtime="jobindex.settings"; migrate="jobindex.settings_migrate"
        ingest="jobindex.settings_ingest"; demo="jobindex.settings_demo"
        web="jobindex.settings_web"; notify="jobindex.settings_notify"
        ops="jobindex.settings_ops"; worker="jobindex.settings_worker"
    }
    $passwords = @{
        runtime="JOBINDEX_DB_PASSWORD"; migrate="JOBINDEX_MIGRATION_PASSWORD"
        ingest="JOBINDEX_INGEST_PASSWORD"; demo="JOBINDEX_DEMO_PASSWORD"
        web="JOBINDEX_WEB_PASSWORD"; notify="JOBINDEX_NOTIFY_PASSWORD"
        ops="JOBINDEX_OPS_PASSWORD"; worker="JOBINDEX_WORKER_PASSWORD"
    }
    $hidden = @{}
    foreach ($entry in Get-ChildItem Env:) {
        if ($entry.Name -eq "DJANGO_SECRET_KEY" -or $entry.Name -eq "RESEND_API_KEY" -or
            ($entry.Name -like "JOBINDEX_*" -and $entry.Name -match "PASSWORD|SECRET_KEY|SIGNING_KEY|SOURCE_|WORKER_USER|SMTP_USERNAME")) {
            $hidden[$entry.Name] = $entry.Value
        }
    }
    foreach ($name in $hidden.Keys) { [Environment]::SetEnvironmentVariable($name, $null, "Process") }
    try {
        [Environment]::SetEnvironmentVariable("DJANGO_SECRET_KEY", $script:JobindexKeys[$Capability], "Process")
        $allowed = @($passwords[$Capability])
        if ($Capability -in @("web","notify")) { $allowed += "JOBINDEX_UNSUBSCRIBE_SIGNING_KEY" }
        if ($Capability -eq "notify") { $allowed += @("RESEND_API_KEY","JOBINDEX_SMTP_USERNAME","JOBINDEX_SMTP_PASSWORD") }
        if ($Capability -eq "worker") { $allowed += @("JOBINDEX_WORKER_USER") + @($hidden.Keys | Where-Object { $_ -like "JOBINDEX_SOURCE_*" }) }
        foreach ($name in $allowed) { [Environment]::SetEnvironmentVariable($name, $hidden[$name], "Process") }
        & .\.venv\Scripts\python.exe manage.py @DjangoArguments "--settings=$($profiles[$Capability])"
        if ($LASTEXITCODE -ne 0) { throw "Django command failed for $Capability." }
    } finally {
        foreach ($name in @($allowed) + @("DJANGO_SECRET_KEY")) { [Environment]::SetEnvironmentVariable($name, $null, "Process") }
        foreach ($name in $hidden.Keys) { [Environment]::SetEnvironmentVariable($name, $hidden[$name], "Process") }
    }
}
```

Keep web and notifier keys stable across the account lifecycle. Never give the web session/verification/reset key to notifier, source, ops or migrations. Only web/notifier share the separate unsubscribe key. Workers receive only their exact provisioned login/password and approved source credential. The explicit guards reject unrelated nonempty secrets, including unknown `JOBINDEX_SOURCE_*` names outside workers.

## Initialize schema and synthetic scope

```powershell
docker compose config --quiet
docker compose --profile local-mail up -d --wait --wait-timeout 120 db mailpit
Invoke-Jobindex migrate @("migrate", "--noinput")
docker compose exec -T db psql -U postgres -d jobindex_dev -v ON_ERROR_STOP=1 -f /opt/jobindex/004-product-roles.sql
if ($LASTEXITCODE -ne 0) { throw "Product role setup failed" }
Invoke-Jobindex migrate @("bootstrap_synthetic")
```

A retained pre-product database may need the existing additive `002-ingestion-role.sql` applied explicitly with its original ingestion password before migrations. New migrations do not automatically apply privileged role SQL. All product roles require migrations through `postings.0005_public_boundaries`; `004` fails closed if that ABI is absent. Supply bootstrap passwords to `docker compose exec -e NAME` only when they were not already present when the container was created.

Bootstrap creates the fixed original synthetic scope, not source approval. A paused/mismatched scope is not silently repaired. Never change it into a live scope.

## Start and exercise the runtime

```powershell
Invoke-Jobindex web @("check")
Invoke-Jobindex web @("run_local_web")
```

Open <http://localhost:8000/>. `run_local_web` binds `127.0.0.1` only and checks the public read boundary without migration-history access. Do **not** use Django `runserver` with the restricted web role: its automatic migration check requires privileges deliberately absent from web. Use Caddy/Gunicorn for operated serving, not the loopback launcher.

`GET /health/ready/` runs a database query and returns non-cacheable `200 {"status":"ready"}` or generic `503`. The separate readiness-only `jobindex.settings` profile is not the product web profile and still grants no job/private access. Public jobs/API never run source ingestion inline. Source content is escaped plain text; links are safe supplied navigation destinations, not a fetch/redirect proxy.

The consumer frontend uses locally served CSS, JavaScript and icons with system fonts; no external font or UI dependency is required. The product CSP keeps `script-src` and `connect-src` at `'self'` (as well as local styles/fonts/images and same-origin form actions). Search and details progressively load same-origin HTML fragments using `X-Jobindex-Fragment: search` / `detail`; enhanced save actions POST form data including the CSRF token with `X-Jobindex-Action: 1` for JSON responses. Those headers do not bypass authentication, ownership, publication checks or CSRF protection. Without JavaScript, ordinary GET search/filter/sort forms, result/detail/pagination links and account POST forms still work; authenticated search saving has a native fallback.

Desktop search pairs results with a detail panel. On narrow screens, enhanced filters open in a dialog and selected details have a back-to-results control. URLs and browser history retain search state. Appearance offers light, dark and system; `jobindex.appearance` in local storage persists the preference across pages and synchronizes tabs. System mode follows OS changes. If storage is unavailable the choice lasts only in the current page; without JavaScript CSS follows the system preference.

Sorting is canonical on the server: `recommended` ranks keyword matches (title order without keywords), `newest` orders by first observation, and `title` orders by title, with deterministic row-identity ties. Signed 20-row forward/backward cursors bind the filters, sort and display/API context; changing sort or filters requires a fresh page, not a reused cursor. Saved searches preserve sort. Browser totals count distinct matching job identities in the display/index-permitted view; the bounded count query may be unavailable, in which case the UI shows “Your results” rather than guessing a total. This is not a market-wide job count.

`GET /locations/?q=…` supplies at most eight literal case-insensitive location suggestions after two characters, from the current display/index-permitted, field-redacted catalog with a fresh visibility recheck. This is a browser helper, not the API-permission view or an external geocoder; no API permission is implied. Free-text location search remains available if suggestions fail. The expected empty catalog can yield zero jobs and no suggestions; do not approve a source or insert fictional public listings just to fill the design. Functional smoke steps are in the [testing strategy](testing-strategy.md#evidence-required-per-feature); record new outcomes separately from the historical evidence below.

## Mailpit and account flows

Mailpit SMTP binds `127.0.0.1:1025`; its UI binds <http://localhost:8025/>. It captures mail locally and has no configured relay. Use fictional `.invalid` addresses.

1. Create an account at `/accounts/signup/`.
2. In another capability-isolated process run `Invoke-Jobindex notify @("run_notifications", "--once")`; omitting `--once` runs the polling loop.
3. Open the verification message in Mailpit and confirm verification with POST. GET does not consume the capability.
4. Sign in, opt in under `/accounts/preferences/`, then save a search from the results form with its own alerts box checked.
5. Password reset/change, own saved jobs/searches and account deletion are under `/accounts/`. Reset invalidates existing sessions.
6. Newly observed matching jobs need an explicit source publication timestamp after subscription creation. Existing jobs/unknown source dates do not cause a historical email flood.
7. Alert mail has confirmation unsubscribe plus one-click headers. Unsubscribe disables future email and cancels pending work; mail already accepted by a provider cannot be recalled.

Production notifier selects `JOBINDEX_EMAIL_PROVIDER=resend`, `JOBINDEX_FROM_EMAIL` and `RESEND_API_KEY` in its **own** environment, never in web/source processes. It uses Resend HTTPS with provider-independent queue/content logic and stable idempotency keys. Domain/sender verification and authorized real delivery/bounce tests remain pre-launch work. SMTP retries cannot promise exactly-once acceptance after a crash; provider acceptance is not inbox delivery. Transport stages have timeouts, but not a single total wall-clock deadline. The notifier's idle-in-transaction timeout is disabled so an accepted provider call is not invalidated by a shorter database idle timeout; lock acquisition remains bounded.

## Inspect committed synthetic run status

```powershell
Invoke-Jobindex ingest @("ingest_synthetic", "original-baseline.json", "--run-key", "local-baseline")
Invoke-Jobindex ingest @("synthetic_status", "--limit", "20")
```

Status is a bounded, read-only snapshot of committed checkpoints, not proof a running worker is alive. It does not resume ingestion or disclose bodies/evidence.

## Search original synthetic postings privately

```powershell
Invoke-Jobindex ingest @("synthetic_search", "telemetry", "--limit", "20")
```

This private CLI remains limited to the original synthetic scope. Its limit is not public pagination; the browser/API use the shared public-view query/pagination contract.

## Browse the original synthetic postings locally

```powershell
docker compose exec -T -e JOBINDEX_DEMO_PASSWORD db psql -U postgres -d jobindex_dev -v ON_ERROR_STOP=1 -f /opt/jobindex/003-synthetic-demo-role.sql
Invoke-Jobindex demo @("run_synthetic_demo")
```

Open <http://localhost:8001/>. The separate view-only demo shows fictional notices and no active application links. It shares location/work-model/seniority/salary filtering and signed 20-row forward/backward pagination; details/back links retain search state. Synthetic facts never enter the ordinary public display/API/notify views, regardless of invented permission metadata.

## Database privilege boundary

| Login | Capability |
| --- | --- |
| `postgres` | Protected bootstrap/provisioning only; never an app identity |
| `jobindex_migrator` | Schema owner/approved migrations; test-only application exceptions restricted to `jobindex_test` |
| `jobindex_runtime` | Readiness only |
| `jobindex_ingest` | Original synthetic workflow; RLS excludes live source rows |
| `jobindex_demo` | SELECT only on fixed synthetic view |
| `jobindex_web` | Display/API views, accounts/sessions/saved state, enqueue and bounded request counters; no raw source facts or delivery secrets |
| `jobindex_notify` | Notify/recipient/subscription views, outbox/delivery ledger; no password hashes/sessions/source writes |
| `jobindex_source_<scope_id>` | One bound source's RLS rows; no accounts, other sources, registry mutation or grouping mutation |
| `jobindex_ops` | Source metadata, reviewed operations, permitted grouping columns and guarded erasure function; no personal data or descriptions |
| `jobindex_backup` | Explicit persisted tables/sequences, SELECT only, no BYPASSRLS |

Run `005-source-worker-role.sql` only after disabled source configuration yields its numeric scope ID; pass `--set=scope_id=ID` and the new `JOBINDEX_WORKER_PASSWORD` to that privileged psql process. It binds an exact login and does not approve/enable the source. Configuration may omit `worker_role` initially; if supplied later it must match the already provisioned binding. Never use a shared worker login for several sources.

## Source operation contracts

Private CLI commands use `jobindex.settings_ops`: `source_configure --manifest`, `source_approve --manifest`, `source_status`, `source_discover --scope-key ... --manifest`, `deduplicate_jobs --help` and `purge_source --manifest`. These are not public management endpoints. Exact manifest fields/policy rules are in [the data contract](data-model.md#integrated-source-lifecycle-and-discovery).

The scoped worker uses `run_source_worker --scope-key ...` (optional `--once`), `expire_source --scope-key ... --limit ...`, and `discover_source_worker --scope-key ... --manifest ...`. Configuration supplies every request/record/time/quota/lease budget. A licensed local file needs its exact approved absolute path and matching `--local-file`; it never falls back to a network request. Automated HTML discovery fetches exactly one approved endpoint and stores allowed candidates only; the older `source_discover` imports reviewed candidate manifests without fetching. Neither approves or follows candidates.

Do not run any of these against a real employer/feed until permission, access, method, content/field rights, attribution, retention/removal and actual source-specific semantics are reviewed. Greenhouse/Lever/JSON-LD support is bounded and does not imply pagination/detail fetching, guessed geography or partner-platform access.

## Run PostgreSQL regressions

Use an explicitly disposable database owned by the non-CREATEDB migrator:

```powershell
docker compose exec -T db psql -U postgres -d postgres -v ON_ERROR_STOP=1 -c "CREATE DATABASE jobindex_test OWNER jobindex_migrator;"
$originalDatabase = $env:JOBINDEX_DB_NAME
try {
    $env:JOBINDEX_DB_NAME = "jobindex_test"
    Invoke-Jobindex migrate @("migrate", "--noinput")
    docker compose exec -T db psql -U postgres -d jobindex_test -v ON_ERROR_STOP=1 -f /opt/jobindex/004-product-roles.sql
} finally { $env:JOBINDEX_DB_NAME = $originalDatabase }
.\.venv\Scripts\python.exe manage.py test --settings=jobindex.settings_test --keepdb --noinput
.\.venv\Scripts\python.exe -m unittest discover -s dev/operations -p 'test_*.py'
```

`settings_test` intentionally permits the complete disposable regression credential environment; it is never a serving/worker profile. Do not pass test identity bypasses to a production database. Role-boundary cases require their documented local passwords; Windows skips symlink creation when the host lacks privilege. POSIX file ownership/symlink operation cases run on Linux; Windows skips those two. Do not mix ad-hoc smoke rows into an existing regression database: remove only owned disposable state before suite execution.

## Container deployment, CI and release

1. Review `.env.example`; create a protected filled copy **outside** the repository (POSIX mode 600 or private Windows ACL). Do not source the full file into an application process.
2. Choose self-hosted Linux/WSL, private database/storage, DNS/firewall/backup destinations and independent secrets. Production database bootstrap is intentionally `jobindex_dev`; changing `JOBINDEX_DB_NAME` does not retarget Compose.
3. Build locally with `docker compose --env-file /secure/jobindex.env -f compose.production.yaml build web`, or set `JOBINDEX_IMAGE` to the reviewed published GHCR **digest** and pull it. Keep the previous digest for rollback.
4. Start only `db`. Run `python dev/operations/jobindex_ops.py --env-file /secure/jobindex.env migrate --confirm migrate`, then `roles --confirm roles`. Inspect health/schema before starting `web caddy`.
5. Configure exact canonical HTTPS URL and explicit hosts. Only Caddy's configured private address is a trusted proxy. The fixed proxy subnet `172.30.40.0/29` must not conflict with host routes. Health is the sole HTTPS-redirect exemption; do not make database ports public.
6. Source and notification profiles remain opt-in. Do not enable notifications until production sender/domain and real-delivery checks are authorized. `local-mail` plus `JOBINDEX_ENV=local`, SMTP host `mailpit`/1025 and local sender captures container mail without real delivery.
7. CI runs disposable PostgreSQL/offline regressions and builds the image on PR/main/manual dispatch. Manual release runs that CI again before publishing `ghcr.io/<repository>:<commit-sha>`; it never deploys to a host. Configure required reviewers for the GitHub `release` environment before using it. Tags are not registry-enforced immutability; resolve/pin a digest for activation.
8. To roll back, stop source/notifier, assess migration compatibility, restore the previous reviewed image digest and verify readiness/read contracts. Do not automatically reverse data migrations or restore over the production database. An incompatible schema needs reviewed migration or isolated restore and separately authorized cutover.

The image runs UID/GID 10001 with read-only root/tmpfs/resource bounds. Caddy supplies TLS; production cookies are Secure/HttpOnly and HSTS is enabled. `check --deploy` intentionally warns about HSTS subdomains/preload until the real domain/all subdomains are reviewed. Loopback TLS smoke used an untrusted local CA with certificate bypass scoped to the smoke browser/client, not a machine-wide trust change.

## Encrypted backup and isolated recovery

Run on Linux/WSL with `age` installed from a reviewed official release, Docker access and an external private environment file. Keep identities separate from encrypted off-host backups. Directories must be owned by the operator and mode 700; files mode 600; symlinks and paths inside the repository are refused.

```text
python dev/operations/jobindex_ops.py --env-file /secure/jobindex.env backup --database jobindex_dev --directory /secure/backups --recipients /secure/recipients --confirm backup
python dev/operations/jobindex_ops.py restore --database jobindex_restored --target jobindex-restore-unique --backup /secure/backups/SELECTED.dump.age --identity /offline/age-identity --confirm restore
python dev/operations/jobindex_ops.py cleanup --target jobindex-restore-unique --confirm cleanup
```

Backup uses the read-only `jobindex_backup` login and RLS-aware `pg_dump`, streams into age encryption and removes incomplete output on failure. Restore creates only a new labeled volume/container with `--network none`, no host ports, no production grants, no app/source/notifier, and a single-transaction restore. Inspect restored counts/invariants and record evidence before any separately authorized cutover. Cleanup verifies every target label before removing anything; it never selects production by prefix alone.

Schedule backups, encrypted off-host copying/retention, restore drills and source-health monitoring on the trusted operator host. `source_status` exposes bounded private source metadata; readiness plus generic structured events support monitoring. No third-party paging/alerting destination, production backup schedule, measured RPO/RTO or on-call rota is silently provisioned.

## Integration verification evidence

Executed locally on the final integration work with generated independent credentials, assistant-owned Docker projects, fictional `.invalid` accounts/endpoints and original data only:

- Integrated PostgreSQL suite: **all 193 tests passed on Linux** against the actual private PostgreSQL service. The final Windows CI-equivalent environment passed 192 with one symlink-privilege skip. Initial failures exposed a protected fixture-cleanup relationship and float4 rank cursor tie loss; both were corrected before these final runs.
- Browser pagination on 45 permitted fictional rows: exact salary filters and tied ranks produced **20/20/5 distinct jobs**, preserved parameters and navigated backward to the identical second page; details rendered escaped source data. No external application link was followed.
- Actual source logins: configure-disabled → privileged bound-role provisioning → explicit fictional review → local licensed-file ingestion/update. One login saw only its bound scope; account SELECT and foreign-scope Job INSERT both failed with SQLSTATE `42501`.
- Actual ops login: grouped two sources' exact facts without replacing source identity. A new authorization revision withheld old unrefreshed representations. Scoped expiration recorded **46** removals. Latest revoked disposition erased **46** source rows, retained **46** removal audits and three authorization revisions, and left the independently sourced grouped job available.
- Automated discovery ran under the actual scoped login using an **offline substituted HTML transport boundary**: one fixture response, two unique reviewed destinations stored, no candidate traversal/activation. This did not exercise external HTTPS/DNS; transport behavior is covered separately by bounded fixture/socket regressions.
- Actual browser/account/notifier/Mailpit: signup, confirmation verification, login, password reset and session invalidation, saved job/search, explicit alert opt-in, one newly published matching alert, cross-process unsubscribe and a subsequent zero-message pass. No real delivery/provider account was used.
- Browser smoke found Chromium form POSTs with `Origin: null` under `no-referrer`. `same-origin` now preserves same-site CSRF origin and sends no external referrer; signup/reset/unsubscribe then passed.
- Linux image built after correcting static-output directory ownership. Private Compose database migrations/grants and non-root Gunicorn/Caddy health passed. Production-mode loopback HTTPS search/readiness returned 200; browser reset POST passed with Secure/HttpOnly CSRF cookie and HSTS. `check --deploy` emitted only the deliberately unselected HSTS subdomain/preload warnings.
- Actual protected backup/recovery tool on WSL: RLS-aware database dump encrypted with official age **v1.4.0** (download digest checked against its [official release metadata](https://github.com/FiloSottile/age/releases/tag/v1.4.0)), restored into a new PostgreSQL target, recovered both fictional accounts, and confirmed target network `none`. No application/ingestion/notifier was launched by restore.
- Offline operations safety regressions: **all 10 passed on Linux**; Windows passed eight with two POSIX-only skips. The documented PowerShell capability launcher actually queried PostgreSQL as `jobindex_web`, `jobindex_notify` and `jobindex_migrator`. Model/migration consistency reported no changes; installed dependencies passed `pip check`; the hash-locked runtime dependency audit reported no known vulnerabilities (not an OS/image audit).
- Official actionlint **v1.7.12** (release-asset digest verified) validated both workflows after correcting YAML scalar syntax. All **181** relative Markdown file/heading links resolved. A generated-secret/token scan across 194 publishable source/config/document files found no matches.
- Cleanup removed only assistant-owned smoke projects/volumes, the label-checked recovery target/volume, fictional input scratch, encrypted recovery output, temporary age tool/identity and private environment file. Managed browser tabs and loopback server processes were closed. The built local image `jobindex-app:integration-smoke` remains; no user/default Docker project was removed.

No production deployment, real source request, real email, measured source quality/relevance, production load result, agreed numeric SLO/cost/RPO/RTO acceptance or independent penetration assessment is claimed. CI/release definitions are supplied; remote workflow execution/publication is not implied by local command equivalents. Final PR records any later checks and exact cleanup state.

## Executed verification

Earlier feature evidence remains in the associated PR history: [synthetic ingestion](https://github.com/AlmisAli/jobindex/pull/1), [classification](https://github.com/AlmisAli/jobindex/pull/2), [status](https://github.com/AlmisAli/jobindex/pull/3), [projection](https://github.com/AlmisAli/jobindex/pull/4), [private search](https://github.com/AlmisAli/jobindex/pull/7), [browser](https://github.com/AlmisAli/jobindex/pull/8) and [filters](https://github.com/AlmisAli/jobindex/pull/9). Those historical scopes do not describe the present product surface.

## Classification and publication verification

The original-data classification/publication checks from ADR 0009 are retained in PR #2 and the integrated regressions. They are not legal approval or a representative real-source precision/recall study. Current integration evidence is above; [remaining launch gates](roadmap.md#remaining-launch-gates) are not waived.
