# ADR 0003: PostgreSQL for canonical data and initial search

Status: accepted by the user during planning. Implementation status: local PostgreSQL posting persistence, integrity constraints and explicit database capabilities implemented; full-text search remains unimplemented. See [local development](../local-development.md) and [ADR 0008](0008-synthetic-posting-ingestion.md).

## Problem

The system needs authoritative postings/provenance, structured filtering and full-text relevance. A separate search service can add capabilities but introduces another datastore, operational cost and synchronization failures.

## Alternatives

1. **PostgreSQL with built-in full-text search:** one authoritative datastore, relational filtering and weighted text search; updates can maintain search consistency transactionally. Typo tolerance and advanced ranking require more work; search shares database resources.
2. **PostgreSQL and Meilisearch:** dedicated search with typo tolerance and faceting. Adds a service, index synchronization and possible search lag after canonical updates.
3. **PostgreSQL and OpenSearch:** extensive analysis, ranking and aggregation capabilities. Adds greater resource and operational requirements plus synchronization concerns.

## Decision and reasoning

Choose option 1 initially. Store authoritative job/source/provenance data in PostgreSQL and use PostgreSQL full-text indexes alongside appropriate structured-field indexes. Establish query/ranking/filter semantics with the search feature, not in this ADR.

Measure real relevance, query latency and resource use against agreed workloads and budgets before claiming suitability. PostgreSQL selection does not itself guarantee every future search requirement.

## Consequences

- No initial dedicated search service or database-to-search replication pipeline.
- Canonical writes and search-document changes must be implemented and tested for consistency; co-location is not proof they happen atomically.
- Search load shares capacity with ingestion and later account data; indexes/query plans and load need measurement.
- Distinct least-privilege database identities remain necessary. Public search must not expose private posting evidence or personal data.
- Local PostgreSQL 18.7 is selected in ADR 0007 and the synthetic relational schema is implemented in ADR 0008. Operated-environment version/build, text-search configuration, language handling, ranking weights and index maintenance remain open.

## Reconsideration trigger

If measured relevance, typo tolerance, filtering or capacity requirements cannot be met reasonably, evaluate a dedicated engine with synchronization, reconciliation, deletion and authorization implications in a new ADR. Do not introduce one speculatively.

## Verification obligations

Exercise search across insert/update/expiry and permission changes, structured filters and representative text queries. Inspect query behavior and record latency on a declared dataset/workload; no measurements currently exist.

Previous: [ADR 0002](0002-backend.md). Next: [ADR 0004 — Frontend](0004-frontend.md).
