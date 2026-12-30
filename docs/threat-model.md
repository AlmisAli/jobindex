# Threat model

## Status, scope and security objectives

This is the target-system threat model, not a production assessment or source approval. [Historical integration evidence](local-development.md#integration-verification-evidence) covers scoped role denials, original-data public/account/mail flows, withdrawal/erasure, loopback TLS and isolated recovery. [Jobicy live evidence](local-development.md#jobicy-live-cycle-evidence--2026-12-30) records bounded real HTTPS ingestion under an explicit public reuse grant. No real email, penetration test, production load result or full infrastructure assessment is claimed.

Implemented architecture: Django modular monolith, PostgreSQL search, escaped templates and separate web, source-bound RLS workers, notifier, private CLI and protected operations. The synthetic workflow remains separate and nonpublishable. [Current architecture](architecture.md) supersedes the historical runtime subset in ADRs 0007–0009 without creating real source permission.

The component revision keeps self-only CSP and same-origin fragment requests: HTMX eval/scripts/indicator-style injection and history caching are disabled; only Flowbite's class-based Collapse is bundled. No external fonts, logos or CDN code are introduced. Local visual routes use a dummy database, explicit local settings and loopback-only/read-only middleware; their modules are excluded from the production image. Jobicy's free Apply URLs remain on the supplied source, salaries are not relabelled as CAD, and partial-page absence never proves closure. Six-hour freshness exclusion is not real-time status verification or exact future expiry.

[ADR 0009](adr/0009-classification-publication-policy.md) adds conservative title/source-level evidence and an internal current-metadata publication assessment, not a public serializer or permission token. Misclassification remains possible on unreviewed source wording; original cases do not establish live accuracy. Permission/content can change after assessment, so future public delivery must enforce current eligibility, field projection, attribution and revision consistency at its transaction boundary. No concurrent withdrawal/removal protection is claimed by this preflight result.

The private [run-status CLI](data-model.md#private-operational-status) minimizes output and reads one repeatable-read, read-only snapshot without taking the producer lock. Stored running state is not proof that a worker is alive; a killed process can leave a committed checkpoint. It reuses the ingestion credential, which retains dataset write privileges outside this command: transaction protection does not isolate a compromised credential or create a new read-only operator role. No status HTTP route, live permission or remote-administration mechanism is added.

The internal [permission-filtered projection](data-model.md#internal-permission-filtered-projection) prevents an old permission decision being joined to newer posting/child facts within a read. It omits private evidence/IDs and unrequested fields, but preserves source text as untrusted plain text. It does not sanitize HTML, authorize public rendering or make JSON safe to embed in a script. An old in-flight snapshot can complete after withdrawal; future delivery must enforce current authorization/time and removal/index/cache rules rather than treat the JSON or private decision as a token. No public route or new grant is introduced.

The separately approved [private synthetic-search CLI](data-model.md#private-synthetic-full-text-search) sends bounded plain-query text as PostgreSQL parameters, excludes noncurrent/invalid/closed/ineligible or nonsingleton facts, and returns only bounded synthetic summaries from one read-only snapshot. No query/body/URL/evidence fields are exposed as output fields. Result limits do not bound the database scan/sort; the existing statement timeout remains the local work bound, not a capacity benchmark. This adds no public route or live indexing right; source text in JSON remains untrusted, and the ingestion credential retains its existing privileges outside the command.

### Integrated mitigations and residual risks

- Authenticated source login, not a session scope variable, binds RLS rows. Workers cannot read accounts/other scopes or mutate registry/grouping. Bootstrap/migration, Docker administrators and backup operators remain trusted; stolen host/backup authority exceeds an app role.
- Public display/API/notify views minimize fields and enforce latest revision, freshness, classification, operation and attribution. Fresh post-snapshot rechecks fail changed responses closed; they cannot recall bytes already sent or remove the statement-to-network interval.
- Source advisory/scope locks serialize accepted writes with review/erasure. New authorization revisions hide old observations until refreshed. Discovery stores inert reviewed-host candidates and never follows/approves them.
- Pinned public-DNS HTTPS transport rejects private/mixed DNS answers, proxies and redirects and bounds normal fetches. A compromised worker can bypass application code through its outbound network; actual host firewall/egress review is still required.
- Account ownership checks, CSRF, verified destination, opt-in and user/outbox locking protect personal mutations/delivery. Separate notifier signing key shares only scoped unsubscribe authority with web. Provider-accepted mail cannot be recalled; SMTP crash-after-accept can duplicate, and real delivery/bounce/suppression evidence is absent.
- Generic structured events and terminal outbox scrubbing avoid payload/destination logs. Saved state persists until deletion; minimized audit and encrypted backups require an operated retention policy. Browser history may retain search/capability URLs, so treat verification/reset/unsubscribe links as secrets.
- Non-root/read-only containers, private database networks, explicit trusted proxy, production secure cookies/HSTS and isolated restore were exercised locally. Actual domain, release approvals, off-host backup schedule, operator alerting, live quality and capacity remain launch gates.


Security objectives are to:

1. Publish only authorized, validated job data with provenance and defensible freshness; preserve source permissions and Canadian eligibility rules.
2. Keep public search/read operations separate from job ingestion, private administration and deployment authority.
3. Prevent external content and URLs from becoming code, arbitrary network access or unbounded resource consumption.
4. Keep personal saves/searches, account/session data and alert destinations isolated by owner and inaccessible to ingestion workers.
5. Recover from failures and security incidents without leaking data, bypassing permissions or inventing freshness and availability claims.

Read with [architecture](architecture.md), [product requirements](product-requirements.md), [security requirements](security-requirements.md) and [access control matrix](access-control-matrix.md). Requirement IDs below refer to the security catalog. Future evidence must meet its [gate and evidence rules](security-requirements.md#acceptance-gates-and-evidence).

## Assets and data classification

| Asset | Sensitivity and integrity concern | Intended access |
| --- | --- | --- |
| Published normalized jobs, approved attribution, eligibility and freshness | Public only after validation and permission review; malicious modification can mislead applicants | Bounded public read/search; restricted worker writes and approved private operator actions |
| Source URLs, permission records, configuration and credentials | A URL is untrusted input; credentials and private approval correspondence are restricted; an approved source can still be compromised | Source-scoped workers/operators; only approved non-sensitive attribution is public |
| Raw/quarantined payloads, parser output and checkpoints | Untrusted and possibly malicious or unexpectedly personal; not a public dataset | Minimum ingestion/diagnostic access with bounded retention |
| Account/session records, saved jobs/searches, alert consent and destinations — planned | Private; job interests and search history can reveal personal circumstances | Owner-authorized application operations; minimal approved account/alert operations; never ingestion workers |
| Logs, traces, metrics, audit records and security evidence | Can contain identifiers, tokens or sensitive query context; integrity matters for response | Scoped operations/security access; sanitized public summaries only |
| Database, backups and recovery material | Authoritative availability/integrity; backups inherit the sensitivity of their contents | Restricted runtimes, separately authorized backup/restore and migration operations |
| Code, dependencies, build artifacts, CI configuration and deployment credentials | Modification can compromise every other asset | Reviewed changes and protected release authority; no privileged secrets for untrusted PR code |
| Infrastructure identities, network configuration and admin access | High-impact control plane; compromise can defeat application controls | Explicit private privileged paths, not ordinary app/worker accounts |
| Source capacity and project resource budget | Exhaustion harms upstream operators and project availability/cost | Source-authorized retrieval and bounded application use |

## Actors and assumptions

Threat actors include anonymous clients and scrapers; signed-in users attempting cross-account access; malicious or compromised employers/feed maintainers; attackers influencing source links, DNS or redirects; compromised dependencies/actions; untrusted repository contributors and fork PRs; and compromised or overprivileged staff/runtime credentials. Accidental operator mistakes, format changes, source outages and deletion failures are also modeled.

No source, public repository, source-provided HTML, dependency or private-network caller is trusted simply because it is familiar. Source permission, identity, data correctness and network destination validation are separate checks. HTTPS does not make source content safe. A syntactically valid application URL is not a guarantee that a job or employer is legitimate.

The model assumes public clients need no direct database or worker connectivity. A scheduler/queue is not assumed to exist. If one is later approved, its message producers, consumers, payload sensitivity and administrative access require a model update. The exact mechanism enforcing workload and egress isolation remains a decision, not an implemented safeguard.

## Data flow and trust boundaries

The diagram is a logical target, not a deployment inventory. Boxes inside a private zone are not thereby mutually trusted. Dotted paths/components are planned or conditional; they are not selected infrastructure. The personal/admin capabilities are logical parts of the modular monolith, not a decision to create additional services.

```mermaid
flowchart LR
    subgraph INTERNET[Public and untrusted systems]
        CLIENT[Anonymous browser or API client]
        USER[Account holder - planned]
        SOURCE[Authorized source endpoint - content still untrusted]
        PR[Untrusted contribution or dependency]
    end

    subgraph PUBLIC[Approved public application surface]
        WEB[Django web and search API]
        PERSONAL[Account and personal routes - planned]
    end

    subgraph PRIVATE[Private runtime and data boundary]
        ADMIN[Private administrative capability]
        FETCH[Isolated ingestion worker and fetch policy]
        NORMALIZE[Bounded parse validate and publication steps]
        PG[(Private PostgreSQL)]
        ALERT[Minimal alert capability - planned placement open]
        OPTIONAL[Queue or separate search - only if later approved]
        OBS[Restricted redacted operational evidence]
        BACKUP[Restricted backup and isolated restore target]
    end

    subgraph CONTROL[Separately authorized private control access]
        OP[Authenticated authorized operator]
        RELEASE[Protected reviewed release path - tooling open]
    end

    CLIENT -->|F1 bounded read requests| WEB
    WEB -->|F2 published job reads using restricted role| PG
    WEB -->|F3 escaped approved fields| CLIENT
    USER -.->|F4 authenticated own-record operations| PERSONAL
    PERSONAL -.->|F5 authorized personal operations and public job reads| PG
    FETCH -->|F6 policy-checked outbound retrieval| SOURCE
    SOURCE -->|F7 untrusted bounded response| FETCH
    FETCH -->|F8 untrusted payload| NORMALIZE
    NORMALIZE -->|F9 restricted ingestion writes and publication| PG
    OP -->|F10 private authenticated administrative actions| ADMIN
    ADMIN -->|F11 scoped audited operations| PG
    FETCH -->|F12 sanitized events| OBS
    WEB -->|F12 sanitized events| OBS
    ADMIN -->|F12 sanitized audit events| OBS
    PG -.->|F13 minimal approved preference and job access| ALERT
    ALERT -.->|F14 approved delivery - provider undecided| USER
    PG -->|F15 restricted backup| BACKUP
    PR -.->|F16 untrusted input reviewed without deploy secrets| RELEASE
    RELEASE -.->|F17 approved artifact and scoped deployment| WEB
    RELEASE -.->|F17 approved artifact and scoped deployment| FETCH
    FETCH -.->|Conditional scoped operations only| OPTIONAL
```

F8/F9 are logical steps within ingestion, not a new process or separate datastore decision. Every database arrow is an authorized connection from a private runtime, not direct public access. Backup restore must occur on an isolated approved target with real alerts and source activity disabled. Alert delivery is a separately scoped capability; it must not reuse ingestion permissions simply because both involve background work.

| Boundary | What crosses it | Required checks |
| --- | --- | --- |
| TB-01 Internet to public application, F1/F3/F4 | Queries, filters, identifiers, rendered data and planned sessions | Bounded validation, safe rendering, public-field projection, abuse controls; authentication/ownership/anti-forgery for personal actions |
| TB-02 Application to private data, F2/F5/F11 | Queries and state changes | Distinct restricted job-public/worker grants; authorized personal and admin capabilities; no database owner credentials in runtimes |
| TB-03 Worker to external source and resolver/proxy, F6/F7 | URLs, redirects, DNS results, credentials and responses | Per-source authorization, connection-time destination enforcement, TLS verification, bounded retries/downloads and explicit proxy behavior |
| TB-04 Raw source content to published corpus, F8/F9 | Parsed text, HTML, identifiers, dates, eligibility and links | Bounded non-executing parsing, validation, normalization, provenance, safe reconciliation and publication rules |
| TB-05 Owner to other owners and personal capability to ingestion, F4/F5/F13 | Personal identifiers, saves, searches and destinations | Server-side ownership checks, private caches/logs, least-privilege delivery access; no worker access to personal records |
| TB-06 Human/control plane to runtime, F10/F16/F17 | Privileged requests, code/configuration and credentials | Private strong authentication, review/approval, attributable audit, protected CI and deployment identity |
| TB-07 Runtime to logs/backups/recovery, F12/F15 | Operational evidence and copies of data | Redaction, retention, separate grants, protected storage and isolated tested recovery |

## Threat register

IDs are stable. Priority is a qualitative exposure judgment, not a measured likelihood or proof of safety. **Gate-critical** means the relevant exposure must not proceed without mitigations and evidence; **feature-gated** applies before introducing the named feature. The register is not an exhaustive security test suite.

| ID / priority | Concrete threat and impact | Required mitigation and requirement links | Expected verification |
| --- | --- | --- | --- |
| TM-001 / gate-critical I | A discovered or feed-provided URL targets an internal address, cloud metadata endpoint or credential-bearing service, exposing infrastructure through SSRF. | Source-scoped destinations, approved schemes/ports, rejection of local/private/reserved IPv4/IPv6 and metadata targets; independent egress isolation. SEC-006–SEC-009, SEC-027. | Exercise alternate IP encodings, IPv4-mapped IPv6, internal names and metadata paths; demonstrate denial at the actual outbound connection, not just URL parsing. |
| TM-002 / gate-critical I | An initially public URL redirects internally, DNS changes between validation and connection, one DNS answer is private, or a proxy resolves a different destination; a rebinding/redirect bypass defeats an allowlist. | Validate every redirect and resolved address; bound redirects; bind validation to connection behavior while preserving TLS hostname checks; enforce equivalent policy at any proxy and prohibit implicit proxy bypass. SEC-007–SEC-009. | Controlled redirect chains, mixed DNS answers and changed-resolution fixtures, including retry behavior and configured proxy paths. Review the resolver/connector that actually executes requests. |
| TM-003 / gate-critical I/P | A source stores script, event handlers, unsafe markup or crafted attributes in a title/description; a Django template, HTMX fragment or admin preview executes it. | Treat source/admin-visible content as untrusted; plain text or separately approved sanitization; contextual escaping and reviewed browser policy; no unsafe fragment insertion. SEC-012. | Stored and reflected payload fixtures in every public/detail/admin/HTMX rendering path; inspect output rather than assuming template defaults cover all sinks. |
| TM-004 / gate-critical I/P | A listing points to active schemes, an open redirect, a deceptive site or a URL with embedded credentials, causing client compromise or credential leakage. | Validate link schemes/attributes independently; no arbitrary server fetch on click; protect optional new-window navigation and clearly mark external destinations. Do not claim to certify employers. SEC-007, SEC-013. | Link/attribute payload tests, redirect tests if such an endpoint is later added, and confirmation that client link handling does not trigger background fetches. |
| TM-005 / gate-critical I/P | Search filters, source identifiers or diagnostic fields reach raw SQL, command execution, unsafe templates or logs. | Parameterized queries, explicit input contracts, bounded query forms, no shell interpolation and structured/redacted logging. SEC-014, SEC-017, SEC-024. | Injection fixtures across source/search/filter/sort paths and code review of raw-query/process/log sinks; authorization is tested independently. |
| TM-006 / gate-critical I | A compressed bomb, giant feed, recursive document, external entity, slow response or malformed archive consumes resources or fetches additional resources. | Bounded input/decompression/parser/workload budgets, external resource loading disabled, timeouts and cleanup; do not execute source scripts or archive contents. SEC-010, SEC-011, SEC-025, SEC-027. | Large/slow/nested/compressed fixtures with bounded termination; archive traversal/symlink tests only if archive support is approved; verify no unreviewed parser network path. |
| TM-007 / gate-critical I | A compromised source injects false jobs, misleading eligibility/salary or duplicate identifiers; a parser-format change silently corrupts publication. | Provenance, explicit validation/eligibility rules, quarantine, source-scoped updates and reviewed reconciliation; permission to fetch is not proof of accuracy. SEC-006, SEC-015, SEC-016. | Malformed/conflicting records and source-format changes; ensure invalid/unknown eligibility is excluded and cannot overwrite valid records outside source scope. |
| TM-008 / gate-critical I/O | Outage, throttling or a truncated response is treated as an empty authoritative feed; jobs are mass-expired, freshness is fabricated or retries overload the source. | Distinguish failure from confirmed disappearance, bounded backoff/concurrency, no false successful-run markers, safe publication and source pause/recovery. SEC-010, SEC-015, SEC-016, SEC-030. | Timeout/partial-feed/429/denial fixtures; verify no mass expiry, bounded retries, honest freshness and stop-on-revocation behavior. Exact expiry policy requires approval. |
| TM-009 / gate-critical I/O | A parser exploit or malicious dependency compromises a worker and reaches personal tables, admin, host sockets or deployment credentials. | Separate restricted worker identity, nonprivileged execution, minimal filesystem and egress, source-scoped secrets and no personal-data grants. SEC-002, SEC-009, SEC-022, SEC-025, SEC-027. | Actual worker-identity negative tests against personal/admin/control-plane resources and runtime mutation; isolation configuration review. Process separation alone is insufficient. |
| TM-010 / gate-critical P/A | Public application compromise or an overly broad database role alters job data, exposes raw payloads or gains worker/migration authority. | Public job reads through restricted fields/grants; distinct worker and migration roles; narrow future personal writes without job-write grants. SEC-001–SEC-003, SEC-027, SEC-028. | Database grants and exposed response review; deny job updates, raw payload access, privilege changes and schema changes using runtime credentials. |
| TM-011 / gate-critical P | Attackers issue high-cost searches, deep pagination, oversized bodies or concurrent requests, increasing latency/cost and causing denial of service. | Approved query/request budgets, concurrency and abuse limits, bounded pagination and predictable degradation; avoid exposing unrestricted bulk exports. SEC-014, SEC-017. | Measured abuse/load scenarios after implementation approval; review limit behavior behind actual proxies and shared-client networks. No capacity figures exist yet. |
| TM-012 / feature-gated A | An attacker guesses another user's saved-search/job ID, spoofs an owner ID or reuses a personalized cached response. | Authenticate, check ownership per operation, separate public and private response caching, prevent enumeration and protect state changes. SEC-004, SEC-020. | Two synthetic-user tests for every read/write/export/background operation, including HTMX and destination changes; cache-isolation and unauthenticated tests. |
| TM-013 / feature-gated A | Session theft, CSRF, recovery abuse or weak privileged authentication takes over an account or administrator. | Approved identity/session/recovery design; strong privileged authentication/MFA, session invalidation, safe cookie behavior, anti-forgery checks and abuse limits. SEC-004, SEC-005, SEC-017. | Session/recovery/revocation tests, forged state-changing requests, privileged access review and public admin denial. Provider and detailed session policy remain open. |
| TM-014 / feature-gated A | Alerts leak private search criteria/recipients, spam unverified destinations, continue after unsubscribe or expose personal data to ingestion workers. | Consent and destination verification, narrow alert capability, bounded retries/fan-out, redacted delivery records and independent worker denial of personal access. SEC-019–SEC-021, SEC-024. | Synthetic delivery/suppression tests, recipient isolation and changed-destination tests; verify unsubscribe and deletion propagation plus actual role restrictions. |
| TM-015 / gate-critical I/O; A expansion | Secrets or personal content enter logs, source URLs, fixtures, public issues, build artifacts or retained backups. | Data minimization, protected credential injection, scoped secrets, retention/deletion, scanning and sanitized evidence; revoke exposed secrets rather than merely deleting a file. SEC-018, SEC-019, SEC-022–SEC-024, SEC-029, SEC-030. | Redaction/leak fixtures and access/retention review; credential rotation exercise and isolated restore review. Do not publish private evidence while proving a control. |
| TM-016 / gate-critical before CI privilege/O | A dependency/action maintainer or untrusted PR alters code/workflow and steals deploy secrets or publishes malicious artifacts. | Reviewed/reproducible dependencies and immutable action references where applicable; no secrets for untrusted CI; minimum job token authority; protected release approval and scoped deployment. SEC-025, SEC-026, SEC-028. | Review dependency provenance, workflow triggers/token scope and artifact path; demonstrate untrusted change cannot access secrets or deploy without trusted review. |
| TM-017 / gate-critical I/O | An operator, compromised administrator or broad CI identity changes source policy, publishes unauthorized data or escalates privileges without traceability. | Private attributable administration, least privilege, separately authorized migration/deploy actions and audit; permission review cannot be bypassed by a start-source button. SEC-002, SEC-005, SEC-006, SEC-024, SEC-026, SEC-028. | Review role assignments and private routes, negative privilege tests and sanitized change/audit records; exceptions must be bounded and approved. |
| TM-018 / gate-critical O | Misconfiguration exposes database/admin/worker interfaces, disables TLS checks or debug protections, or makes backup storage public. | Explicit public/private inventory, reviewed production settings, protected transport/storage and private access rules; do not assume a private-looking hostname is isolated. SEC-001, SEC-005, SEC-023, SEC-028, SEC-029. | Review actual listeners/routes/storage policy from an untrusted vantage; invalid-certificate rejection and absence of debug/error data leakage. |
| TM-019 / gate-critical O; A expansion | Failed migration/restore loses jobs or personal data, resurrects deleted records, activates alerts unexpectedly or restores compromised credentials. | Authorized migrations, protected backups, approved recovery objectives, isolated restore, disabled external actions, deletion reconciliation and credential rotation. SEC-019, SEC-022, SEC-028–SEC-030. | Recorded restore/recovery exercise when implemented; integrity/deletion checks and no real deliveries/source requests; measured recovery outcomes without invented metrics. |
| TM-020 / gate-critical I | A discovered source, repository license or reachable endpoint is mistaken for permission to ingest/rehost; revoked permission is ignored. | Source-specific primary-reference review covering API/content/redistribution separately, deny activation when unclear, stop/removal process and minimum collection. SEC-006, SEC-010, SEC-018, SEC-019, SEC-030. | Reviewed dated approval record and tests that unapproved/paused sources cannot fetch or publish; revocation scenario without bypassing access restrictions. |

## Phased acceptance

- **D — design:** review these boundaries, requirement mappings, unresolved choices and owners before implementing each feature. Documentation approval is not source access or deployment approval.
- **I — ingestion:** resolve source permissions and numeric fetch/resource/retry budgets, then prove URL/DNS/redirect/proxy defenses, parser bounds, worker isolation, source-scoped writes and safe failure using controlled fixtures before external retrieval.
- **P — public:** prove the exposed route/data inventory, safe HTML/HTMX/link rendering, read-only public job privileges, input bounds, abuse behavior and private component denial before external reachability.
- **A — personal features:** approve identity/privacy/retention/delivery designs and prove ownership/cache/session/destination isolation before collecting personal data or enabling saved features/alerts. Ingestion workers retain no personal-data access.
- **O — operated environments:** review secrets, private access, deployment/CI privileges, backup/restore and incident response before operating the workload. This applies to private ingestion too, not only public launch.

No threat is closed by this document. Later evidence must name the relevant TM and SEC IDs, actual configuration/revision, environment and results. Missing or failing relevant controls block exposure under the [security exception rules](security-requirements.md#acceptance-gates-and-evidence). Use synthetic accounts/content and controlled adversarial endpoints; do not test against unauthorized systems.

## Residual risks and open decisions

- Public search necessarily exposes an approved public corpus that can be scraped or republished. Abuse controls can bound costs but cannot guarantee legitimate use or prevent all enumeration of published jobs.
- A source can be authorized yet inaccurate, compromised or fraudulent. Link safety checks cannot guarantee the future behavior of an external site. Provenance and freshness are informative, not certification.
- Correct SSRF protection depends on implementation details of DNS resolution, connectors, retries, redirects, proxies and hosting. The egress mechanism is open; no URL-only defense is accepted as sufficient.
- The modular monolith shares a codebase and may share a process across public and future personal capabilities. Process compromise can exceed end-user permissions even with restricted database grants. The exact personal/admin credential partition and isolation design need review before A and privileged administration.
- Isolation and quotas reduce, but do not eliminate, parser/dependency zero-days, infrastructure compromise and resource exhaustion. Version pins alone do not prove dependency integrity.
- Administrators and release maintainers retain consequential trust. Review and attributable audit reduce misuse but cannot eliminate insider risk, especially when one person holds multiple responsibilities.
- Exact schemas, publication/reconciliation rules, numeric limits, retention periods, backup deletion lag and recovery objectives remain undecided. No production-readiness conclusion is possible until selected and evidenced.
- Accounts/alerts add personal-data, recovery and third-party delivery risks not present in initial public search. Authentication provider, session policy, consent/delivery mechanism and alert capability placement are open; adding them requires a model review, not simply enabling endpoints.
- Legal/source permission interpretation can change. Accessible content is not presumed licensed for redistribution. Source-specific approval and withdrawal handling remain prerequisites.

Update this model when approving a source; adding identity, personal data, notifications, a queue or external search; changing runtime/network/CI boundaries; revising grants; or learning from an incident. Preserve IDs when revising threats so evidence and decisions remain traceable.
