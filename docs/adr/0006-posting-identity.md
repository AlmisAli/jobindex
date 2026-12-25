# ADR 0006: Separate job identity from source posting identity

Status: accepted by the owner after the explicit identity-model choice. Implementation status: singleton job/source persistence and stable scoped updates implemented and PostgreSQL-verified under [ADR 0008](0008-synthetic-posting-ingestion.md). This identity decision alone did not approve every field or live/public policy.

## Problem

One opportunity can have independently attributed representations from multiple providers or employer tenants. Treating a provider ID, application URL or title as the grouped job identity would couple future grouping and saved-job references to one source, or silently discard conflicting facts.

## Alternatives

1. **Separate `Job` and `SourcePosting`:** an independent grouping identity plus source-scoped representations. Adds one table/relation but preserves provenance and avoids introducing grouped identity through a later migration.
2. **Source postings only initially:** fewer initial tables, but grouped identity and its references must be introduced later. This does not itself solve cross-source grouping.

## Decision and reasoning

Choose option 1. A `Job` owns the grouping identity. Each `SourcePosting` belongs to one job and owns its source-scoped identity, facts, links, evidence and lifecycle state. A provider name alone is not an identity scope; employer/tenant/feed and region distinctions must be preserved where relevant.

The first synthetic persistence slice will create one job for each new source posting. Reobserving that same source identity must reuse the existing posting and job rather than create another pair. No matching by title, employer, URL or similarity is authorized by this decision.

Do not copy a supposedly authoritative title, description, location or salary onto the job merely to implement grouping. Preserve source contributions independently. Later deduplication, regrouping and representative selection require their own reviewed policies; this decision does not promise automatic merging or prescribe a matching algorithm.

## Consequences

- A grouping identifier is independent of provider IDs and application URLs.
- Source updates cannot silently overwrite another source's evidence or attribution.
- Initial singleton groups add a table/relation before multi-source grouping is implemented; this is the accepted cost.
- Geographic eligibility remains separate from sponsorship/work authorization, and contradictory source evidence must not be lost through grouping.
- Detailed fields, constraints, ID-generation types, transaction/replay recovery, retention, source permissions, public representation and runtime provisioning remain subject to their existing design gates.
- Identity approval alone authorizes neither a live adapter nor public exposure. Later implementation evidence and limits belong to ADR 0008 and the local instructions.

## Verification obligations

PostgreSQL tests and actual commands now demonstrate stable identities across replay/updates, distinct tenant scopes with the same external ID, no merging of identical titles, and transactional provenance preservation. See the [data model and acceptance boundaries](../data-model.md) and [executed verification](../local-development.md#executed-verification). Live-source identity/reuse contracts and future grouping remain separate work.

Previous: [ADR 0005](0005-canadian-eligibility.md). Next: [ADR 0007](0007-local-development-runtime.md). Return to [architecture](../architecture.md).
