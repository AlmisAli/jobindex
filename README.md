# jobindex

A planned multi-source job search engine and indexer for Canadian technology jobs: internships, new-graduate positions and experienced roles.

**Status: runnable local Django/PostgreSQL readiness, with documented requirements and source research.** The host virtual environment and loopback-only Docker database are implemented and smoke-verified. Posting models, ingestion, search, accounts and deployment are not implemented. No job source is approved or enabled.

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
- Local development: host Python virtual environment and containerized PostgreSQL; no application image selected.

The local runtime implements a limited subset of these choices, not the complete target architecture or production safeguards. Scheduling, source integrations, account identity, detailed posting schema, hosting and numerical service targets remain open.

## Documentation

| Document | Purpose |
| --- | --- |
| [Product requirements](docs/product-requirements.md) | Functional/non-functional requirements, scope and unresolved semantics |
| [Roadmap](docs/roadmap.md) | Feature dependencies, milestones and review gates |
| [Architecture](docs/architecture.md) | Components, flows, private boundaries and open decisions |
| [Local development](docs/local-development.md) | Executable Windows setup, credentials, database roles, readiness endpoint, dependency maintenance and actual verification evidence |
| [Posting data-model design](docs/data-model.md) | Accepted job/source identity split; proposed detailed fields, update semantics and synthetic-ingestion path; observed runtime prerequisites |
| [Architecture decisions](docs/adr/0001-architecture.md) | Approved ADRs; each links to the next |
| [Security requirements](docs/security-requirements.md) | Required controls and phased verification |
| [Threat model](docs/threat-model.md) | Assets, trust boundaries, threats and residual risks |
| [Access-control matrix](docs/access-control-matrix.md) | Planned least-privilege identities and permissions |
| [Testing strategy](docs/testing-strategy.md) | Behavioral verification and measurement methodology |
| [Source evaluation register](docs/source-evaluation-register.md) | Candidate status, source permissions and approval gates |
| [Initial API and permission evaluation](docs/sources/initial-api-evaluation.md) | Greenhouse, Lever, Ashby and Adzuna evidence, restrictions and conditional recommendation |
| [Development workflow](docs/development-workflow.md) | Issues, branches, approval rules, PRs and AI disclosure |

Start with [local development instructions](docs/local-development.md) to run `GET /health/ready/` against PostgreSQL. The posting schema and synthetic-ingestion path remain proposals, not implemented features. Public search/API contracts and deployment require their own approved designs.

## Development and review

Work proceeds incrementally: feature issue, requirements and security criteria, design approval, feature branch, implementation, real verification and documentation. Main stays stable. The owner has granted standing authorization for local commits without per-commit review; pushes, merges and deployment still need separate approval. Unresolved architectural decisions remain with the owner. No artificial contribution history or fabricated metrics.

The repository is intended to be public. Do not add secrets, personal information or unauthorized datasets. No project software license has been selected; public visibility alone is not a reuse license. Source-data permissions are evaluated separately.

## AI assistance

Documentation, source research, the schema proposal and the local runtime were prepared with an AI coding assistant. Earlier features included delegated drafting/read-only research; the coordinating assistant implemented and exercised this runtime directly. AI review and passing checks are not human feature acceptance or source authorization. The user retains final authority over architecture, features and deployment, with standing authorization for verified local commits. Review status belongs in the associated feature/PR.

The local instructions identify the exercised controls and their limits. No live-source authorization, full security assessment, production-readiness claim or indexer performance benchmark is implied.
