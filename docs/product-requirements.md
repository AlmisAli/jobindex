# Product requirements

Status: the locally runnable product implements ingestion/lifecycle, source-bound isolation, public search/detail/API with salary filters and pagination, permission-gated discovery, accounts/saved state/alerts and Docker/TLS/recovery operations. The component redesign adds self-hosted Tailwind/Flowbite/HTMX/Lucide and an isolated fictional visual workspace. A reviewed Jobicy public-API scope supplies real local jobs; 121 employer boards remain candidates, not integrations. **No production service is deployed and no real email was sent.** [Coverage and remaining acceptance](roadmap.md) distinguish bounded implementation evidence from launch gates; the full requirements below remain in scope.

## Purpose and users

Build a publicly deployable search engine and continuously maintained index of authorized Canadian technology job postings. Serve internship, new-graduate and experienced candidates. Demonstrate software engineering, systems design, data engineering, security, DevOps and full-stack skills through verifiable work, not invented coverage or performance claims.

Expansion beyond Canadian-eligible technical and selected adjacent occupations is a future capability, not part of this initial delivery. Employer industry is not an inclusion filter: qualifying roles may be at banks, hospitals, governments or other employers. The full target below is retained; phasing does not silently remove features.

## Approved baseline

- [Modular monolith and isolated ingestion workers](adr/0001-architecture.md).
- [Python and Django](adr/0002-backend.md).
- [PostgreSQL and its full-text search](adr/0003-storage-and-search.md).
- [Django templates with progressive enhancement](adr/0004-frontend.md); the implemented redesign uses local native JavaScript rather than adding the originally considered HTMX dependency.
- [Explicit Canadian eligibility](adr/0005-canadian-eligibility.md).
- [Separate job and source posting identity](adr/0006-posting-identity.md), initially singleton groups without automatic merging.
- [Host virtualenv and local containerized PostgreSQL](adr/0007-local-development-runtime.md).
- [Relational posting facts and checkpointed original synthetic ingestion](adr/0008-synthetic-posting-ingestion.md); implemented locally, not a completed authorized live-source integration.
- [Evidence-based role/seniority classification and internal publication eligibility](adr/0009-classification-publication-policy.md); the owner selected technical plus adjacent roles at any employer. Original-data verification does not approve live sources or public delivery.
- Consolidated product implementation with self-hosted Docker, PostgreSQL-backed scheduling/outbox, Django accounts, conservative exact operator grouping, Mailpit local capture and provider-independent Resend HTTPS delivery. See [architecture](architecture.md) and [executable verification](local-development.md#integration-verification-evidence).

## Functional requirements

| ID | Requirement | Acceptance criterion | Proposed milestone |
| --- | --- | --- | --- |
| FR-01 | Authorized source registry and modular adapters | Every active source has reviewed access, storage, republication and attribution conditions; a new adapter uses the shared pipeline without source-specific changes in its core | M1, expanded M4 |
| FR-02 | Unified posting representation | Preserve source identity, original location evidence, employer, title, description, application link, provenance and observed lifecycle times; optional absent facts stay unknown | M1 |
| FR-03 | Canadian eligibility | Apply the approved rule; unknown/conflicting eligibility is not published; location eligibility does not imply work authorization or sponsorship | M1 |
| FR-04 | Normalization and classification | Represent locations, work model, seniority and salary without inventing source facts; retain evidence and distinguish inferred classification from explicit source fields | M1, refined M2 |
| FR-05 | Repeatable ingestion | Repeating the same source snapshot does not multiply postings; invalid records and failures are observable without corrupting valid records | M1 |
| FR-06 | Scheduled, concurrent ingestion | Bounded work respects source permissions and limits; overlapping or retried work preserves ingestion invariants | M2 |
| FR-07 | Incremental updates and expiration | Changed records update; genuine removal/expiry is handled under a reviewed policy; fetch failures, partial pages and rate limiting do not falsely expire jobs | M2 |
| FR-08 | Cross-source duplicate detection | Equivalent postings are grouped under an evaluated policy while preserving source-specific evidence and links; distinct roles are not silently merged | M2 |
| FR-09 | Full-text search and relevance | Search title/employer/description with a reviewed ranking policy; representative relevance examples and query latency are measured | M3 |
| FR-10 | Search filters | Support location, salary, seniority and work model with documented unknown-value, multi-location and combination semantics | M3 |
| FR-11 | Public job experience | Provide accessible search and detail pages, direct application links, required attribution and honest freshness labels; no source content executes as active code | M3 |
| FR-12 | Automated source discovery | Discover candidates through permitted mechanisms; discovery does not authorize ingestion or arbitrary outbound fetching | M4 |
| FR-13 | Additional source coverage | Add approved adapters with the same lifecycle, attribution, permission and security gates as the first source | M4 |
| FR-14 | Saved jobs and searches | Authenticated users can manage only their own saved data under an approved retention/deletion policy | M5 |
| FR-15 | New-job alerts | Authorized subscriptions produce relevant new-job notifications without duplicate sends under retries; unsubscribe and account deletion stop future sends | M5 |
| FR-16 | Administrative monitoring | Authorized private operators can inspect source health, job failures, indexing lag and permission status without exposing secrets or user data | Begins M1; extended M6 |
| FR-17 | Public search API | Expose bounded search/detail results with the same publication eligibility and field restrictions as the website; no ingestion or administration through public search endpoints | M3 |

## Eligibility examples

| Source evidence | Initial result |
| --- | --- |
| Toronto office; hybrid | Include Canadian location |
| Remote within Canada | Include |
| Remote worldwide with no contradictory restriction | Include |
| Remote US only | Exclude |
| Remote, with no eligible geography specified | Unknown; do not publish |
| Canada location plus contradictory US-only requirement | Unknown; do not publish pending clarification |
| Toronto and New York locations for one role | Include Canadian opportunity; preserve both source locations without implying New York is Canadian |
| Canada-based role requiring existing Canadian work authorization | Include; preserve authorization condition; do not imply sponsorship |

The owner selected **technical plus adjacent roles at any employer**: technical software/data/AI/infrastructure/security/hardware/embedded/IT/QA plus product management, UX/UI/product design/research, technical program management and technical writing. Generic sales/HR/finance/marketing roles are not included merely because an employer is a technology company. Explicit domain evidence is required for ambiguous engineering/security/QA/design titles; unresolved titles remain unknown.

The [implemented evidence-only policy](data-model.md#eligibility-and-publication-boundary) preserves source statements, normalizes only explicit seniority and leaves conflicts unknown. It is verified on original local examples, not validated for real-source precision/recall. Approved real-source examples and provider-specific wording/evidence interpretation remain required before live use/publication; general worldwide free-text interpretation remains open.

## Non-functional requirements

| ID | Requirement | Acceptance evidence |
| --- | --- | --- |
| NFR-01 | Private storage, workers and administrative services; least-privilege service access | Negative access tests and deployment network/credential review before exposure |
| NFR-02 | Treat source content and outbound targets as untrusted | SSRF, injection, unsafe content and resource-limit scenarios in the security baseline pass before ingestion/public rendering |
| NFR-03 | Recoverable ingestion and operations | Failure/retry/overlap scenarios preserve state; backup restoration exercised before production |
| NFR-04 | Observable, accurate state | Distinguish fetched, observed, source-published and changed times; expose failures and stale data rather than labeling them fresh |
| NFR-05 | Measurable performance and quality | Agree representative workloads and numeric budgets before the relevant acceptance gate; publish measured methodology and results, including limitations |
| NFR-06 | Minimize personal data | Define purposes, access, retention and deletion before accounts/alerts; avoid sensitive content in logs or fixtures |
| NFR-07 | Usable public surface | Review keyboard navigation, labels, result announcements, error states and no-JavaScript core search during actual browser verification |
| NFR-08 | Maintainable, auditable delivery | Feature issues, approved ADRs, meaningful commits, review gates and honest AI disclosure; no unapproved commits/pushes/merges |
| NFR-09 | Controlled costs and capacity | Bound concurrency/downloads/public requests, measure resource use and select hosting only after cost and availability requirements are agreed |

No numeric service-level objective or operating-cost budget has been approved. These must be selected before judging performance or production readiness, not retroactively fitted to measurements.

## Scope boundaries

The public release still needs at least one exact authorized source and the applicable M6 operated-environment controls. Discovery, personal features and alerts are implemented in this integration rather than omitted as later work; their live acceptance remains gated by rights, privacy, provider and deployment evidence. No feature implementation authorizes a real source or production activation.

Not initially proposed: hosted job applications/resumes, employer billing, applicant tracking, paid placement, bypassing access restrictions, unrestricted web crawling or importing entire unauthorized datasets. Adding these requires a new product decision.

## Open decisions and feature gates

- Validate the evidence-only role/level policy, adapter interpretation, exact grouping and relevance with permitted real-source examples. Filter/unknown/salary/pagination semantics are now documented in the [integrated contract](data-model.md#public-search-filter-and-api-contract).
- Choose the first source only after its [evaluation](source-evaluation-register.md); no candidate is pre-authorized.
- Select the actual host/domain, protected secrets and backup/terminal-audit retention; validate firewall/egress, incident access and recovery operations there.
- Configure and verify the production Resend sender/domain and perform authorized real delivery/bounce/suppression tests before enabling real alerts.
- Set measurable relevance, freshness, throughput, latency, availability, retention and cost targets before the associated acceptance.

Each feature needs its own issue, approved design, security criteria, behavioral verification and user review. See [roadmap](roadmap.md), [testing strategy](testing-strategy.md) and [development workflow](development-workflow.md).
