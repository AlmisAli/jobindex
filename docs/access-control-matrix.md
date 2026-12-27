# Access control matrix

## Status and interpretation

The integrated product has explicit web, notifier, scoped worker, operations, migration and backup grants, exercised locally under actual logins. See [the privilege runbook/evidence](local-development.md#database-privilege-boundary). This is not a production deployment assessment or source approval. Support/emergency/release-environment configuration not explicitly implemented below remains denied until separately authorized.

The [architecture](architecture.md), [security requirements](security-requirements.md) and [threat model](threat-model.md) define the trust boundaries. Every permission is default deny: a grant does not imply network reachability, deployment, authority to delegate it or access to unrelated fields/rows. Human permissions are individually attributable; one application database role per human is not required.

- **Read published:** currently permitted public fields for the specific display/API/notification operation, including required attribution; never raw facts/evidence.
- **Own:** authenticated owner, checked server-side on every lookup/mutation; an object ID is not ownership proof.
- **Scoped:** one reviewed source/task/environment and explicit actions/fields/hosts/retention.
- **Protected operator:** trusted authenticated host/secret access, not a public admin route or privilege inferred from private IP location.

## Human-to-application permissions

| Principal | Published jobs | Sources/operations | Personal state | Authority limit |
| --- | --- | --- | --- | --- |
| Anonymous visitor | Bounded search/detail/API; no job writes | Denied | Signup/login/reset and capability confirmation only; no saved-state access | No administration, arbitrary outbound fetch or ingestion |
| Signed-in user | Same published reads; no job writes | Denied | Own saved jobs/searches, verification/reset/change, consent/unsubscribe and deletion | No cross-user lookup/mutation/export or source/runtime privilege |
| Source operator through protected CLI | No extra public bypass | Configure disabled scope, record supported evidence review, inspect metadata, exact group/unmerge and approved rights erasure | Denied | An operator assertion is not actual source rights; no worker-role provisioning, account access or body export |
| Project owner/authorized rights approver | No implicit runtime bypass | Approve exact integration only with evidence | No routine personal-data access from ownership alone | Owner merges and authorizes production activation; credentials/emergency access remain explicit |
| Support/security/incident operator | No default extra access | Only separately assigned minimum incident actions | No blanket read/export/impersonation | Support/incident assignment and audit must precede access; not implemented by a public endpoint |
| Release maintainer | No data access | Verified-main artifact publication after configured environment approval | Denied | Publishing an image is not deploying; no production secrets/data in CI |

## Service-to-resource permissions

| Identity | Permitted resources/actions | Explicitly forbidden |
| --- | --- | --- |
| `jobindex_runtime` | Readiness query only | Public job/person/source tables, DDL and ingestion |
| `jobindex_demo` | SELECT fixed `postings_synthetic_demo` security-barrier view; loopback demo only | Raw tables, live rows, permission/run history, sequences and writes |
| `jobindex_ingest` | Original synthetic workflow and private status/search; synthetic RLS rows only | Live rows, personal tables, source approval, schema/grant changes |
| `jobindex_web` | SELECT display/API views; necessary account/session/saved-state CRUD; enqueue outbox and bounded request counters | Raw posting/location/compensation/authorization/run reads, source mutation, password/provider/source credentials outside its own account lifecycle, admin routes, notifier delivery actions and DDL |
| `jobindex_notify` | SELECT notify/recipient/subscription views; outbox/alert-ledger work; recipient locking and provider calls | Password hashes, sessions, unrestricted account table, saved jobs, source writes and source credentials |
| `jobindex_source_<scope_id>` via NOLOGIN worker group | Bound scope's source/authorization metadata, runs/postings/children and operational integration fields; own candidate insert/read and removal audit; guarded own-scope lock helper | Accounts/sessions/saved state/outbox, other source rows, registry approval updates, immutable posting identity and grouping changes, WorkerIdentity writes, DDL |
| `jobindex_ops` | Source registry/integration/review metadata; candidate import/status; explicitly granted posting identity/title/employer/application/location columns for exact grouping; UPDATE grouping only; guarded purge-function execution | Description bodies, private account/delivery tables, source binding writes, arbitrary fact mutation/DELETE, schema/role administration |
| `jobindex_migrator` | Protected schema/approved migration work; explicit app test exception only on `jobindex_test` | Ordinary web/worker serving and unrelated secret retrieval |
| `postgres` | Protected initialization/grants/source-login binding | Ordinary app use; never inherited by web/worker/notifier |
| `jobindex_backup` | Explicit persisted product tables/sequences, SELECT only, RLS-aware dump | Writes, sequence advancement, BYPASSRLS, DDL, source execution or restore authority by implication |
| Isolated restore operator/container | Selected encrypted backup into a new labeled private target only | Existing production targets, host ports/network access, app/worker/notifier activation and automatic production cutover |
| PR/fork CI | Original disposable data/credentials, dependency installation, tests and local image build | Production/source/provider secrets, production network/data and package publication |
| Manual verified-main release | Re-run CI, build and publish commit-addressed GHCR image with job-scoped package token | Deployment, production database, source/provider credentials and untrusted-branch artifact publication |

Exact grants/provisioning are [`004`](../dev/postgres/004-product-roles.sql) / [`005`](../dev/postgres/005-source-worker-role.sql), after migration `postings.0005_public_boundaries`. No future-table blanket privilege or default grants are introduced. RLS binds `SESSION_USER` to the privileged WorkerIdentity mapping; changing a caller scope variable or `SET ROLE` is not a new source identity. Helper execution for ops/backup is needed because PostgreSQL may evaluate worker-policy branches even when another permissive policy grants access; the helper returns only the caller's own binding.

The public web role legitimately has broader personal-table access than a single end user; owner-filtered application checks remain mandatory. Public job read-only semantics do not prohibit necessary account/session/outbox/counter writes or grant authority to ingest jobs. Raw source policy views are owned by the protected schema owner; routine callers cannot bypass their predicates.

## Signing and delivery credentials

- Web's `SECRET_KEY` signs sessions, verification and reset capabilities. It is not available to notifier/source/ops/migration.
- Notifier has its own process key and provider credential. Web/notifier share only a dedicated unsubscribe signing key; unsubscribe validation does not accept the web key as fallback.
- Worker, ops and migration keys/passwords are separate; unknown nonempty `JOBINDEX_SOURCE_*` secrets are refused outside worker. Delivery credentials are refused outside notifier.
- Host control shells may hold several secrets solely to launch filtered children. Compose explicitly maps each service's environment; never source a complete production environment file into an application process.
- Terminal outbox rows scrub recipient/body/metadata. Account deletion purges owned queued/saved data. Minimized audit and encrypted backup retention remain operated policy inputs.

## Network and outbound permissions

| Origin | Intended reachability | Denied/remaining boundary |
| --- | --- | --- |
| Internet client | Caddy TLS to approved web/API/account routes | Database, workers, protected CLI, backups and admin |
| Caddy | Web on fixed private proxy network; certificate egress | Source/personal database credentials |
| Web | Private web/database network; no internet-egress network | Source requests, metadata/control plane, arbitrary URL proxying |
| Source worker | Own private database network and source-egress network; normal requests pinned to approved public HTTPS endpoint | Normal fetcher rejects private/mixed DNS, redirects and proxies. A compromised worker can bypass application policy: host egress/firewall review remains required |
| Notifier | Private notify/database, local Mailpit or approved HTTPS provider outbound | Source crawling, arbitrary recipient callback URLs and personal session credentials |
| Protected ops/migration | Their own private database networks | Public management endpoint and unrelated internet dependency |
| Restore | Network `none`, no published ports | Every external/app/source/notifier connection |
| CI/release | Required build/test/registry endpoints only; disposable state | Production data plane and secrets |

Only the exact configured Caddy peer may supply forwarded address/protocol. Gunicorn does not independently trust forwarded scheme headers. The health endpoint's HTTPS redirect exemption does not grant data access. Docker/host administrators remain trusted and can inspect secrets/volumes; container application isolation does not constrain them.

## Verification and change control

Test both positive access and denial with actual runtime identities before relevant I/P/A/O exposure gates. Current local evidence includes scoped worker account/foreign-source denial, actual ops grouping/purge, public revision withdrawal, owner/consent regressions, private container TLS and isolated encrypted recovery. No actual live-source transport, production security/load study or independent penetration test is claimed.

Review grants when source/features/identities/CI/network boundaries change. Remove obsolete grants, aliases and credentials at cutover; do not add compatibility privileges. Source rights, production secret/access provisioning, release required reviewers and backup/operator policy remain [explicit launch gates](roadmap.md#remaining-launch-gates).
