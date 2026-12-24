# Source-neutral posting model and synthetic-ingestion design

## Status and scope

Status: **identity split accepted; detailed schema and executable feature still proposed**. The owner approved separate `Job` and `SourcePosting` identities after the explicit choice; [ADR 0006](adr/0006-posting-identity.md) records that scope. This design was prepared 2026-12-24. No Django models, migrations, database, ingestion command, fixtures on disk or live adapter exist. Identity approval and local documentation commits do not approve every proposed field or authorize those implementations.

Design one shared representation and a network-free path for demonstrating it with original synthetic records. Live-source permissions remain unresolved in the [source register](source-evaluation-register.md). This design does not select Lever or any other provider, change the approved product scope, or satisfy the authorized-source acceptance gate for M1.

Baseline: [requirements](product-requirements.md), [architecture](architecture.md), [eligibility ADR](adr/0005-canadian-eligibility.md), [security requirements](security-requirements.md), [access matrix](access-control-matrix.md) and [testing strategy](testing-strategy.md). The approved PostgreSQL/Django direction remains unchanged.

## Accepted decision: source identity versus job identity

**Use separate `Job` and `SourcePosting` records, as approved by the owner.** A job is the grouping identity; a source posting is one provider/tenant's independently attributed representation. Keep content and evidence on the source posting rather than copying a supposedly authoritative title, salary or description onto the job.

| Alternative | Benefit | Cost and risk |
| --- | --- | --- |
| Separate job identity and source postings, accepted | Preserves conflicting evidence and attribution; source refreshes do not redefine grouped identity; supports future deduplication and saved-job references without replacing source keys | One extra table and foreign key; future grouping and public representative selection still require their own approved policies |
| Source postings only until M2 | Smallest first persistence model; no grouping relation yet | Canonical identity must be introduced later, with a migration and revised references; does not by itself address cross-source grouping |

The first synthetic slice would create one job for each new source posting. It would **not** match jobs by title, employer, URL, description or similarity. A future approved duplicate policy may regroup postings; no matching algorithm, employer entity-resolution system, merge history or automatic field fusion is selected here. Similar titles are not evidence of identity.

The owner selected the split; [ADR 0006](adr/0006-posting-identity.md) is the accepted identity decision. The remaining sections are a concrete proposed contract for that model, not evidence that every field, policy or executable feature has been accepted.

## Proposed relationships

- One `SourceScope` has many reviewed `SourceAuthorization` revisions and many `IngestionRun` records.
- One `SourceScope` has many `SourcePosting` records. A posting belongs to exactly one `Job`.
- One `Job` can eventually group multiple source postings; the first slice creates only singleton groups.
- One `SourcePosting` has zero or more `PostingLocation` and `PostingCompensation` records.
- Runs record which authorization revision, normalizer version and classification policy were used. Each accepted posting identifies its latest valid run.

Names below describe proposed domain entities, not a committed Python package structure or public API.

### Source scope and authorization

| Entity | Proposed minimum data | Constraints and ownership |
| --- | --- | --- |
| `SourceScope` | Internal ID; stable scope key; kind `synthetic` or `live`; provider; employer/tenant/feed identity; region where relevant; private operational enabled/paused state | Unique scope key. A platform name or domain is not a sufficient scope. A global tenant and an EU tenant must not collide. Changing a fetch URL does not automatically create a new identity or grant access. Registry changes require private authorization; workers cannot approve their own scope. |
| `SourceAuthorization` | Scope; revision; review status; decision/evidence references; reviewed resource and method; permitted actions/fields; attribution/link requirements; retention/removal policy references; review validity conditions; approving role and decision time | A private, immutable reviewed revision with later suspension/revocation recorded explicitly. No tokens, private correspondence or secret-bearing URLs. An approval revision is not effective merely because it exists: current suspension, expiry and withdrawal also govern. No default quotas or retention durations. |

An effective live permission check must cover the actual tenant, method, destination, operation, field set and purpose. A permission to retrieve does not imply permission to retain, index, display, export or cache. Source-specific numeric limits and retention schedules must be approved before activation, not inferred from missing values. Evidence references may point to restricted records; their contents are not copied into public documentation or job responses.

A synthetic scope is explicitly local test data, **not a fabricated approved source**. Its fixture path is not an HTTP endpoint, and it cannot be changed into a live approved scope by toggling an enabled flag. Live and synthetic entry points must remain distinguishable, with synthetic execution restricted to a disposable local dataset. Neither kind is authorized to discover or fetch arbitrary URLs.

### Job and source posting

| Entity | Proposed minimum data | Constraints |
| --- | --- | --- |
| `Job` | Internal grouping ID; creation time | No synthesized employer/title/description/salary. IDs are not source IDs or application URLs. No personal data or saved-job tables in this slice. |
| `SourcePosting` identity | Internal ID; scope ID; opaque external ID; job ID | Unique `(scope_id, external_id)`. An external ID is preserved as an opaque source value, not case-folded or parsed as a number without an approved source contract. No URL-as-identity fallback. |
| `SourcePosting` facts | Employer display name; title; plain-text description or permitted snippet plus content kind; source page URL where supplied; application URL and link kind; work-authorization/sponsorship statements; source publication/update timestamps | Employer name is not a globally resolved employer identity. Snippets are not labeled full descriptions. A tracking/aggregator URL is not labeled a direct employer application link. Missing optional facts are null rather than invented. Facts are replaced only by a valid complete record, as described below. |
| `SourcePosting` derived decisions | Geographic eligibility; technology-role classification; seniority; evidence references, explicit/inferred basis, policy version and evaluation time for derived values | Keep geographic eligibility `eligible`, `ineligible` or `unknown`; technology-role inclusion `included`, `excluded` or `unknown`. Unknown is not false, zero salary or a guessed country. Classifications cannot serve as their own evidence. |
| `SourcePosting` processing and lifecycle | Source state `open`, `closed` or `unknown`; current validation state; first/last valid observation times; last content-change time; content revision; latest valid run; latest applied observation ordering marker | Closure, validation, eligibility, permission and freshness are different dimensions. A successful request alone does not prove a role is open. Source-specific open/closed meanings require an adapter contract. |

Mandatory facts for accepting a new posting: a validated scoped external identity, nonblank title and employer display name, permitted nonblank description/snippet, and a safe supplied application destination. Missing location may be accepted as unknown geography, never guessed Canadian eligibility. A provider unable to supply the required minimum needs a reviewed contract change, not fabricated values or an adapter-specific bypass.

Store source HTML only if separately approved; initially prefer plain text. HTML-to-text normalization is source parsing, not permission to execute markup, fetch embedded resources or retain the original HTML. Application and attribution links are independently validated web-navigation values; storing a link does not authorize a server-side request to it. Source text remains untrusted in operator previews as well as public views.

### Locations and compensation

| Entity | Proposed data | Meaning and invariants |
| --- | --- | --- |
| `PostingLocation` | Posting ID; source location key or stable normalized ordinal; original location text; nullable city/region/country code; work model `onsite`, `hybrid`, `remote` or `unknown`; geographic restriction evidence | Preserve multiple locations rather than a comma-joined authoritative city. Source-stated location facts remain distinguishable from derived country/work-model values. No geocoding service, coordinates or automatic country inference is selected. |
| `PostingCompensation` | Posting ID; source scope text; nullable location relation; scope kind `posting`, `location` or `unknown`; nullable lower/upper numeric amounts; currency; period; explicit/predicted basis; source evidence | Multiple ranges may coexist. Use decimal amounts, not floating point. At least one bound is required; supplied amounts are nonnegative and a supplied lower bound cannot exceed a supplied upper bound. No conversion, annualization, fabricated currency or averaging. |

A location-linked compensation row must reference a location belonging to the same posting; a location relation is required exactly when scope kind is `location`. Unknown scope does not mean all locations. Missing currency or period prevents a comparable salary claim; it does not discard the original permitted evidence. A predicted range must not become an employer-stated salary. Future filter rules must specify currency, period, prediction and location-scope behavior before these fields become public filters.

A multi-location posting may contain both Toronto and New York. Preserve both; only evidence for the Canadian opportunity establishes geographic inclusion. A remote label is insufficient, and hybrid is not automatically remote. Posting-wide remote-country restrictions and authorization statements must survive normalization even when they do not fit a single office row.

### Ingestion run and diagnostics

`IngestionRun` records scope, a coordinator-issued run key, dataset kind, normalizer/policy versions, reviewed authorization revision for live work, start/finish times, outcome, coverage and bounded counts of accepted/changed/rejected records. `(scope_id, run_key)` is unique.

Outcome is `running`, `succeeded`, `partial`, `failed` or `cancelled`. Coverage is `complete`, `partial` or `unknown` under the source/fixture contract, not a claim of complete Canadian market coverage. A run with a rejected record or an unvalidated page cannot claim complete effective coverage. A completed HTTP response is not sufficient evidence of a complete feed.

Retain bounded error codes and counts, not raw payloads, authorization headers, full query strings or source descriptions in diagnostics. If an invalid record has a safely validated scoped identity, its existing posting can be marked invalid without overwriting the last valid facts. If identity itself is invalid, no posting may be guessed from title or URL. Quarantine does not imply a permanent payload archive; raw/quarantined content storage is off by default and needs explicit permission, purpose and retention approval.

## Observation, update and transaction contract

### Identity and ordering

1. Resolve a preconfigured source scope; do not accept scope/authorization changes from source content. The coordinator supplies observation time, run key and ordering metadata. Untrusted source timestamps never determine write precedence.
2. A new valid `(scope_id, external_id)` creates one source posting and one singleton job atomically. A retry cannot create a second pair. Database uniqueness and transaction behavior must enforce this, not a pre-insert lookup alone.
3. Replaying the same run key is a replay, not a new observation. It must not advance freshness, change counters twice or duplicate rows. A terminal run key cannot be reused with different input. Interrupted-run recovery must be reviewed before executable ingestion; merely skipping an unfinished run would lose work.
4. A new run observing the same valid facts advances last valid observation time without advancing content revision or last content-change time. Source publication/update times remain separate. First valid observation time does not reset on updates or reopening.
5. An older or replayed observation must not overwrite newer facts, validation flags, classifications or lifecycle state. The synthetic demonstration is sequential; it does not claim to solve overlapping live runs. A source-aware ordering/locking and interruption policy is required before concurrent ingestion.
6. An ID reused for a different requisition or a repost cannot be inferred from a similar title or source timestamp. Verify provider ID stability/reuse and select a source-specific policy before live ingestion. No historical identity guarantee survives a required complete purge unless separately permitted metadata is retained.

### Complete versus incomplete records

An accepted record is a complete observation of the documented field set for that source/fixture contract, not necessarily a full source feed. Within that record, an explicitly absent optional value becomes unknown and replaces its old value; retaining an old Canadian location after it disappears would create false eligibility. Sparse list entries that omit detail fields are not complete records and must not erase a previously accepted detail record. Adapters must identify and validate the contract they satisfy; this design does not introduce a generic patch protocol.

Persist the posting, replacement locations/compensation, derived evidence/decisions and latest-valid run reference in one transaction per posting. A rejected update cannot partially replace related rows. A safely identified invalid current update makes that posting nonpublishable while preserving its previous valid facts only as permitted; it does not refresh last valid observation time. A source-wide fetch failure does not mark every prior posting invalid or closed.

Content revision starts at one. Increment it only when normalized source content changes, including locations, compensation, links or restrictions. A changed source timestamp alone is not proof of changed content. Classification under a new policy may change the decision/evaluation time without claiming a new source content revision. Future search visibility must change consistently with both content and classification changes, not only with revision increments.

### Closure, absence and recovery

- An explicit, validated closure signal under the approved source contract may set source state to closed. It is not the same as a permission withdrawal, purge or geographic exclusion.
- A later valid open observation for the same stable source ID can reopen the record without resetting first valid observation time. Repost/ID-reuse exceptions require a source-specific decision.
- An omitted posting is **not** closed by this first slice, even after a complete synthetic snapshot. Absence-based expiry requires an approved source-specific reconciliation/freshness policy in M2.
- Partial pages, rejected records, timeout, throttling, cancellation and outages never supply absence-based closure evidence.
- Valid records from a partial run may be committed individually; the run remains partial, so it cannot authorize snapshot reconciliation. Retrying must preserve stable identity and valid prior commits.
- Check effective live authorization before retrieval and again before accepting/publishing data; withdrawal during a run must not be defeated by its saved approval revision. The exact locking/revocation enforcement must be verified during implementation. Stopping requests alone does not resolve removal obligations.

## Eligibility and publication boundary

Represent geography separately from authorization and sponsorship. Apply ADR 0005: Canadian on-site/hybrid opportunity, explicit Canada-remote eligibility or unqualified worldwide remote eligibility can qualify; narrower contradictory restrictions cannot be discarded. Insufficient/conflicting evidence is unknown and withheld. Preserve the actual source statements and evaluation basis; this proposal does not select a general language classifier or settle evidence precedence beyond that ADR.

Technology-role classification, detailed seniority mapping and source-specific text interpretation remain separate product decisions. The synthetic fixture may exercise independently supplied expected labels for the already approved geographic examples; expected labels are not a production classifier or an approved technology taxonomy.

Before a future public surface, one shared publication predicate must require all of:

- A live, currently permitted scope and approved public fields/link/attribution conditions; synthetic scope always fails public publication.
- A valid current record, an approved open-state/freshness interpretation and no required withdrawal/removal.
- Geographic eligibility `eligible` and technology-role inclusion `included` under approved policies.
- Required safe application/attribution links and permitted description/snippet presentation.
- Resolved grouping conflicts and an approved representative-selection policy if more than one source posting is grouped.

No `is_published` flag supplied by an adapter can bypass this predicate. Do not publish a union of one source's salary, another source's location and a third source's application link without an approved provenance policy. The initial singleton model avoids selecting among multiple sources; it does not solve that later policy. Source suspension must affect existing searchable data as well as future requests. Search implementation must keep visibility consistent transactionally; index mechanics and public grants remain undecided.

## Proposed synthetic-ingestion path

After schema and executable-feature approval, demonstrate this path in a disposable local database:

1. Load a small, versioned **original synthetic fixture** from the repository, not from a user URL, downloaded dataset or live API. Use reserved `.invalid` navigation URLs and invented employer/job names without real contact details.
2. Resolve a synthetic-only scope and declared complete-record contract. No HTTP client, provider credential, DNS lookup or source discovery is needed. Test that application-link values never trigger retrieval.
3. Validate bounded fields, normalize source facts and evaluate the approved geographic cases. Keep technology classification unknown until its own rule is approved; do not make demo data public by inventing a classifier.
4. Apply shared transactional persistence and run accounting. Inspect the stored rows and a minimized private command result, including identity, last valid observation, content revision, source state and geographic decision.
5. Repeat unchanged input, change a field, introduce a malformed record, change geographic restrictions, provide explicit closure, and omit a record from an incomplete run. Verify the expected state transitions below.
6. Destroy only the disposable dataset created for this demonstration. No production cleanup commands, outbound request, public server or deployment is part of this path.

Command names, dependency/package tooling, supported Python/Django/PostgreSQL versions, local database provisioning and exact safety/resource limits require the next runtime-foundation design. This document supplies no executable setup instructions and does not silently select those mechanisms. Approval of a synthetic path does not approve a live adapter or relax SEC-006 through SEC-011.

### Local runtime preflight and next choice

Observed on the development workstation, 2026-12-24; these are command results, not a configured project environment:

- `py -3.12 --version` reports Python 3.12.10; `py -3.12 -m pip --version` reports pip 25.0.1.
- Plain `python --version` reports Python 3.11.7. Future setup instructions must explicitly select the intended interpreter rather than assume `python` and `py` agree.
- `docker --version` reports client 29.2.1 and `docker context show` reports `desktop-linux`.
- The Docker server-version query fails because the local Docker Desktop Linux engine pipe is absent. No available daemon or running database was demonstrated. The assistant did not start Docker Desktop, pull images or create containers.
- `uv` and `psql` were not found on the current command path. This does not establish that they are absent from every location on the machine.

Next material choice: run Django in a Windows virtual environment with PostgreSQL in a local Docker container, or run both Django and PostgreSQL through Docker Compose. Recommend the host virtual environment plus containerized database initially: reuse the available Python/pip tools, keep debugging direct, and avoid creating an application image before deployment design needs one. The trade-off is host-interpreter dependence; full Compose gives a more uniform Linux runtime at the cost of an application image and Windows bind-mount/debugging setup.

Both options need the local Docker engine available before a PostgreSQL smoke run. Containerized local development is not selected by this preflight. Versions, dependency-locking method, detailed schema and executable acceptance criteria still need the runtime-feature design; no installation or application implementation is authorized by the observations above.

### Illustrative synthetic record

This is a proposed normalized record example, not an existing executable fixture or a wire/API contract. Run metadata comes from the local coordinator, separately from the record. Expected decisions are independently declared acceptance labels, not adapter-supplied publication authority.

```json
{
  "scope_key": "synthetic:canada-tech:v1",
  "external_id": "role-001",
  "employer_name": "Example Maple Systems",
  "title": "Software Developer",
  "description_text": "Build tools for an invented Canadian team.",
  "content_kind": "full_description",
  "application_url": "https://careers.example.invalid/roles/role-001",
  "application_link_kind": "employer",
  "source_state": "open",
  "locations": [
    {
      "original_text": "Toronto, Ontario, Canada — hybrid",
      "city": "Toronto",
      "region": "Ontario",
      "country_code": "CA",
      "work_model": "hybrid"
    }
  ],
  "compensation": [],
  "work_authorization_text": null,
  "sponsorship_text": null,
  "source_published_at": null,
  "source_updated_at": null,
  "expected": {
    "geographic_eligibility": "eligible",
    "technology_inclusion": "unknown",
    "publicly_publishable": false
  }
}
```

### Behavioral acceptance examples for later implementation

These are required future scenarios, **not executed ingestion results**. Use controlled coordinator times T1 < T2 < T3 and independent fixture labels; all records remain synthetic and nonpublic.

| ID | Scenario | Required observable state |
| --- | --- | --- |
| DM-01 | New valid role at T1; same complete record in a new run at T2 | One job, one source posting; unchanged IDs and content revision 1; first observation T1, last valid observation T2; no invented source timestamps |
| DM-02 | Replay the T2 run key | No additional rows, no second freshness advance and no duplicated terminal run counts; different input for the terminal key is rejected |
| DM-03 | At T3 change title and replace locations on role-001 | Same identities and first observation; revision increments once; title/location/evidence update together with no leftover removed location |
| DM-04 | Two scopes both use external ID role-001; or two IDs in one scope have identical titles | Distinct source postings and singleton jobs; neither key collision nor automatic merge |
| DM-05 | A malformed update with a valid scoped identity; separately a record with no valid identity | Existing valid facts are not partially overwritten or refreshed; identifiable current invalid posting is withheld; unidentified input creates no guessed posting; run reports rejection |
| DM-06 | A complete valid update removes Canadian location evidence; separately a sparse list entry omits detail fields | Complete update becomes unknown and cannot retain an old eligible decision; sparse entry is not accepted as a replacement detail record |
| DM-07 | Toronto hybrid; Canada-remote; unrestricted worldwide remote; US-only; vague remote; conflicting Canada/US-only evidence | Geographic results respectively eligible, eligible, eligible, ineligible, unknown, unknown; narrower restrictions are preserved, not silently dropped |
| DM-08 | Toronto plus New York; existing Canadian authorization required | Both locations retained without relabeling New York; Canadian opportunity remains geographically eligible; authorization requirement retained without implying sponsorship |
| DM-09 | Salary absent; one-sided range; inverted bounds; prediction; two location-specific ranges | Unknown is not zero; one-sided range retains its known bound; inverted range rejected; prediction labeled; ranges do not attach to the wrong posting/location or silently annualize |
| DM-10 | Omit a prior posting from a failed/partial run and from a complete run without an expiry policy | No absence-based closure; run coverage/status remain honest; last valid facts are not labeled freshly observed |
| DM-11 | Explicit closure followed by a valid open observation for the same stable source ID | Closed then open with preserved identities and first observation; closure is separate from purge or eligibility |
| DM-12 | Stale observation after a newer valid or invalid update; interruption between related writes | Stale input cannot reverse newer state; a posting never has a partially replaced location/compensation set; interruption/recovery behavior must be proven under the chosen transaction design |
| DM-13 | Synthetic execution, live scope without permission, or revoked permission | Synthetic rows never enter public results; unapproved live execution makes no request; revoked scope cannot continue accepting/publishing under an old revision |
| DM-14 | HTML/script-like source text or active/credential-bearing application URL | Text never executes or fetches embedded resources; unsafe navigation value is rejected; diagnostics contain no copied payload or credentials |

## Retention, deletion and access

This proposal adds no default raw-body archive, posting-version history or indefinite quarantine. Current facts, evidence excerpts, authorization metadata, run diagnostics and backups each need approved retention/removal rules before persistence in their relevant environment. Synthetic fixtures are original repository examples; their disposable execution output is not a real-source retention precedent.

A required purge must remove the affected source contribution, its child rows, any copied public representation/index/cache/export, and other material required by the approved removal policy. Do not delete another source's independently permitted contribution merely because it shares a job. Nor may grouping preserve withdrawn source facts by copying them to the job. With no personal features or other references in the first slice, an empty unreferenced job can be removed; future saved-job/deletion behavior needs its own approved policy. Backups and minimized audit evidence require their own treatment, not a promise of instantaneous physical deletion everywhere.

Workers may mutate only scoped ingestion/job data, not authorization decisions, database grants or future accounts/saves/alerts. Public runtime access must exclude authorization evidence, raw/private facts and diagnostics, even where rows share a database. Migration authority remains separate. These are requirements, not configured PostgreSQL roles or tested isolation.

## Traceability and implementation gates

| Requirement | Design coverage | Evidence required after implementation |
| --- | --- | --- |
| FR-01; SEC-002, SEC-006, SEC-018, SEC-019 | Scoped identity, separate authorization revisions, field/retention gates, synthetic/live separation | Actual authorization denial, role denial, field minimization and deletion scenarios |
| FR-02, FR-04; NFR-04; SEC-012, SEC-013 | Source facts, multi-location/compensation, unknowns, safe plain text and link kinds, separate timestamps | Stored representation, provenance and unsafe-content/link behavior |
| FR-03; SEC-015 | Geographic decision/evidence separate from technology, work authorization and sponsorship | Approved eligibility examples plus consistent public exclusions when that surface exists |
| FR-05; SEC-016 | Composite uniqueness, per-record transaction, replay/ordering contract, honest partial runs | Actual repeated/changed/failed synthetic persistence; interruption proof, not mocked database echoes |
| FR-07, FR-08, FR-09, FR-11, FR-17 | Stable grouping anchor and lifecycle/publication requirements only | Later approved expiry, duplicate policy and search/UI/API evidence; not delivered by this design or synthetic persistence |

Before executable work: owner schema/feature approval; runtime/tooling design; bounded validation limits; disposable database safeguards; retention for local execution output; replay/recovery and transaction design; actual PostgreSQL smoke plan. Before live work additionally: scoped source rights, method/credential/outbound safeguards, source-specific completeness/identity/open-state contracts, quotas, retention and applicable ingestion security gates. Before public work additionally: technology classification, freshness/group representative rules, public data contract, search consistency, grants and public-surface security gates.

No live source permission, approved technology taxonomy, deduplication policy, scheduler, deployment, search ranking or public contract is inferred from this proposal.

## Feature issue brief — not created on GitHub

- **Title:** Propose source-neutral posting identity and a synthetic-ingestion contract.
- **Outcome:** A reviewable schema proposal and future behavioral acceptance cases, sufficient to choose the identity model before implementation.
- **Dependencies:** Accepted ADRs 0001–0005; requirements/security baseline; initial source evaluation. Live rights are not a dependency for designing original synthetic examples, but remain a hard gate for live ingestion.
- **Scope:** Proposed entities/constraints, provenance and timestamp semantics, update/closure/publication boundaries, network-free demonstration path, permission/retention boundaries and unresolved decisions.
- **Non-goals:** Implementing models, migrations, fixtures, commands, adapters, search, accounts, scheduling, concurrency coordination, CI, infrastructure or source permissions; narrowing the required final product.
- **Acceptance:** Proposal separates accepted requirements from new choices; compares identity alternatives; covers DM-01–DM-14; maintains source rights and safety gates; documentation renders and local links resolve; no runtime or executed-scenario claim.
- **Verification:** Render Markdown and check local links/fragments, parse the illustrative JSON, check synthetic URL/identity/unknown-value consistency, and review the proposal against linked requirements. No ingestion/application/security tests or performance measurements are implied.
- **Review and AI disclosure:** Drafted and reviewed by the coordinating AI assistant against existing repository documents. The owner subsequently accepted only the separate job/source identity model, recorded in ADR 0006. Detailed schema and executable-feature approval remain pending. No independent reviewer, issue number, remote publication or implemented behavior is claimed; verified local documentation commits follow standing authorization.
