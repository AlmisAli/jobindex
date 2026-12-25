# ADR 0009: Evidence-based role classification and publication eligibility

Status: the owner selected **technical plus adjacent roles at any employer** and authorized the next feature through a feature branch and pull request. Implementation is local/original-data only; the owner retains merging. This decision grants no source access, real content rights, public routes or deployment approval.

## Problem

Canadian geography alone does not establish technology-role inclusion. Employer industry, words in a description and years of experience cannot safely supply missing role or career-level evidence. A future website, index and API also need consistent eligibility without treating an old permission revision or a successful fetch as authorization to publish.

## Decision

Use a conservative, deterministic title policy for technical roles plus product management, UX/UI and product design/research, technical program management and technical writing. Employer industry is not an input. Generic corporate roles remain outside scope; ambiguous disciplines, mixed roles and unrecognized titles remain unknown rather than being guessed into either category. The implementation is not an exhaustive occupation dictionary or evidence of real-source accuracy.

Normalize career level only from explicit title/source-level statements. Preserve original facts and references, report incompatible levels as unknown, and do not infer levels from pay, years, Roman numeral grades or associate alone. Product/program manager is a function, not proof of managerial seniority. Explicit Senior Product Manager remains senior; an engineering-management label is only a fallback where no explicit career level is stated. Do not rank management and individual-contributor tracks against each other.

Persist geography, role, seniority, evidence and the combined policy version together during the existing per-record transaction. Reevaluate old policy results on a new accepted observation without changing content revision unless source facts changed. Do not rewrite terminal runs to pretend they used the new policy; incompatible old run keys remain refused.

Add one internal database-backed publication eligibility evaluator for requested `display`, `index` or `api` operations and explicit public fields. Read current registry/posting/latest permission state, require the observation to reference that permission revision, and deny unsupported or incomplete approval conditions. Synthetic scopes always fail. Require current valid/open/Canadian/included facts and a singleton group. Unknown seniority does not by itself exclude an otherwise eligible role.

Freshness is an explicit positive per-source value in the reviewed permission revision, never an invented global TTL. Treat its deadline and the independent permission deadline as exclusive. Require reviewed content kind, exact navigation hosts, supported attribution obligations and permitted operations/fields; do not truncate full descriptions into supposedly licensed snippets. Strict unsupported restriction keys fail closed. The exact metadata and API contract live in the [data model](../data-model.md#eligibility-and-publication-boundary).

The result is an immutable **point-in-time assessment**, not a durable permission token, publication transaction, renderer or public projection. It returns no posting body or private permission evidence. Future delivery must enforce current eligibility, field projection, attribution and revision consistency at the delivery boundary; this feature adds no such public surface or runtime database grant.

## Alternatives

- **Technical roles at any employer:** coherent narrow technical scope, but excludes the adjacent product/design/program/writing roles the owner selected.
- **Technical plus adjacent roles at any employer — selected:** includes the chosen functions without requiring an employer-industry classifier. Conservative unknowns trade coverage for defensible evidence.
- **All jobs at technology employers:** would include generic sales/HR/finance and require an independently reviewed employer-industry policy. Not selected.
- **Description keyword inference or a new model:** may improve recall but introduces negation/context errors, evaluation requirements and potentially another data/provider boundary. Not introduced without approved examples and a separate decision.
- **One global freshness interval or adapter-supplied publish flag:** simpler but cannot represent source rights, withdrawal, unknown evidence or operation-specific permissions. Rejected.

## Verification and remaining gates

Original fixture cases and PostgreSQL policy checks are documented in [local verification](../local-development.md#classification-and-publication-verification). They do not establish live classifier precision/recall or actual legal approval. Fictional future-live policy rows exist only in disposable tests/smoke data; bootstrap still creates no permission approval and the ingestion service still rejects every live scope.

Before live ingestion/publication, retain source permission, approved examples and adapter semantics, outbound/worker isolation, retention/removal, quotas, safe projection/rendering, search consistency and actual public-surface verification gates. Numeric operating budgets, source-specific freshness values and multi-source representative selection remain unapproved. No source, scheduler, deduplication policy, account feature, hosting or deployment is selected here.

AI disclosure: delegated AI coding agents implemented the independent classification and publication-policy modules/tests; the coordinating assistant integrated persistence, reviewed boundaries, exercised the actual local paths and maintained documentation. Automated/AI review is not human acceptance; the feature PR requests the owner's review and merge.

Previous: [ADR 0008](0008-synthetic-posting-ingestion.md). Return to [architecture](../architecture.md).
