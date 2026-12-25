# ADR 0002: Python and Django backend

Status: accepted by the user during planning. Implementation status: local Django readiness, posting models/migrations and a separate synthetic-ingestion CLI implemented. Live adapters, search, accounts and administration remain unimplemented. See [local development](../local-development.md) and [ADR 0008](0008-synthetic-posting-ingestion.md).

## Problem

The backend must support ingestion workflows, structured relational data, public search/API behavior, eventual accounts and private administration. Framework selection should reduce assembly work without hiding security or worker boundaries.

## Alternatives

1. **Python and Django:** integrated ORM, migrations, authentication primitives and administration; Python ecosystem supports ingestion/data processing. More framework conventions; API and background execution details still require selection.
2. **Python and FastAPI:** API-focused and convenient for typed validation/asynchronous I/O. Persistence, authentication and administration require additional assembly and conventions.
3. **TypeScript and NestJS:** structured modules and potential language reuse with a TypeScript frontend. Less direct Python data-processing reuse and additional administrative-tooling work.

## Decision and reasoning

Choose Python and Django. The project's combination of relational records, lifecycle operations, future accounts and administration benefits from an established integrated framework. Separate workers use the relevant domain logic; web requests do not run ingestion inline.

Django authentication/admin being available does not settle account flows, authentication policy or private administrative access. No Django REST framework, task runner, dependency version or identity provider is selected here.

## Consequences

- Use Django ORM/migrations as the expected persistence integration; schema and migration policy remain feature-level decisions.
- Avoid a second backend convention or redundant abstraction layer without a concrete need.
- Treat source content as untrusted despite framework defaults; safe SQL/HTML handling still requires deliberate design and verification.
- Private administration needs explicit access and network controls rather than reliance on an obscure URL.
- Async capabilities alone do not define scheduling, concurrency safety or retry semantics.

## Verification obligations

Exercise actual Django paths when implemented, including security-sensitive database queries and rendering. Validate worker/web separation and private administration before live exposure. The local readiness/role evidence is recorded separately; it is not proof of the complete framework/worker/public security design.

Previous: [ADR 0001](0001-architecture.md). Next: [ADR 0003 — Storage and search](0003-storage-and-search.md).
