# Architecture baseline

Status: locally implemented Django/PostgreSQL modular monolith, with separate web, source-worker, notifier, operations, migration and backup capabilities. Original fictional data exercises the broad product; a reviewed Jobicy public-API scope now supplies real local listings. No production service is deployed. [Launch gates](roadmap.md#remaining-launch-gates) remain explicit.

## Approved decisions and current integration

ADRs [0001](adr/0001-architecture.md)–[0009](adr/0009-classification-publication-policy.md) retain their historical decisions: modular monolith, Python/Django, PostgreSQL search, templates, Canadian eligibility, separate job/source identity, isolated local roles, checkpointed ingestion and evidence-based classification. The owner subsequently authorized the remaining product as one integration PR, selected self-hosted Docker, Mailpit locally and Resend HTTPS for production. Production activation remains a separate decision.

## Components and flows

```mermaid
flowchart LR
    U[Browser or API client] --> C[Caddy TLS]
    C --> W[Django web / catalog / accounts]
    W -->|Public views and personal tables only| DB[(Private PostgreSQL)]
    S[Exactly approved source] -->|Untrusted bounded response| I[One scoped source worker]
    I -->|Pinned HTTPS and reviewed host| S
    I -->|Own source RLS rows only| DB
    N[Notifier: matching and durable outbox] -->|Notify views and outbox only| DB
    N --> M[Mailpit local / Resend HTTPS production]
    O[Protected operator CLI] -->|Source metadata / exact grouping / purge function| DB
    B[Protected backup operator] -->|Read-only RLS-aware dump| DB
    B --> E[Encrypted off-host storage]
```

Compose gives the web process only proxy and web/database networks; it has no internet-egress network. Source and notifier processes have different database networks and separate outbound networks. The database has no published production port. Caddy is the public entrypoint; the only trusted forwarded-header sender is its explicit private address. This network layout does not prevent a compromised worker from making its own arbitrary outbound connections: the application fetch policy governs normal worker requests, not a kernel-enforced destination firewall. Host firewall/egress review remains a launch requirement.

## Module ownership

| Module | Responsibility |
| --- | --- |
| `postings` | Source facts/provenance, validation/classification, internal policy assessment, operation-specific public views and original synthetic workflow |
| `indexing` | Reviewed integrations, scoped adapter/transport, scheduling/leases/quota, lifecycle/expiration/erasure, exact grouping audits and discovery candidates |
| `catalog` | Shared search/filter/pagination consumers, HTML/detail/API, fresh visible-row comparison and database-backed request budgets |
| `accounts` | Account/session lifecycle, verified destination, owner-filtered saved data, alert consent and deletion |
| `notifications` | Provider-independent outbox, bounded claim/retry, new-job matching, send-time checks and unsubscribe |
| `jobindex` | Isolated settings/WSGI profiles, proxy/host/security middleware and readiness |
| `dev/postgres`, `dev/operations` | Explicit grants/provisioning and protected migration/backup/recovery operations |

No broker, external search store, inline HTTP-to-worker calls or generic service framework is introduced. Templates deliver the core flows without client JavaScript.

The compact workspace compiles Tailwind utilities, bundles Flowbite Collapse, uses self-hosted HTMX for same-origin HTML fragments and serves a Lucide SVG sprite. Existing controllers retain cancellation, sequencing, history, native dialogs, owner-scoped mutation feedback and appearance. Django still renders core pages; no separate frontend runtime, CDN or external fonts are needed. Full-page and fragment paths share operation-specific publication checks. A database-free local visual profile uses original fictional rows and is excluded from the production image.

## Execution and consistency

- Each source worker polls only its bound source. The trusted-host scheduler runs bounded concurrent, credential-isolated subprocesses, never a shared Django worker. PostgreSQL due time, daily request counters and lease token prevent overlapping requests; a per-source advisory lock serializes writes and rights disposition. Jobicy uses one reviewed latest-ten request every four hours, not cursor traversal; six-hour freshness exclusion bounds old observations. HTTP 429 Retry-After can extend retry due time.
- Default integration values are not approval: source configuration manifests must supply every budget. Exact review enables an integration; newer revoked/suspended/expired/incomplete permission never falls back to an older approval.
- Lock order is source advisory lock → scope row → integration → run/posting. A security-definer helper permits scoped workers to lock their registry row without registry-update authority. Grouping locks all contributing scopes in sorted order. Erasure waits out ingestion before deleting source facts.
- Facts remain on `SourcePosting`; `Job` is a grouping identity, not a merged title/salary/body. Private exact grouping requires matching application URL, employer, title and supplied locations across all contributors; unmerge creates new identities and an audit.
- Full-text vectors/ranking are computed from current permitted view fields. There is no asynchronous index/cache to invalidate. Signed keyset cursors bind search state and consumer context. PostgreSQL float4 rank is widened before transport so cursor ties round-trip exactly.
- Web/API reads use repeatable-read, read-only snapshots, then fresh per-operation visible-row comparison. Changes/withdrawals fail the whole response closed. The final recheck cannot recall bytes already emitted or eliminate the interval between its database statement and network transmission.
- Notifier matches only current notify-permitted rows with both first observation and explicit source publication after subscription creation. Delivery holds a user advisory lock and outbox lease, rechecks consent/current content, then calls the provider. Unsubscribe/deletion waits for already in-flight sends and cancels subsequent queued work; accepted mail cannot be recalled.

## Credential and storage boundaries

`jobindex_web` reads display/API views and owns application-level personal operations, never source facts. `jobindex_notify` reads minimized recipient/subscription/notify views and manages the outbox/delivery ledger, never password hashes/sessions. Each `jobindex_source_<scope_id>` login inherits the NOLOGIN worker group but is bound by `SESSION_USER` RLS to one source. Operations has metadata/approved grouping columns and erasure-function execution, not account or body access. Backup is read-only; migration/bootstrap are protected one-shot identities.

Web and notifier have different `SECRET_KEY` values. Only their dedicated unsubscribe signing key is shared; it cannot mint accepted verification/reset/session capabilities. Source, ops and migration keys are separate and receive neither personal nor provider credentials. Host CLI launchers and Compose map only each process's credentials. Docker/host administrators remain trusted and can inspect containers/volumes.

Personal records persist until owner deletion; account deletion removes saved state, queued delivery and associated account data. Terminal outbox rows scrub recipient/body/metadata; minimized status/audit records and backups still require an operated retention schedule. No resumés, applications, billing or employer administration are collected.

## Deployment and operations

The application image runs as UID/GID 10001, uses a read-only runtime filesystem and bounded tmpfs/resources, and builds static assets without database/provider secrets. Caddy terminates TLS; Gunicorn does not independently trust forwarded scheme headers. Production requires canonical HTTPS site URL, explicit hosts, independent secrets, secure cookies and HSTS. Subdomain/preload HSTS remain deliberately off until actual domain ownership is reviewed.

CI builds/checks/tests disposable original data without production credentials. Release automation builds/publishes the image; it does not SSH to or activate a production host. Protected operations perform explicit migrations/grants and encrypted `age` backups. Restore creates a new network-`none` PostgreSQL target with no app, source or notifier; it is never an automatic cutover.

## Remaining decisions and evidence

- Additional employer/feed rights/access and representative coverage: Jobicy's explicit public reuse grant covers its bounded reviewed endpoint only; the 121 employer-board candidates remain unapproved.
- Actual host/domain/DNS/firewall/egress, protected secrets/storage, backup retention/off-host copy and operator alerting destination.
- Resend sender/domain verification and authorized real delivery/bounce/suppression testing.
- Measurable relevance/classification/deduplication quality, freshness, throughput, latency, availability and cost targets on agreed workloads.

Local smoke and regressions establish behavior under original fictional inputs plus the bounded Jobicy live sample, not representative source quality or production acceptance. See [the executable runbook](local-development.md) and [access matrix](access-control-matrix.md).
