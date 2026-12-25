# ADR 0008: Relational posting facts and checkpointed synthetic ingestion

Status: the owner approved implementing the source-neutral posting schema and network-free synthetic vertical slice after ADRs 0006 and 0007. Implemented and verified locally. Approval does not authorize live sources, public posting routes or publication of this branch.

The initial unknown-only technology/seniority decision below is superseded by [ADR 0009](0009-classification-publication-policy.md). The ingestion invariants and historical verification remain applicable. Branch/PR publication was subsequently authorized under the [current workflow](../development-workflow.md#standing-authorization-for-local-commits); this original feature is merged in [PR #1](https://github.com/AlmisAli/jobindex/pull/1).

## Problem

Readiness alone cannot demonstrate stable job/source identity, multi-location compensation, replacement semantics or recovery after interrupted writes. Live-source rights remain unresolved; original fixtures can exercise these invariants without collecting third-party postings.

## Decision and reasoning

Use seven Django models in `postings`: `SourceScope`, append-only `SourceAuthorization` revisions, grouping-only `Job`, `IngestionRun`, `SourcePosting`, `PostingLocation` and `PostingCompensation`. Locations and compensation are relational child rows rather than unvalidated arrays of authoritative facts. Source-level geographic restrictions and retained evidence remain JSON. A database composite foreign key prevents a salary from attaching to another posting's location.

Each new scoped external identity creates one posting and singleton job atomically. Do not copy canonical title, description or salary onto `Job`; do not match similar titles or merge sources. Scope keys and provider/tenant/region/kind identity are immutable; an authorized operator may change enabled/paused state. Authorization revisions cannot be updated, and fixture bootstrap creates no fabricated permission approval.

A sequential management command reads only bounded repository-local original JSON fixtures. No provider adapter or network client is introduced. Validate complete observations, preserve opaque IDs and unknown facts, replace absent optional facts, and evaluate only structured Canadian geographic evidence. Technology inclusion and normalized seniority stay unknown; source seniority, work-authorization and sponsorship text remain separate retained facts. Synthetic navigation hosts must end in `.invalid`.

Use a per-scope PostgreSQL session advisory lock and one transaction per record. The record's job/posting/children and its run checkpoint/counters commit together. The same run key requires identical input bytes and compatible observation/policy/normalizer metadata. Matching failed or running work resumes the committed record index; terminal replay does not advance freshness. Older observations cannot reverse newer valid or invalid state. A new accepted observation reevaluates an older classification policy without claiming changed source content. Explicit closure/reopening is supported; omission never closes a posting.

An all-or-nothing fixture transaction would discard earlier valid records on interruption. Per-record transactions preserve bounded progress and honest partial outcomes without introducing a scheduler, queue, automatic retries or a generic workflow framework. Unexpected errors roll back the current record; process death leaves either the previous checkpoint or the completed record, never a partial child set.

## Capability boundary

- Default `jobindex.settings`: `jobindex_runtime`, readiness and Django migration-metadata SELECT only; no private posting/registry/run reads.
- `jobindex.settings_migrate`: protected `jobindex_migrator`, schema ownership and fixed synthetic bootstrap; still no superuser, database creation or role creation.
- `jobindex.settings_ingest`: `jobindex_ingest`, registry/authorization metadata SELECT and CRUD on the five ingestion-data tables with necessary sequences; no registry/permission writes, schema ownership or role elevation.
- Each profile requires its own password and the Django secret only. The documented launcher removes the other database credentials before invoking Django. WSGI refuses the migration/ingestion profiles.
- The service accepts the migration identity only in the explicitly disposable `jobindex_test` database; routine fixture ingestion uses the ingestion identity.

This ingestion role covers the **whole disposable synthetic dataset**, not separately isolated live-source rows. No RLS, worker network sandbox, source-specific credential policy, live authorization evaluator or account-table isolation assessment is delivered. All live scopes are refused even if a permission row says approved. Before live use, review grants, outbound isolation, source rights and the relevant security gates anew.

## Verification and remaining gates

Actual PostgreSQL/CLI checks covered creation, replay, unchanged observations, changed facts, invalid updates and restoration. An actual worker process exited during its second record; the first checkpoint survived, uncommitted writes rolled back, its session lock released and matching input resumed without duplicates. Regression coverage includes scope separation, stale ordering, geographic changes, compensation integrity, immutable approval/scope identity and policy-only reclassification. Actual identities were denied registry/permission mutation, role elevation and DDL; the runtime was denied private reads. Real HTTP readiness worked after migration and database restart; no job/admin route was added.

See [data-model contract and fixtures](../data-model.md#implemented-synthetic-ingestion-path) and [local commands, executed evidence and limitations](../local-development.md). One Windows symlink-creation regression is explicitly skipped because the host lacks that privilege; this is not evidence that the symlink branch ran. No live-source integration, public search, general text classifier, expiry/deduplication, deployment, source-scoped isolation or performance benchmark is claimed.

Previous: [ADR 0007](0007-local-development-runtime.md). Next: [ADR 0009](0009-classification-publication-policy.md). Return to [architecture](../architecture.md).
