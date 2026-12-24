# ADR 0006: Separate job identity from source posting identity

Status: accepted by the owner after the explicit identity-model choice. Implementation status: not implemented. Acceptance covers the identity split below, not every field or policy in the broader data-model proposal.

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
- This decision authorizes neither a live adapter nor public exposure, and does not claim that models, migrations or a database exist.

## Verification obligations

When implementation is approved, demonstrate that repeated observations preserve both identities; different tenant scopes with the same external ID remain distinct; identical titles do not merge; and source updates preserve independent provenance. Verify actual transactional persistence, not a mocked database echo. See the proposed [data model and acceptance examples](../data-model.md).

Previous: [ADR 0005](0005-canadian-eligibility.md). Next: [ADR 0007](0007-local-development-runtime.md). Return to [architecture](../architecture.md).
