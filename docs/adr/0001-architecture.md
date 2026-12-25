# ADR 0001: Modular monolith with isolated ingestion workers

Status: accepted by the user during planning. Implementation status: local Django web and separate synthetic-CLI process/database capabilities implemented; full live-worker network/source isolation and public features remain unimplemented. Approval covers direction, not automatic implementation or deployment. See [ADR 0008](0008-synthetic-posting-ingestion.md).

## Problem

The system needs public web/search interfaces, ingestion from untrusted external sources and private operations. It must support future growth without incurring distributed-system complexity before requirements justify it. Public and private capabilities need real runtime and privilege separation.

## Alternatives

1. **Modular monolith with isolated workers:** one repository and shared domain modules, separate web/worker execution and credentials. Simpler local development, transactions and coordinated changes; module discipline is required and some releases remain coupled.
2. **Microservices from the start:** independently deployable services and scaling. Adds network failure modes, service authentication, distributed consistency, deployment and observability work before demonstrated need.

## Decision and reasoning

Choose option 1. Keep explicit logical boundaries for sources, ingestion, posting lifecycle, search, future accounts/alerts and operations. Run ingestion outside web requests in isolated worker processes. Share only genuinely common logic. Public website/API, private administration and data stores have different exposure and access requirements.

This is not approval to put all processes in one unrestricted environment, nor to select a task queue or hosting platform. A separate scheduling capability will be designed when its feature is reached.

## Consequences

- Web/API and workers may scale separately while reusing the same codebase.
- Restricted process identities and outbound policy are required despite a shared repository.
- Transactions are simpler than across multiple databases/services; internal coupling still needs review.
- Private administrative infrastructure is not exposed merely because Django supplies an admin interface.
- Service extraction requires a measured or operationally justified need and a new approved decision.

## Verification obligations

Before relevant deployment, demonstrate that public requests cannot start arbitrary crawling or reach administrative infrastructure, and that runtime identities cannot exceed their intended privileges. Documentation and process separation alone do not prove isolation.

See [architecture](../architecture.md) and [security requirements](../security-requirements.md).

Next: [ADR 0002 — Backend](0002-backend.md).
