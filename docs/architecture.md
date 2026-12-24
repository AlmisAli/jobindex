# Architecture baseline

Status: approved target direction, with a limited local Django/PostgreSQL runtime implemented and verified as described in [local development](local-development.md). The complete indexer and deployment do not exist. Modules/flows below remain a target design, not an accepted detailed posting schema, public search contract or hosting selection.

## Approved decisions

| ADR | Decision |
| --- | --- |
| [0001](adr/0001-architecture.md) | Modular monolith in one repository; isolated ingestion workers |
| [0002](adr/0002-backend.md) | Python and Django |
| [0003](adr/0003-storage-and-search.md) | PostgreSQL authoritative storage and initial full-text search |
| [0004](adr/0004-frontend.md) | Django templates, selective HTMX |
| [0005](adr/0005-canadian-eligibility.md) | Evidence-based Canadian eligibility |
| [0006](adr/0006-posting-identity.md) | Separate grouped job identity from source-scoped posting identity; initially singleton groups |
| [0007](adr/0007-local-development-runtime.md) | Local Django in a host virtual environment; loopback-only PostgreSQL container and separate database identities |

## Components and flows

```mermaid
flowchart LR
    U[Public browser or API client] --> W[Public Django web and search API]
    W -->|Restricted data access| DB[(Private PostgreSQL)]
    O[Authorized operator] --> A[Private administration]
    A -->|Administrative scope| DB
    S[Approved external sources] -->|Untrusted posting responses| I[Isolated ingestion workers]
    I -->|Job and provenance writes| DB
    I -->|Bounded authorized requests| S
    T[Private scheduling mechanism - undecided] --> I
```

The diagram describes allowed application flows, not unrestricted network reachability. Public ingress reaches only the web/API. Database connections originate from authorized private services with scoped identities. Scheduling is a required capability, but a queue/broker or particular scheduler is not approved. Separate full-text infrastructure is not part of the initial design.

## Logical modules

| Responsibility | Boundary |
| --- | --- |
| Source registry and discovery | Store candidate/approved sources and permission evidence; discovery cannot authorize its own candidates |
| Source adapters | Fetch/parse authorized source-specific data through shared outbound policy; do not redefine global publication rules |
| Ingestion and normalization | Validate, normalize, classify eligibility, preserve evidence and orchestrate stable writes |
| Posting lifecycle and deduplication | Own identity, provenance, updates and expiry under reviewed policies |
| Search and public presentation | Query publishable records and expose safe public fields; web and API reuse logic without internal HTTP round trips |
| Accounts and saved data, later | Own personal saved state with per-user authorization; not visible to ingestion workers |
| Alerts, later | Match saved searches and deliver authorized notifications; do not grant crawling workers access to personal data |
| Private operations | Inspect failures, freshness and approvals under restricted administrative access |

These are responsibility boundaries, not a required Python package tree or justification for generic framework layers. Keep domain logic reusable where web/API/workers genuinely share it. Do not introduce service interfaces merely to simulate microservices.

## Runtime and privilege separation

- Public web requests never execute ingestion inline. Workers can be scheduled/scaled independently.
- A shared repository does not imply shared credentials, unrestricted network access or one container/process.
- PostgreSQL remains private. Public search reads only approved public job data; future account-related writes need separately scoped permissions.
- Workers can read/write the job/source data they need but cannot access user saved searches, account secrets or notification destinations.
- Administrative access is private and separately authorized; Django admin is not automatically mounted on the public site.
- Outbound requests use approved destinations and enforce SSRF protections. Normal public search/detail rendering does not fetch arbitrary source URLs supplied by a user.
- Application links are direct navigation links, not a general server-side fetch or redirect service.
- No process receives a database superuser or migration identity for routine runtime work.

Detailed requirements and future identity scopes are in the [security baseline](security-requirements.md), [threat model](threat-model.md) and [access matrix](access-control-matrix.md).

## Data boundaries and consistency

PostgreSQL is authoritative for postings and their provenance. Its initial full-text search avoids a second datastore and its asynchronous synchronization pipeline. How search documents/indexes are maintained transactionally must be settled with schema implementation and verified under updates, not assumed merely from choosing PostgreSQL.

The unified representation must distinguish source identities from canonical/grouped identity, multiple source locations, source publication/update timestamps from observation timestamps, and explicit facts from derived classifications. These are semantic requirements, not final table definitions. Schema, duplicate matching, removal evidence and retention are still open.

Untrusted source descriptions are data, never templates, executable markup or database query fragments. Unknown salary, location and seniority remain unknown. Canadian eligibility follows ADR 0005 in ingestion and every public read path.

The owner accepted separate grouped job/source identities in [ADR 0006](adr/0006-posting-identity.md). The [data-model document](data-model.md) retains proposed detailed fields, provenance, update and synthetic-ingestion semantics for review. Those details are not an accepted complete schema, implemented worker or source approval; the identity decision does not waive the remaining design gates.

## Deliberately open decisions

- Posting/worker module structure and dependencies; operated-environment versions/builds. Local runtime versions and dependency locks are documented in ADR 0007 and the local instructions.
- First authorized source, access method and source-specific limits.
- Scheduling, work dispatch, concurrency coordination and retry/expiry policies.
- Detailed posting schema, publication/ingestion database grants beyond the local roles, duplicate matching and search ranking/filter contracts.
- Identity/authentication, alert provider and personal-data retention.
- Hosting, private administrative access mechanism, CI/CD implementation, secret storage and backups.
- Numeric latency, freshness, availability, throughput and cost budgets.

Select these one at a time when the next feature needs them; record material decisions in ADRs. Do not treat open items as implementation placeholders to be filled autonomously.

## Evolution triggers

Consider a dedicated search service only if representative relevance, typo tolerance, latency or capacity requirements cannot be met acceptably with PostgreSQL. Consider service extraction only for demonstrated independent scaling, ownership, deployment or isolation requirements. Both require measurements, alternatives, migration consequences and user approval; neither is a promised follow-up.
