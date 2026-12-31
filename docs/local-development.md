# Local Django, mail and deployment operations

## Scope and safety

The product is implemented for local development and isolated deployment verification. No production host or real email delivery is established by this guide. Use original fictional data and disposable accounts for synthetic workflows. Provider names, candidate URLs and fictional test approvals are not real permission evidence. The [Jobicy review](source-evaluation-register.md#jobicy-public-api--2026-12-30) records an explicit public API reuse grant; that grant is distinct from human feature acceptance, an actually executed scoped approval and a measured live run. An empty public catalog is correct until a source is separately configured, approved and observed under its reviewed rights.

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

### Jobicy free public API scope

The [2026-12-30 source-specific review](source-evaluation-register.md#jobicy-public-api--2026-12-30) records the official [Fair use](https://jobicy.com/jobs-rss-feed#japi-fair-use) and FAQ permissions: no account/key or separate provider permission is required for normal free API integrations, including commercial job boards, storage, caching, processing and redistribution. This covers scoped normalization, display, indexing and public API use, not employer-board scraping. The separately recorded operational review and live measurements are [below](#jobicy-live-cycle-evidence--2026-12-30).

The scoped request is `https://jobicy.com/api/jobs?count=10&geo=canada&industry=engineering,data-science,cybersecurity`. Keep one bounded request per scheduled attempt, with the existing 256 KiB/100-record transport/parser ceilings. This is only the latest page of up to ten matching Canadian-eligible engineering, data-science or cybersecurity listings. Do not follow cursors, detail/application URLs or employer candidates; do not call it full feed traversal or complete Canadian/employer coverage. Full descriptions are usable only within the bounds and through the existing untrusted-content rendering boundary.

The discovery feed covers seven publication days with a three-hour publication delay. Configured refresh is every four hours; Jobicy permits a new automated pass **no more than once hourly** (at least a one-hour interval), with scheduling away from minute 00. Stay within its shared 30 requests/second/IP ceiling, honor `Retry-After` on 429 and use bounded scheduling/backoff. Counts and actual run outcomes are operational evidence, not an inferred consequence of the rights grant.

Clearly display **Jobicy** attribution with a visible source link. Every free-API Apply link must keep the original supplied Jobicy job-page `url`, not a guessed direct employer/ATS link. Preserve provenance in public API records; do not represent these as original postings. Structured salary values retain their supplied currency and period without conversion: Canadian eligibility does not mean CAD compensation.

Never close missing jobs from this partial page or from absence in the seven-day feed. Jobicy's separate [status API](https://jobicy.com/jobs-rss-feed#japi-status-check) distinguishes active, closed and unknown; unknown is not confirmed closure, and status synchronization is not implemented by this one-page request. At ingestion, an already-passed supplied expiry yields a closed observation; otherwise a returned active listing is open at observation time, including with null expiry. Provider scheduled expiry is not persisted in the canonical schema, so exact future-timestamp closure is not guaranteed. Freshness rules hide stale observations, and separately reviewed expiry policies still apply; these controls do not prove real-time provider availability or authorize missing-snapshot closure. Keep closed/expired jobs out of active results and clearly unavailable in retained saved histories.

Himalayas is a researched alternative, not this integration: [terms clause 113(c)](https://himalayas.app/terms) permits own-site/app display under conditions but prohibits onward third-party redistribution, including feeds and JobPosting structured data. Additional permission would be needed for this product's public API use. Existing requested ATS/employer candidates, Adzuna and Jooble retain their independent unresolved rights/credential gates.

### Concurrent scheduling and initial-cycle evidence

`python -m indexing.scheduler` is a standalone trusted-host orchestrator, **not** a shared Django worker. Each source runs in a fresh `run_source_worker --once --json` subprocess with its exact `jobindex_source_<scope_id>` login and its own environment. Sources run concurrently (default four; bounded 1–16); one failed source does not cancel another. `--loop` repeats complete cycles, reloading protected configuration each time. PostgreSQL leases, source-specific due times, advisory locks, reviewed intervals, bounded transport, SSRF DNS pinning, quotas and exponential backoff remain enforced inside each source worker. A second scheduler cannot bypass those protections.

Keep both the scheduler manifest and every environment JSON **outside the repository** in operator-private storage. POSIX files must be regular, non-symlink, current-user-owned mode 600; on Windows provision and verify private NTFS ACLs separately (POSIX ownership/mode checks are unavailable). Never put real credentials in docs, registry files, arguments or checked-in examples. The orchestrator is trusted with all supplied source capabilities; children receive only an allowlisted system environment, explicit common worker settings, their own login/password/signing key and at most one explicitly supplied `JOBINDEX_SOURCE_*` secret. Shell secrets, proxy settings, mail/account/ops credentials and Python injection environment variables are not inherited. The child still verifies its actual database identity, bound source and current approval before access.

Manifest schema: `{"version":1,"sources":[]}` is the valid no-approved-source configuration. Each nonempty source entry has exactly `scope_key`, `environment_file` (absolute path to its private JSON), and optionally `local_file` (the exact approved absolute local feed path). Environment JSON contains string keys/values: required `JOBINDEX_WORKER_USER`, `JOBINDEX_WORKER_PASSWORD`, `DJANGO_SECRET_KEY`; optional `JOBINDEX_ENV`, `JOBINDEX_DB_HOST`, `JOBINDEX_DB_PORT`, `JOBINDEX_DB_NAME`, `JOBINDEX_WORKER_SECRET_KEY`, `JOBINDEX_ALLOWED_HOSTS`, `JOBINDEX_SITE_URL` and one approved source-secret variable. Reusing one login for different entries is refused. These files never configure, enable or approve sources; provisioning and independently reviewed manifests remain prerequisites.

```powershell
.\.venv\Scripts\python.exe -m indexing.scheduler --manifest C:\private-jobindex\scheduler.json --once
.\.venv\Scripts\python.exe -m indexing.scheduler --manifest C:\private-jobindex\scheduler.json --loop --poll-seconds 30 --concurrency 4
```

The first command is an actual live ingestion cycle, even when it correctly launches zero workers. A registry review alone is not a live cycle: `indexing/data/employer_candidates.json` supplies candidate/permission-skip counts only, never authorization or source credentials. Every cycle emits one machine-readable JSON line with candidate counts, `configured_sources`, `sources_attempted`, `sources_integrated`, distinct currently display/index-permitted `employers_observed`, collected/accepted/rejected postings, unique Canadian display-and-index-permitted job identities **observed in that cycle**, safe failure reasons, permission skips and elapsed duration. Source counts are not employer counts: one aggregator can supply multiple employers. Employer comparison keys stay private and no employer hashes are emitted in the report. Unknown subprocess outcomes are reported as `attempts_unknown`, not guessed failures or successful fetches. Successful empty or partial results do not imply a full employer catalog. An accepted posting is not necessarily Canadian, current, technology-relevant or permitted for publication. Zero indexed observations is not a claim that the persisted catalog is empty.

Exact duplicate *candidates* compare only currently display/index-authorized Canadian facts (application URL, employer, title and explicitly permitted locations), without descriptions or private evidence. Within-source and cross-source candidate counts are separate. Hashes used internally for comparison are not emitted in the cycle report. This is detection, not automatic grouping or deletion: `duplicates.grouped` and `duplicates.removed` remain zero because the scheduler performs neither. Existing scoped identities and all source facts remain intact. A reviewer must use `deduplicate_jobs` for compatible exact groups, with its source locks and audit; already grouped job identities count once. No fuzzy matching, permission blending or synthetic comparison is performed.

Expiry runs in each scheduled worker only where current authorization explicitly includes `remove` and a reviewed expiration policy; otherwise it is not silently invented. Public freshness already suppresses old records. Reviewed complete-snapshot removals remain independently guarded, and incomplete/rejected snapshots cannot close missing facts. Normalized updates retain source publication/update timestamps and observation/revision history, attribution obligations and approved application/source links. Workers never follow pagination, application links or candidates automatically. Greenhouse/Lever/JSON-LD/licensed JSON support is not a grant for other platforms; Workday private endpoints, Ashby aggregation, Adzuna and Jooble are not guessed or fetched without exact approved access/contracts.

Cycle `postings_expired` and `postings_snapshot_closed` count audited source-state closures separately from duplicate handling; neither is physical deletion. `postings_metrics_scope` identifies completed-source observations and `postings_metrics_incomplete` warns when a failed/unknown worker may have fetched or committed work not represented in the summed posting counters.

Private worker JSON includes safe run outcome/counts, source failure status and optional `expired` / `expiration_error`; no endpoint, credential, input body, file path or raw stderr is returned. Child stderr is discarded and stdout goes to an auto-unlinked private temporary file with a bounded report read and 180-second process timeout. A process timeout can leave a committed checkpoint/lease; subsequent cycles honor its real DB state rather than reporting invented completion. Collect private cycle JSON separately from public evidence and do not confuse operator test fixtures with real employer ingestion.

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

## Jobicy live-cycle evidence — 2026-12-30

The exact scope `jobicy:public:canada:technology` was configured disabled using the real ops identity, provisioned with its own `jobindex_source_1` login, then enabled by operational authorization revision 1 referencing the official public reuse grant. This records the exercised source review, not a provider letter, deployment or human feature acceptance.

| First cycle, 2026-12-30 05:50:36 UTC | Observed |
| --- | ---: |
| Configured / attempted / integrated source scopes | 1 / 1 / 1 |
| Collected / normalized accepted / rejected records | 10 / 10 / 0 |
| Unique Canadian display-and-index-permitted jobs observed | 3 |
| Distinct employers among those permitted observations | 3 |
| Duplicate candidates / grouped / removed | 0 / 0 / 0 |
| Failed sources | 0 |
| Expired / complete-snapshot closures | 0 / 0 |
| Employer-board candidates / permission-skipped candidates | 121 / 121 |
| Elapsed cycle time | 1.515 s |

The source run correctly reports **partial**, not complete coverage. Seven accepted facts did not pass public eligibility/publication rules; accepted storage is not a public-job count. One aggregator source is not three employer-board integrations. A zero-duplicate ten-record sample does not measure dedupe quality. Do not extrapolate the sample to Canadian market coverage.

The scheduler remains a local trusted-host process, polling due state every 30 seconds, with a four-hour source interval, max ten records, 256 KiB/30-second fetch bounds, six daily requests, three-failure suspension and a 300-second lease. Scoped freshness/expiry is six hours; the partial page never closes missing rows as a complete snapshot. No cursor traversal, separate provider status synchronization or exact future provider-expiry persistence is implemented. Old observations can be hidden even if a job remains available; current closure can lag until a refreshed observation/freshness cutoff. Supply a broader authorized contract before claiming complete or real-time coverage.

At **23:17 UTC**, after resuming the workstation, the source status showed revision 1 enabled, two requests that day, last run 2, zero failures and next due at **2026-12-31 03:15 UTC**. The actual catalog still contained three qualifying rows, with a refreshed RevenueCat data-science role rather than the first sample's security role. Counts/titles change legitimately; the first-cycle table is timestamped historical measurement, not a frozen live catalog.

The real restricted web identity served search, title sorting, exact USD salary filtering, details/attribution and supplied Jobicy Apply links. An original disposable `.invalid` account persisted an actual job save and saved search, then was deleted through the UI. Mobile 390px filters/details had no horizontal overflow or browser errors. Outbound application URLs were inspected, not visited; no real account email or notification was sent.

Protected worker/configuration/review JSON and scheduler manifest reside outside the repository in `$HOME\.jobindex-local-sources`, with NTFS inheritance disabled and current-operator-only access. No password or signing key is documented or checked in. To resume the already provisioned local source:

```powershell
.\.venv\Scripts\python.exe -m indexing.scheduler --manifest "$HOME\.jobindex-local-sources\scheduler.json" --loop --poll-seconds 30 --concurrency 4
```

This command is local to the provisioned workstation; a fresh checkout requires independently provisioned roles, protected credentials and reviewed source manifests. PostgreSQL due state survives scheduler restarts. Stop the foreground process to stop scheduling; do not bypass due times to manufacture extra initial passes.

Current verification: **243 PostgreSQL tests passed with two platform-specific skips** in 79.478 s; `npm run build:frontend`, `npm audit` (zero known findings) and the production Docker build passed. A separate disposable database also exercised two actual source-bound subprocesses concurrently (1.016 s), repeated not-due behavior, exact operator grouping and real withdrawal clearing. These fictional-source checks establish concurrency/isolation behavior; only the one Jobicy source supplied real feed metrics. Current visual fixtures and screenshots are described in [the frontend packet](frontend-review.md).

No production host/domain, remote deployment, full-feed quality/relevance/load benchmark, independent penetration assessment or real email delivery is claimed. Requested ATS/employer platforms, Adzuna and Jooble retain their own documented rights/credential blockers.

## Integration verification evidence

Historical integration work below used generated independent credentials, assistant-owned Docker projects, fictional `.invalid` accounts/endpoints and original data only; it predates the separately measured Jobicy/component revision above:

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

This historical integration packet claims no production deployment, real source request, real email, source-quality/load acceptance or independent penetration assessment. Later Jobicy/component evidence is recorded separately above; CI/release definitions do not imply hosted execution.

## Executed verification

Earlier feature evidence remains in the associated PR history: [synthetic ingestion](https://github.com/AlmisAli/jobindex/pull/1), [classification](https://github.com/AlmisAli/jobindex/pull/2), [status](https://github.com/AlmisAli/jobindex/pull/3), [projection](https://github.com/AlmisAli/jobindex/pull/4), [private search](https://github.com/AlmisAli/jobindex/pull/7), [browser](https://github.com/AlmisAli/jobindex/pull/8) and [filters](https://github.com/AlmisAli/jobindex/pull/9). Those historical scopes do not describe the present product surface.

## Classification and publication verification

The original-data classification/publication checks from ADR 0009 are retained in PR #2 and the integrated regressions. They are not legal approval or a representative real-source precision/recall study. Current integration evidence is above; [remaining launch gates](roadmap.md#remaining-launch-gates) are not waived.

## Isolated fictional visual workspace

Use this **local visual testing only** workspace to exercise the catalog UI without loading synthetic records into PostgreSQL, approving sources, creating accounts or contacting employers. Its 36 original fictional Canadian roles are not real vacancies. All employer names, descriptions and compensation are invented interface scenarios; they are not source permissions or ingestion evidence.

From the host virtual environment:

```powershell
$env:JOBINDEX_ENV = "local"
.\.venv\Scripts\python.exe manage.py run_local_visual --settings=jobindex.settings_visual --port 8001
```

Open `http://127.0.0.1:8001/`. The real restricted-web catalog can remain on port 8000; neither workspace shares records, sessions or accounts. No database credentials, migration, fixture import or source approval is required. The fixture profile uses Django's dummy database backend and an ephemeral process-only pagination signing key. Restarting it invalidates old page links.

The launcher binds only `127.0.0.1` and accepts no host option. Settings require an explicit `JOBINDEX_ENV=local`; middleware independently rejects non-loopback peers, non-loopback hosts and all mutation methods. Forwarded headers cannot authorize a remote peer. Never publish or reverse-proxy this development server. The production URL configuration does not include these routes.

The workspace renders the same catalog search, list, detail and fragment templates with `local_visual_fixture=True`. Every card and detail is labelled fictional; save, account and application actions are unavailable. Native links remain on this fixture origin. `/jobs/1/` is an example detail; `/locations/?q=Ottawa` supplies local fixture location suggestions. There are no account, notification, API-ingestion or application endpoints.

Search uses case-insensitive all-word matching over the original fixture text, title-weighted recommendations, title sorting and newest-first sorting. It is a visual search implementation, not a replacement for the production PostgreSQL full-text relevance engine. Both use the shared validated filter vocabulary. Salary matching uses exact decimals, inclusive overlapping ranges, explicit currency/pay-period comparison, prediction opt-in and same-office location salary matching; it never converts currency or annualizes pay. The scenarios include hourly/day pay, a USD comparison, unknown compensation, an illustrative predicted range, one-sided bounds and multiple offices. Counts reflect actual filtered fixture rows; signed, filter-bound pages contain up to 20 rows.

Fixture isolation and edge-case regressions live in `catalog.test_visual` and were included in the current 243-test PostgreSQL run. This setup section is not an additional test execution; current browser evidence is in the frontend packet.
