# Development roadmap

Status: proposed sequencing under the approved architecture. Requirements/source research, identity/runtime decisions, synthetic persistence/private run status/search, a local-only synthetic browser with location/work-model/seniority filters, evidence-based classification/internal publication assessment and private permission-filtered projection are implemented/documented. Live-source authorization, actual public delivery and later milestones remain gated. Completing one feature does not authorize the next.

## Dependency map

```mermaid
flowchart TD
    M0[M0 Requirements and security baseline] --> M1[M1 Authorized ingestion vertical slice]
    M1 --> M2[M2 Reliable posting lifecycle]
    M2 --> M3[M3 Public search]
    M1 --> E[Source permission evaluation]
    E --> M4[M4 Expansion and discovery]
    M3 --> M4
    M3 --> M5[M5 Personal features]
    M3 --> M6[M6 Public deployment readiness]
    M4 -. If included in deployment .-> M6
    M5 -. If included in deployment .-> M6
```

M6 is not permission to postpone security or operations. Logging, least privilege, isolation and verification start at the first relevant feature. A public release of M3 must satisfy M6 controls for its deployed surface; M4 and M5 are not prerequisites for releasing search alone.

## M0 — Requirements and security baseline

Features:
1. Document product requirements, full scope and proposed release boundaries.
2. Record approved architecture decisions and component boundaries.
3. Establish security requirements, threat model and access matrix before implementation.
4. Define source-evaluation and feature-development gates, testing and AI-disclosure practices.

Acceptance: every requested capability is traceable; unresolved decisions are visible; no source approval or implemented control is claimed without evidence. Documentation links and coverage checked. User reviews this feature before any implementation begins.

## M1 — First authorized ingestion path

Depends on M0 and a completed permission review for a specific source/employer scope before live integration. Source-neutral schema design and original synthetic-data planning may precede that permission; they do not satisfy or bypass it.

Features in proposed order:
1. Evaluate candidate sources and obtain verifiable authorization/access conditions; select one.
2. Design unified schema, source registry, eligibility and provenance. [ADR 0006](adr/0006-posting-identity.md) defines job/source identity; [ADR 0008](adr/0008-synthetic-posting-ingestion.md) and the [data-model contract](data-model.md) record the implemented synthetic-only relational schema.
3. Establish minimum secure runtime and appropriate checks. The [host-Django/container-PostgreSQL environment](local-development.md), posting migrations, distinct fixture-ingestion credentials and PostgreSQL regressions are implemented. CI and live-source worker isolation remain unselected/unimplemented.
4. Implement one adapter and shared validation/normalization path under outbound restrictions.
5. Persist repeatable ingestion results and expose private operational status. The synthetic-only subset now has a [bounded read-only status CLI](data-model.md#private-operational-status); live-source status and operated health/lag reporting remain gated.

The separately approved network-free synthetic slice verifies persistence, replay, semantic updates, malformed input, per-record rollback and checkpoint recovery, including actual process death. [ADR 0009](adr/0009-classification-publication-policy.md) adds the owner's technical-plus-adjacent scope, explicit seniority and per-operation eligibility assessment. Synthetic records remain private; fictional policy metadata is not source approval. These features cannot complete the authorized-source M1 gate; no adapter/outbound policy or public delivery is implemented.

Acceptance: a permitted ingestion run reaches PostgreSQL; rerunning the same data is stable; malformed/untrusted data and source failure scenarios are exercised. Required attribution and time evidence retained. No public exposure yet. Source/crawler security requirements pass before live requests.

## M2 — Reliable posting lifecycle

Depends on M1. Scheduling and retry design is not yet selected.

Features:
1. Scheduled, bounded concurrent work with safe overlap/retry behavior.
2. Incremental updates and source-aware expiry handling.
3. Cross-source duplicate policy and implementation, using permitted representative data.
4. Index update consistency and operational health/lag reporting.

Acceptance: repeated, overlapping and interrupted work preserves state; outage/partial fetch is not mistaken for removal. Duplicates retain provenance and distinct jobs are protected from false merges. Measure ingestion throughput, freshness and deduplication errors with a documented evaluation set. A second authorized source is required to verify actual cross-source ingestion behavior; controlled permitted fixtures can supplement, not replace, that evidence.

## M3 — Public search

Depends on M2 and a reviewed public data contract.

The source-independent [internal projection](data-model.md#internal-permission-filtered-projection) now materializes explicit permitted fields and attribution from one coherent snapshot. It does not complete M3 or approve a public schema/route, ranking/filter policy, delivery-time authorization/removal protocol or renderer. These still require the lifecycle/source gates and reviewed public contract.

The separately approved [private synthetic-search CLI](data-model.md#private-synthetic-full-text-search) exercises PostgreSQL title/employer/description matching, weighted ordering and current persisted eligibility facts using original data only. It adds no public route, live corpus, search index or production relevance/performance claim and does not complete or reorder the M1/M2/M3 acceptance gates.

The separate [local-only synthetic browser](data-model.md#local-only-synthetic-browser-read-model) now combines text search with [location, work-model and exact seniority filters](data-model.md#synthetic-browser-filter-semantics), including same-office correlation and explicit unknowns. This selected original-data feature is implemented with a view-only identity; it does not approve public filters, salary semantics, a live corpus, pagination or the remaining M3 scope.

Features:
1. PostgreSQL full-text search and reviewed relevance examples.
2. Location/salary/seniority/work-model filter semantics and queries.
3. Django search/detail pages, selective HTMX, direct application links, attribution and freshness labels.
4. Bounded public search API reusing publication rules and search logic.
5. Public abuse prevention, rendering/content controls and actual browser/API verification.

Acceptance: real indexed data is searchable; eligibility exclusions hold across UI/API; filters, pagination and ranking meet agreed examples. Keyboard/no-JavaScript core flows work. Measure query latency on a documented workload; agree thresholds before approval. Public deployment additionally requires applicable M6 gates.

## M4 — Source expansion and automated discovery

Depends on the shared M1 adapter contract, M3 review and permission evidence for every added scope.

Features:
1. Integrate further approved sources without changing pipeline core behavior.
2. Add permitted employer/source discovery into a candidate registry.
3. Require approval before candidates become fetchable sources.
4. Handle revoked permissions, stale reviews and attribution/retention obligations.

Acceptance: discovery cannot become an unrestricted crawler; candidate URLs cannot bypass outbound controls; revoked sources stop ingestion and trigger the appropriate data policy. Measure coverage with a declared denominator and known sampling limits.

## M5 — Accounts, saved data and alerts

Depends on M3 and approved identity, privacy and notification designs.

Features:
1. Authentication, authorization, account lifecycle and retention/deletion controls.
2. Saved jobs and searches with per-user access restrictions.
3. New-job matching, delivery preferences, deduplicated notifications and unsubscribe.

Acceptance: cross-user access fails; saved state persists correctly; retries do not duplicate alerts; unsubscribe/deletion stops future delivery including pending work. Personal data stays out of crawler access and unnecessary logs. Exercise actual chosen notification integration with permitted test accounts.

## M6 — Public deployment and operations

Depends on features included in the intended release, not necessarily all later product milestones.

Features:
1. Choose hosting, environments, cost/availability targets and managed-secret approach.
2. Containerization if justified by the deployment design; private networking and process identities.
3. Secure CI/CD, deployment approval, migrations and release/rollback procedures.
4. Backups and restoration, structured logs, alerting, private monitoring and operational runbooks.
5. Capacity/security checks against the actual deployment.

Acceptance: exercise deployed web/API and private-boundary negative checks; restore a backup; validate incident/rollback procedures and actual secrets handling. Record measured costs/capacity and remaining limitations. No production-ready claim based on documentation alone.

## Documentation schedule

- M0: README, requirements, roadmap, architecture diagram, ADRs, security requirements, threat model, access matrix, testing strategy, source register and workflow.
- M1: database schema and source-specific integration documentation when approved; local development instructions once runnable.
- M3: versioned API contract and user-facing search/filter semantics.
- M5: account/alert privacy and access-model updates.
- M6: concrete deployment/restore/incident guide and operational diagrams.

Update existing documents as decisions change. Supersede ADRs explicitly rather than silently rewriting decision history. Use a changelog when releases or user-visible behavior exist; the workflow requires documentation/changelog updates appropriate to each feature.

## Review and execution boundaries

The user retains authority over architecture, material feature scope, PR merging and deployment. Establish each feature's issue/brief, dependencies, acceptance/security criteria and applicable authorization before implementation. After implementation: smoke proof, relevant tests, measured evidence, limitations, documentation and review. Verified local commits and feature-branch pushes/PRs for approved work are authorized; do not push to `main`, merge or deploy under that grant. Unresolved architecture/scope decisions still return to the owner. See the [current workflow](development-workflow.md#standing-authorization-for-local-commits).
