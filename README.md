# jobindex

A planned multi-source job search engine and indexer for Canadian technology jobs: internships, new-graduate positions and experienced roles.

**Status: local PostgreSQL persistence, network-free synthetic ingestion, private read-only run status/search, role/seniority classification and a local-only synthetic browser with location, work-model and seniority filters are implemented.** The browser uses a separate view-only database identity; fictional jobs are never presented as real vacancies. Internal publication eligibility and permission-filtered JSON projection remain live-only and deny synthetic publication. Live adapters, public search, accounts and deployment are not implemented. No live source is approved or enabled.

## Product direction

Discover approved sources; ingest, normalize and deduplicate postings; track changes and expiration; provide full-text search, structured filters, direct application links, source attribution and honest freshness indicators. Saved jobs, saved searches and alerts remain part of the full target scope, phased after core search.

Canadian eligibility requires an explicit Canadian location or remote eligibility that explicitly includes Canada. An unqualified worldwide statement qualifies absent contradictory restrictions. Ambiguous/conflicting eligibility is not published. Inclusion does not imply visa sponsorship or personal work authorization.

The owner selected technical roles **plus adjacent product, UX/UI/design/research, technical program management and technical writing roles, at any employer**. Employer industry alone never includes a generic corporate role. Ambiguous roles and conflicting career levels remain unknown; see the [classification/publication contract](docs/data-model.md#eligibility-and-publication-boundary).

## Approved architecture

- Modular monolith with explicit module boundaries and isolated ingestion workers.
- Python and Django.
- PostgreSQL for authoritative data and initial full-text search.
- Django templates with selective HTMX.
- Public web/API separated from private storage, workers and administrative services, with least-privilege process identities.
- Separate grouped `Job` identity from source-scoped `SourcePosting` facts and provenance; initially one job per source posting, without automatic merging.
- Local development: host Python virtual environment and containerized PostgreSQL; no application image selected.

This implements a limited local subset, not the complete architecture or production safeguards. Live-source permissions and worker isolation, real-source classification quality, reviewed public contracts/rendering/delivery/search, scheduling, accounts, hosting and numerical service targets remain open.

## Documentation

| Document | Purpose |
| --- | --- |
| [Product requirements](docs/product-requirements.md) | Functional/non-functional requirements, scope and unresolved semantics |
| [Roadmap](docs/roadmap.md) | Feature dependencies, milestones and review gates |
| [Architecture](docs/architecture.md) | Components, flows, private boundaries and open decisions |
| [Local development](docs/local-development.md) | Executable Windows setup, credentials, database roles, readiness endpoint, dependency maintenance and actual verification evidence |
| [Posting data-model contract](docs/data-model.md) | Implemented relational facts, identity/update/recovery semantics, fixture contract and remaining live/public gates |
| [Architecture decisions](docs/adr/0001-architecture.md) | Approved ADRs; each links to the next |
| [Security requirements](docs/security-requirements.md) | Required controls and phased verification |
| [Threat model](docs/threat-model.md) | Assets, trust boundaries, threats and residual risks |
| [Access-control matrix](docs/access-control-matrix.md) | Planned least-privilege identities and permissions |
| [Testing strategy](docs/testing-strategy.md) | Behavioral verification and measurement methodology |
| [Source evaluation register](docs/source-evaluation-register.md) | Candidate status, source permissions and approval gates |
| [Source API and permission evaluation](docs/sources/initial-api-evaluation.md) | Nine platforms' access restrictions, partner routes, dataset-specific licence evidence and conditional recommendation |
| [Development workflow](docs/development-workflow.md) | Issues, branches, approval rules, PRs and AI disclosure |

Start with [local development](docs/local-development.md) for protected migrations, capability-specific commands and `GET /health/ready/`. Then run the [original synthetic fixtures](docs/data-model.md#implemented-synthetic-ingestion-path), inspect their [committed run status](docs/local-development.md#inspect-committed-synthetic-run-status), [search them privately](docs/local-development.md#search-original-synthetic-postings-privately) or [open the separate local browser](docs/local-development.md#browse-the-original-synthetic-postings-locally). The normal runtime remains readiness-only. The [internal projection contract](docs/data-model.md#internal-permission-filtered-projection) is not permission to publish synthetic data or bypass delivery-time checks. Public search/API contracts and deployment need separate approved designs.

## Development and review

Work proceeds incrementally: feature issue/brief, requirements and security criteria, design approval, feature branch, implementation, real verification and documentation. The owner authorized verified local commits and feature-branch pushes/PRs for approved work; **the owner merges PRs**. Do not push directly to `main`, merge or deploy under that grant. Unresolved architecture and material scope decisions remain with the owner. No artificial contribution history or fabricated metrics.

The repository is intended to be public. Do not add secrets, personal information or unauthorized datasets. No project software license has been selected; public visibility alone is not a reuse license. Source-data permissions are evaluated separately.

## AI assistance

Documentation, research and implementation were prepared with AI coding assistance. Delegated agents authored schema, ingestion, classification/publication-policy, browser presentation/shared-search/filtering and database-boundary regression slices; the coordinating assistant integrated them, reviewed boundary errors and exercised actual PostgreSQL, CLI, browser, process-interruption, privilege, policy and HTTP scenarios. AI review and passing checks are not human feature acceptance or source authorization. The owner retains final authority and PR merging; review status belongs in the associated feature/PR.

The local instructions identify the exercised controls and their limits. No live-source authorization, full security assessment, production-readiness claim or indexer performance benchmark is implied.
