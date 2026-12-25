# ADR 0005: Explicit Canadian job eligibility

Status: accepted by the user during planning. Implementation status: structured geographic evidence is evaluated and persisted by the local synthetic slice in [ADR 0008](0008-synthetic-posting-ingestion.md). General source-text parsing, technology classification and consistent public search/detail/API exclusion remain unimplemented.

## Problem

The initial market is Canadian technology jobs. A remote label alone does not establish that someone in Canada may work in the role. Broad inclusion risks misleading results; location-only inclusion misses legitimate worldwide opportunities.

## Alternatives

1. **Explicit Canadian eligibility:** Canadian on-site/hybrid locations and remote jobs explicitly open to Canada. An unqualified explicit worldwide statement qualifies unless other restrictions exclude Canada. Unknown/conflicting evidence stays out of public results.
2. **Canadian locations only:** simpler but misses worldwide remote opportunities without a Canadian location entry.
3. **Include ambiguous remote jobs:** broader coverage but publishes roles Canadian candidates may not be able to take.

## Decision and reasoning

Choose option 1. Favor explainable eligibility over guessed coverage. Retain original source evidence and the basis for classification. Evaluate multi-location postings per location; do not relabel foreign locations as Canadian merely because one Canadian location qualifies.

Explicit, internally consistent Canada exclusions mean not eligible. Contradictory or insufficient evidence means unknown and not published pending clarification. A generic worldwide label must not override narrower country restrictions. Evidence precedence and source-specific parsing need approved examples before implementation.

## Consequences

- Eligibility must distinguish eligible, ineligible and unknown, whatever representation the schema later chooses.
- Unknown/conflicting records may be retained privately only under source permission and retention policy; they do not appear on public search/detail/API paths.
- Preserve source restrictions and evidence through normalization/deduplication; one source's broad label must not silently erase conflicting restrictions elsewhere.
- Location eligibility is separate from applicant work authorization, visa sponsorship, citizenship, tax or residency conditions. Inclusion promises none of those.
- Unknown salary, seniority and work model remain unknown rather than being inferred from Canadian eligibility.
- Changes in evidence must update publication state and search visibility; expiry and eligibility are distinct concepts.

## Verification obligations

Cover Canadian offices, Canada-remote, unrestricted worldwide, US-only, remote-without-geography, conflicting evidence, multi-location records and changed restrictions. Verify the same exclusion in search, detail and API results, not merely in the ingestion classifier.

See examples in [product requirements](../product-requirements.md) and the [testing strategy](../testing-strategy.md). Technology-role classification remains a separate open product decision.

Previous: [ADR 0004](0004-frontend.md). Next: [ADR 0006](0006-posting-identity.md). Return to [architecture](../architecture.md).
