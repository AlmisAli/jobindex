# jobindex

A planned multi-source job search engine and indexer for Canadian technology jobs: internships, new-graduate positions and experienced roles.

**Status: documentation, initial source evaluation and an approved posting identity split.** No runnable application, ingestion integration, database, public API or deployment exists. No job source is approved or enabled; detailed schema and runtime design remain proposed.

## Product direction

Discover approved sources; ingest, normalize and deduplicate postings; track changes and expiration; provide full-text search, structured filters, direct application links, source attribution and honest freshness indicators. Saved jobs, saved searches and alerts remain part of the full target scope, phased after core search.

Canadian eligibility requires an explicit Canadian location or remote eligibility that explicitly includes Canada. An unqualified worldwide statement qualifies absent contradictory restrictions. Ambiguous/conflicting eligibility is not published. Inclusion does not imply visa sponsorship or personal work authorization.

## Approved architecture

- Modular monolith with explicit module boundaries and isolated ingestion workers.
- Python and Django.
- PostgreSQL for authoritative data and initial full-text search.
- Django templates with selective HTMX.
- Public web/API separated from private storage, workers and administrative services, with least-privilege process identities.
- Separate grouped `Job` identity from source-scoped `SourcePosting` facts and provenance; initially one job per source posting, without automatic merging.

These are approved design choices, not implemented controls. Scheduling, source integrations, account identity, detailed schema, local runtime provisioning, hosting and numerical service targets are not yet selected.

## Documentation

| Document | Purpose |
| --- | --- |
| [Product requirements](docs/product-requirements.md) | Functional/non-functional requirements, scope and unresolved semantics |
| [Roadmap](docs/roadmap.md) | Feature dependencies, milestones and review gates |
| [Architecture](docs/architecture.md) | Components, flows, private boundaries and open decisions |
| [Posting data-model design](docs/data-model.md) | Accepted job/source identity split; proposed detailed fields, update semantics and synthetic-ingestion path; observed runtime prerequisites |
| [Architecture decisions](docs/adr/0001-architecture.md) | Approved ADRs; each links to the next |
| [Security requirements](docs/security-requirements.md) | Required controls and phased verification |
| [Threat model](docs/threat-model.md) | Assets, trust boundaries, threats and residual risks |
| [Access-control matrix](docs/access-control-matrix.md) | Planned least-privilege identities and permissions |
| [Testing strategy](docs/testing-strategy.md) | Behavioral verification and measurement methodology |
| [Source evaluation register](docs/source-evaluation-register.md) | Candidate status, source permissions and approval gates |
| [Initial API and permission evaluation](docs/sources/initial-api-evaluation.md) | Greenhouse, Lever, Ashby and Adzuna evidence, restrictions and conditional recommendation |
| [Development workflow](docs/development-workflow.md) | Issues, branches, approval rules, PRs and AI disclosure |

The posting schema and synthetic-ingestion path are documented as proposals for review, not implemented features. API contracts, executable setup and deployment instructions require their own approved designs. There are no setup commands or test results for an application that does not yet exist.

## Development and review

Work proceeds incrementally: feature issue, requirements and security criteria, design approval, feature branch, implementation, real verification and documentation. Main stays stable. The owner has granted standing authorization for local commits without per-commit review; pushes, merges and deployment still need separate approval. Unresolved architectural decisions remain with the owner. No artificial contribution history or fabricated metrics.

The repository is intended to be public. Do not add secrets, personal information or unauthorized datasets. No project license has been selected in this documentation feature; public visibility alone is not a reuse license. Source-data permissions are evaluated separately from the software license.

## AI assistance

The documentation foundation, initial source evaluation and data-model proposal were prepared with an AI coding assistant, including delegated documentation drafting and read-only research for earlier features. The coordinating assistant reviewed delegated findings and drafted the schema proposal; that is not human approval or source authorization. The user retains final authority over architecture, features and deployment, with standing authorization for verified local commits. Review status belongs in the associated feature/PR.

No source authorization, runtime security assessment, production-readiness claim or performance benchmark is implied by AI-generated documentation.
