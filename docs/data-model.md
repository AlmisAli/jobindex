# Source-neutral posting model and integrated product contracts

## Status and scope

Status: relational source facts, original synthetic ingestion, scoped live-adapter execution, lifecycle/grouping, public search/API, accounts/alerts and operational isolation are implemented locally. [Historical integration evidence](local-development.md#integration-verification-evidence) uses original fictional data; [Jobicy live evidence](local-development.md#jobicy-live-cycle-evidence--2026-12-30) separately records a reviewed public-API grant and bounded real ingestion. No production deployment or real email delivery is represented.

The shared representation below retains its original-fixture contract. The integrated sections distinguish current public/source/personal behavior from historical synthetic feature scope; real rights/access and quantitative acceptance remain [launch gates](roadmap.md#remaining-launch-gates).

Baseline: [requirements](product-requirements.md), [architecture](architecture.md), [eligibility ADR](adr/0005-canadian-eligibility.md), [security requirements](security-requirements.md), [access matrix](access-control-matrix.md) and [testing strategy](testing-strategy.md). The approved PostgreSQL/Django direction remains unchanged.

## Integrated source lifecycle and discovery

`indexing.SourceIntegration` is one-to-one with immutable `SourceScope`. Its adapter, exact endpoint/configuration, due time, quota, lease and failure counters are not source approval. `WorkerIdentity` is a privileged binding from one source to authenticated `jobindex_source_<scope_id>`; source/ops processes cannot write that mapping. `Job.created_scope` supports worker RLS without making grouped facts canonical.

Private configuration (`source_configure --manifest`) requires exactly `scope_key`, `provider`, `tenant`, nullable `region`, `adapter`, `endpoint`, `configuration` and `budgets`, with optional already provisioned `worker_role`. Configuration always disables the scope/integration. Supported adapters are `licensed_json`, `greenhouse`, `lever`, `jsonld`; names confer no provider/employer access rights.

| Configuration/budget | Contract |
| --- | --- |
| `configuration` required strings | Nonblank `employer_name`, `method_reference`, `rights_reference` |
| Optional configuration | Boolean `authoritative_snapshot`; `removal_mode` none/verified_complete and explicit removal policy; exact absolute `local_file` for licensed JSON only with empty endpoint; optional `secret_env` beginning `JOBINDEX_SOURCE_` |
| Explicit `budgets` | Exactly `interval_seconds` (60–604800), `max_bytes` (1024–262144), `max_records` (1–100), `timeout_seconds` (1–30), `daily_request_limit` (1–10000), `max_attempts` (1–8), `lease_seconds` (60–3600). Implementation bounds are not a source quota approval |
| Network endpoint | One bounded HTTPS endpoint, port 443, no fragment/credentials; Greenhouse/Lever use their exact supported board/postings path/query contracts. No pagination/detail traversal |
| Local input | Exact configured absolute canonical-envelope file plus matching `--local-file`; no network fallback, still requires explicit reviewed rights |

Review (`source_approve --manifest`) requires exactly `scope_key`, `status`, `reviewed_method`, `resource_scope`, `permitted_actions`, `permitted_fields`, `attribution`, `retention`, `evidence_reference`, `valid_until`. Approved method must equal adapter and evidence must equal configured rights reference. Approved rights need `fetch/store/normalize`, future deadline, supported resource/publication/attribution metadata. Review appends an immutable revision; approved enables scope/integration, rejected/suspended/revoked disables it. Real evidence is never invented from provider availability.

Each scoped attempt reserves a lease/quota under source advisory → scope → integration locking. It performs one bounded pinned-public-DNS HTTPS request (or approved local file), then rechecks current authorization/configuration/lease before accepting writes. Mixed/private DNS, redirects and proxies fail. The authenticated login's RLS excludes other sources/personal data. Failures use bounded error codes/backoff; omissions cannot imply closure unless the reviewed integration is authoritative, removal is explicitly permitted and the run is complete without rejected records.

Explicit expiration additionally needs `retention.expiration = {"after_seconds": positive_integer, "policy_reference": nonblank}` and removal permission; the source-worker command processes a bounded set and records `RemovalAudit`. Source closure is different from rights erasure. Erasure needs a disabled live scope, exact latest rejected/suspended/revoked revision and `retention.disposition = {"action":"delete","policy_reference":...}`. The purge manifest is exactly `scope_key`, `authorization_revision`, `policy_reference`, `confirm_scope_key` (matching scope key). Its guarded SQL function waits out ingestion, nulls audit posting references and deletes that source's facts/children, retaining provenance/review/run/audit metadata and independent contributors.

`SourceCandidate` stores only candidate URL/provider label/evidence under a scope. `source_discover` imports at most 100 reviewed candidate rows from a manifest (`scope_key`, exact `allowed_hosts`, `candidates` of URL/provider/evidence); it makes no requests. **Automated** `discover_source_worker` shares the scoped worker's due/quota/lease/retry/fetch policy and requires a reviewed JSON-LD HTML endpoint, `discover` action, `source_url` storage right and invocation hosts contained in reviewed source hosts. It reads one response, resolves bounded unique allowed anchor links against the approved endpoint, ignores HTML base changes and never follows/approves/enables a candidate.

Provider parsing preserves unknowns. Greenhouse's free-text location does not invent a country; Lever structured country applies only to a single explicit office and an unenumerated salary interval stays unknown rather than becoming a guessed period. JSON-LD accepts the documented bounded JobPosting shape; missing valid-through/open evidence stays unknown. Original fixtures, not live platform coverage, verify these contracts.

## Integrated grouping and public representation

Protected `deduplicate_jobs` validates operator-selected IDs across every existing contributor. Exact application URL, employer, title and supplied location tuples must agree; malformed/invalid/incompatible contributors deny. All contributing scopes are locked in sorted order. Merge changes only `job_id`; unmerge allocates new grouping identities. `GroupingAudit` records operation, contributor IDs, old/target groups, reason and actor. No fuzzy auto-merge, cross-source salary/location union or invented authoritative fact is introduced.

Public display/API/notify security-barrier views enforce the latest effective review, matching accepted observation/run/revision, current freshness/open/validation/classification/Canadian eligibility, supported operation/fields, safe application/source links and attribution. Synthetic rows always fail. Optional denied facts become null/empty instead of leaking private source fields; compensation requires permitted locations. More than 20 child locations/compensations denies that representation rather than silently truncating it.

Catalog search first applies every filter to each allowed representation, then chooses one representative per job (best rank then posting ID for text search; title then posting ID for browse). Detail chooses the same current matching representation. An independent contributor may keep a grouped job visible after another source is withdrawn. Every returned field belongs to its one chosen source. No representative is cached or permanently canonicalized.

## Public search filter and API contract

- `GET`/`HEAD /`, `/jobs/<positive_job_id>/`, `/api/v1/jobs/`, `/api/v1/jobs/<positive_job_id>/`. Public job operations accept no mutation/ingestion/admin action. Account routes are separate.
- Search keys: `q` (≤256 characters), `location` (≤128), `work_model`, exact `seniority`, `min_salary`, `max_salary`, uppercase three-letter `currency`, `period` (hour/day/week/month/year), `basis` (explicit/predicted/any; default explicit), `sort` (recommended/newest/title; default recommended), signed `cursor`. Search/filter conditions are ANDed.
- Plain full-text terms all match across title/employer/description, using PostgreSQL simple-config weighted vectors A/B/C. Recommended sorts by rank descending for keywords, otherwise title; title sorts alphabetically; newest sorts by first index observation descending with nulls last. Posting ID breaks ties. Source publication and index observation dates remain distinct. This is not a real-source relevance-quality claim.
- Location is a literal case-insensitive substring of supplied original text/city/region/country. Work-model and location must match the same office. Unknown work model can match no locations only when location is blank. No free-text country or remote eligibility is inferred by filters.
- Salary filtering activates when amount/currency/period is supplied; selecting evidence basis alone does not require every browsed job to have salary. Amount bounds are nonnegative decimal strings with at most 12 integer/two fractional digits, inclusive overlap. Bounds require currency and period; no exchange-rate/pay-period conversion. One unknown bound is open-ended; wholly unknown amounts do not match. Predicted amounts are excluded from salary filtering unless selected. Location-linked salary must belong to the matching office; posting-wide salary applies across offices. Unknown salary scope is not treated as posting-wide under office filtering.
- Pagination returns 20 jobs. Signed next/previous keysets expire after 24 hours and bind the complete normalized search, sort and demo/display/API consumer context. Changing filters or sort starts a fresh page; altered/expired/wrong-context tokens return 400. PostgreSQL float4 ranks are widened to double precision before transport so tied ranks round-trip through cursors without dropping later results. HTML additionally attempts a distinct matching-job count within the permitted display/index view under a 1.5-second statement timeout; if unavailable, it shows returned rows/pagination without guessing a total. The JSON list contract does not add a total count.
- List JSON is `{"jobs":[...],"next_cursor":"...","previous_cursor":"...","parameters":{...}}`; detail is `{"job":{...}}`. Payload allowlists contain job identity, current public source facts/labels/timestamps/link/attribution, location dictionaries and decimal-string compensation with visible location context. List includes ≤260-character `description_excerpt`; detail includes permitted `description_text`. Source/posting/run/authorization/child database IDs, evidence, source credentials and review metadata are not serialized.
- `GET`/`HEAD /locations/?q=` offers up to eight distinct supplied location labels for a 2–128-character query, using display/index-permitted, field-redacted rows and a fresh visibility recheck. Shorter queries return no suggestions; unavailable suggestions do not prevent free-text location search. API-only permission is insufficient; no API permission is required for display/index suggestions. This endpoint uses the browse request budget and no-store JSON.
- `X-Jobindex-Fragment: search` or `detail` selects the corresponding HTML fragment, not another permission operation. The full HTML fallback remains available. HTML `job` selects a matching detail panel and is not part of the API payload or cursor-bound search parameters. Saved-job controls expose only the authenticated owner's state after the same visibility checks.
- HTML/JSON reads are no-store. Snapshot reads are followed by fresh visible-row comparison; withdrawal/redaction/content changes fail the whole response closed with generic 503. Missing/hidden detail is 404; invalid search 400; wrong method 405. Request-budget denial is 429 with Retry-After; infrastructure failure is generic 503. Rechecks cannot recall already transmitted bytes.
- Per-minute database-backed request budgets are 120 browse / 60 API / 20 account requests per authenticated user or socket/trusted-proxy client principal. Sensitive account actions also have bounded hourly IP/email limits. The exact proxy peer must be trusted; arbitrary forwarded headers do not choose the caller.

## Personal data and mail contract

`accounts.User` stores canonical unique email, password hash, verification time, alert opt-in (false by default) and unsubscribe nonce. Account creation/verification, login/logout, password reset/change and deletion require server-side validation/CSRF as applicable; capability GETs show confirmation, not a mutation. Password reset binds current password state and invalidates sessions. Saved jobs reference grouping IDs; saved searches store normalized parameters/name and their own false-by-default alert opt-in. Every owner operation filters by the authenticated user.

Only active verified globally opted-in users and opted-in subscriptions enter notifier's minimized recipient/subscription views. New-job matching additionally requires both first observation and explicit source publication after subscription creation, current notify/index rights and current filters. Unknown source dates are excluded; no historical flood is invented. A unique subscription/job ledger prevents normal duplicate enqueue, with a durable UUID outbox and bounded leases/retries/expiry.

Before sending/retrying, notifier locks user/outbox and rechecks nonce, account, subscription, consent, current public fields and source rights. Changed retry request identity/content cancels instead of sending stale data with an old idempotency key. Mailpit captures SMTP locally; Resend's HTTPS adapter uses stable idempotency keys in production. Resend configuration/domain/real delivery are still launch inputs. SMTP cannot guarantee exactly-once provider acceptance after crash; accepted is not delivered, and unsubscribe cannot recall accepted mail.

Web and notifier use different process keys and share only a separate unsubscribe signing key with no web-key fallback. Unsubscribe GET confirms; explicit confirmation/one-click POST disables global alerts and cancels queued future sends. Account deletion purges owned saves/queued mail/account state. Terminal outbox recipient/body/metadata are scrubbed; remaining minimal audit and encrypted backup retention require operated policy. No résumés/applications or user-controlled callback URL is collected.


## Accepted decision: source identity versus job identity

**Use separate `Job` and `SourcePosting` records, as approved by the owner.** A job is the grouping identity; a source posting is one provider/tenant's independently attributed representation. Keep content and evidence on the source posting rather than copying a supposedly authoritative title, salary or description onto the job.

| Alternative | Benefit | Cost and risk |
| --- | --- | --- |
| Separate job identity and source postings, accepted | Preserves conflicting evidence and attribution; source refreshes do not redefine grouped identity; supports exact operator grouping and saved-job references without replacing source keys | One extra relation; representative choice remains per-request, never a merged field union |
| Source postings only until M2 | Smallest first persistence model; no grouping relation yet | Canonical identity must be introduced later, with a migration and revised references; does not by itself address cross-source grouping |

The synthetic importer still creates one job per source posting without matching titles/employers/URLs. The separate integrated operator grouping and per-request public representation contracts are above; similar titles alone never prove identity.

ADR 0006 remains the identity decision; ADR 0008 records the original synthetic slice. The sections below describe its shared facts and private/synthetic entry points, not the limits of the integrated product.

## Implemented relationships

- One `SourceScope` has many reviewed `SourceAuthorization` revisions and many `IngestionRun` records.
- One `SourceScope` has many `SourcePosting` records. A posting belongs to exactly one `Job`.
- One `Job` can eventually group multiple source postings; the first slice creates only singleton groups.
- One `SourcePosting` has zero or more `PostingLocation` and `PostingCompensation` records.
- Runs record which authorization revision, normalizer version and classification policy were used. Each accepted posting identifies its latest valid run.

These seven entities are implemented in [`postings/models.py`](../postings/models.py), with generated schema and explicit PostgreSQL guard migrations in [`postings/migrations`](../postings/migrations/). No public API is defined by their Python field names.

### Source scope and authorization

| Entity | Persisted data | Constraints and ownership |
| --- | --- | --- |
| `SourceScope` | Internal ID; stable scope key; kind `synthetic` or `live`; provider; employer/tenant/feed identity; region where relevant; private operational enabled/paused state | Unique scope key. A platform name or domain is not a sufficient scope. A global tenant and an EU tenant must not collide. Changing a fetch URL does not automatically create a new identity or grant access. Registry changes require private authorization; workers cannot approve their own scope. |
| `SourceAuthorization` | Scope; revision; review status; decision/evidence references; reviewed resource and method; permitted actions/fields; attribution/link requirements; retention/removal policy references; review validity conditions; approving role and decision time | A private, immutable reviewed revision with later suspension/revocation recorded explicitly. No tokens, private correspondence or secret-bearing URLs. An approval revision is not effective merely because it exists: current suspension, expiry and withdrawal also govern. No default quotas or retention durations. |

An effective live permission check must cover the actual tenant, method, destination, operation, field set and purpose. A permission to retrieve does not imply permission to retain, index, display, export or cache. Source-specific numeric limits and retention schedules must be approved before activation, not inferred from missing values. Evidence references may point to restricted records; their contents are not copied into public documentation or job responses.

A synthetic scope is explicitly local test data, **not a fabricated approved source**. Its fixture path is not an HTTP endpoint, and it cannot be changed into a live approved scope by toggling an enabled flag. Live and synthetic entry points must remain distinguishable, with synthetic execution restricted to a disposable local dataset. Neither kind is authorized to discover or fetch arbitrary URLs.

### Job and source posting

| Entity | Persisted data | Constraints |
| --- | --- | --- |
| `Job` | Internal grouping ID; creation time | No synthesized employer/title/description/salary. IDs are not source IDs or application URLs. No personal data or saved-job tables in this slice. |
| `SourcePosting` identity | Internal ID; scope ID; opaque external ID; job ID | Unique `(scope_id, external_id)`. An external ID is preserved as an opaque source value, not case-folded or parsed as a number without an approved source contract. No URL-as-identity fallback. |
| `SourcePosting` facts | Employer display name; title; plain-text description or permitted snippet plus content kind; source page URL where supplied; application URL and link kind; work-authorization/sponsorship statements; source publication/update timestamps | Employer name is not a globally resolved employer identity. Snippets are not labeled full descriptions. A tracking/aggregator URL is not labeled a direct employer application link. Missing optional facts are null rather than invented. Facts are replaced only by a valid complete record, as described below. |
| `SourcePosting` derived decisions | Geographic eligibility; technology-role classification; seniority; evidence references, explicit/inferred basis, policy version and evaluation time for derived values | Keep geographic eligibility `eligible`, `ineligible` or `unknown`; technology-role inclusion `included`, `excluded` or `unknown`. Unknown is not false, zero salary or a guessed country. Classifications cannot serve as their own evidence. |
| `SourcePosting` processing and lifecycle | Source state `open`, `closed` or `unknown`; current validation state; first/last valid observation times; last content-change time; content revision; latest valid run; latest applied observation ordering marker | Closure, validation, eligibility, permission and freshness are different dimensions. A successful request alone does not prove a role is open. Source-specific open/closed meanings require an adapter contract. |

Mandatory facts for accepting a new posting: a validated scoped external identity, nonblank title and employer display name, permitted nonblank description/snippet, and a safe supplied application destination. Missing location may be accepted as unknown geography, never guessed Canadian eligibility. A provider unable to supply the required minimum needs a reviewed contract change, not fabricated values or an adapter-specific bypass.

Store source HTML only if separately approved; initially prefer plain text. HTML-to-text normalization is source parsing, not permission to execute markup, fetch embedded resources or retain the original HTML. Application and attribution links are independently validated web-navigation values; storing a link does not authorize a server-side request to it. Source text remains untrusted in operator previews as well as public views.

### Locations and compensation

| Entity | Persisted data | Meaning and invariants |
| --- | --- | --- |
| `PostingLocation` | Posting ID; source location key or stable normalized ordinal; original location text; nullable city/region/country code; work model `onsite`, `hybrid`, `remote` or `unknown`; geographic restriction evidence | Preserve multiple locations rather than a comma-joined authoritative city. Source-stated location facts remain distinguishable from derived country/work-model values. No geocoding service, coordinates or automatic country inference is selected. |
| `PostingCompensation` | Posting ID; source scope text; nullable location relation; scope kind `posting`, `location` or `unknown`; nullable lower/upper numeric amounts; currency; period; explicit/predicted basis; source evidence | Multiple ranges may coexist. Use decimal amounts, not floating point. At least one bound is required; supplied amounts are nonnegative and a supplied lower bound cannot exceed a supplied upper bound. No conversion, annualization, fabricated currency or averaging. |

A location-linked compensation row must reference a location belonging to the same posting; a location relation is required exactly when scope kind is `location`. Unknown scope does not mean all locations. Missing currency or period prevents a comparable salary claim; it does not discard the original permitted evidence. A predicted range must not become an employer-stated salary. Future filter rules must specify currency, period, prediction and location-scope behavior before these fields become public filters.

A multi-location posting may contain both Toronto and New York. Preserve both; only evidence for the Canadian opportunity establishes geographic inclusion. A remote label is insufficient, and hybrid is not automatically remote. Posting-wide remote-country restrictions and authorization statements must survive normalization even when they do not fit a single office row.

### Ingestion run and diagnostics

`IngestionRun` records scope (and therefore dataset kind), coordinator-issued run key, input digest, normalizer/policy versions, nullable authorization revision, observation/start/finish times, outcome, coverage, committed `next_index`, and accepted/created/changed/rejected/stale counts. `(scope_id, run_key)` is unique. Synthetic runs have no authorization approval.

Outcome is `running`, `succeeded`, `partial`, `failed` or `cancelled`. Coverage starts from the fixture declaration `complete`, `partial` or `unknown`; rejected records force partial coverage. Incomplete declared coverage produces a partial outcome. A running/failed run is not completed coverage regardless of that field's value: inspect outcome, checkpoint and counts together. No coverage value authorizes absence-based closure or claims complete Canadian market coverage.

Retain bounded error codes and counts, not raw payloads, authorization headers, full query strings or source descriptions in diagnostics. If an invalid record has a safely validated scoped identity, its existing posting can be marked invalid without overwriting the last valid facts. If identity itself is invalid, no posting may be guessed from title or URL. Quarantine does not imply a permanent payload archive; raw/quarantined content storage is off by default and needs explicit permission, purpose and retention approval.

## Observation, update and transaction contract

### Identity and ordering

1. Resolve a preconfigured source scope; do not accept scope/authorization changes from source content. The coordinator supplies observation time, run key and ordering metadata. Untrusted source timestamps never determine write precedence.
2. A new valid `(scope_id, external_id)` creates one source posting and one singleton job atomically. A retry cannot create a second pair. Database uniqueness and transaction behavior must enforce this, not a pre-insert lookup alone.
3. A run key identifies exact input bytes and its saved observation/normalizer/policy metadata. Matching terminal replay does not change stored facts, freshness or counters; incompatible reuse is refused. A failed or running run resumes its committed `next_index` with the same bytes; omitted observation time reuses the saved time.
4. A new unchanged valid observation advances last-valid time/run without advancing content revision or last-change time. Source clocks update independently. First observation and job identity never reset. An older stored classification policy is reevaluated on a new accepted observation without claiming changed source content.
5. `(observed_at, run_id)` orders applied observations, including invalid complete updates. Older input cannot overwrite newer facts, validation, classifications or state; it increments stale rather than refreshing. A per-scope session advisory lock refuses competing sessions without retries. This sequential fixture coordination is not a live scheduling/concurrency design.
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

Geography is separate from authorization/sponsorship. A source-stated Canadian location qualifies unless a global country restriction contradicts it; contradiction is unknown. Explicit Canada-remote or worldwide eligibility needs an explicit remote work model. A narrower allowed-country list excluding Canada overrides generic worldwide eligibility; consistent exclusions are ineligible. Vague location text, missing geography and a foreign location without a complete restriction remain unknown. The policy does not geocode, infer countries from city names or interpret free text.

### Role and seniority classification

The owner selected **technical plus adjacent roles at any employer**, not all jobs at technology companies. `postings.classification.classify_role(title, source_seniority_text=None)` uses bounded, anchored role-title rules for explicit technical families plus product management, UX/UI/product design and research, technical program management and technical writing. Employer industry, description keywords, pay, years of experience and immigration statements are not inclusion evidence. Explicit corporate roles can be excluded; unrecognized disciplines, mixed jobs and ambiguous qualifiers remain unknown. Generic engineering leadership, security/QA and graphic design do not establish the selected technical discipline.

Seniority is independently normalized from explicit title/source-level annotations. Supported labels are `intern`, `entry_level`, `junior`, `mid`, `senior`, `staff`, `principal`, `lead`, `manager`, `director`, `executive` and `unknown`; these are not a total ranking across career tracks. Missing/unrecognized annotations, incidental references to senior colleagues and negated experience requirements do not supply a level. Incompatible explicit labels remain unknown with both source references. Associate and Roman numeral grades alone do not imply a level. Product/program manager names a function, not managerial seniority; explicit Senior Product Manager remains senior.

| Original title | Source seniority | Role inclusion | Normalized seniority |
| --- | --- | --- | --- |
| Senior Product Manager | absent | included | senior |
| UX/UI Designer | absent | included | unknown |
| Technical Program Manager | absent | included | unknown |
| Technical Writer | Entry Level | included | entry_level |
| Accountant | Senior | excluded | senior |
| Engineer | absent | unknown | unknown |
| Senior Software Engineer | Junior | included | unknown; conflicting evidence |

Keep original title/source seniority unchanged. Evidence contains separate `geography`, `technology` and `seniority` objects with policy identifiers, reason codes and source-field references, not invented confidence scores. The current combined bundle is `synthetic-classification-v2`; component identifiers are `synthetic-geography-v1`, `technology-adjacent-v1` and `explicit-seniority-v1`. Change the combined bundle whenever component semantics change. Source timestamps remain facts, not classification evidence.

These are original-fixture-verified rules, not a general language/industry classifier or measured live-source precision/recall. Approved real-source examples and adapter interpretation remain prerequisites before live use. Free-text worldwide wording is still not interpreted by the structured geography policy.

### Internal publication eligibility

`postings.publication.evaluate_publication(posting_id, *, operation, fields, now=None)` reads fresh database state and returns an immutable `PublicationDecision`. Supported operations are `display`, `index`, `api`, `notify`; the caller explicitly names fields. It is a per-source-posting point-in-time assessment, **not** delivery, grouping synthesis, a durable token or public serializer. Eligibility requires all of:

- A live, currently permitted scope and approved public fields/link/attribution conditions; synthetic scope always fails public publication.
- A valid current record, an approved open-state/freshness interpretation and no required withdrawal/removal.
- Geographic eligibility `eligible` and technology-role inclusion `included` under approved policies.
- Required safe application/attribution links and permitted description/snippet presentation.
- Source-specific facts only, never a synthesized union across contributors; public representative selection is performed separately as documented above.

The latest authorization revision wins, even when it is suspended, revoked, incomplete, future-dated or expired; never fall back to an older approval. Require a nonblank reviewed method/evidence reference/approver, a decision no later than the accepted observation, and an explicit permission deadline strictly after evaluation. The last valid run must belong to the scope, have succeeded/partial outcome, match the posting's observation time and reference that current authorization. A new approval revision therefore requires an accepted observation under that revision. Unknown seniority alone does not block publication.

The supported reviewed metadata contract is deliberately strict:

| Metadata | Supported meaning |
| --- | --- |
| `resource_scope` | Exactly `scope_key`, `application_hosts` and `source_hosts`. Scope key must match the immutable registry identity; hosts are exact lowercase DNS names, not wildcards. Application hosts must be nonempty. Unsupported resource restrictions deny rather than being ignored. |
| `permitted_actions` | Explicit `store`, `normalize`, `display` and the requested operation. Display rights do not imply indexing or API rights. |
| `permitted_fields` | Every requested field must be explicitly allowed and recognized. Core fields are title, employer name, application URL and application-link kind. Description requires its content-kind label. Private run, permission and classification-evidence metadata are not public fields. |
| `retention.publication` | Exactly `version: publication-v1`, positive integer `max_age_seconds`, `open_state: explicit`, nonempty reviewed `content_kinds` subset of full_description/snippet, and a nonblank `removal_policy_reference`. No TTL/default is supplied. Other retention metadata is not interpreted by this assessment. |
| `attribution` | Exactly `mode: none` for an explicit absence of an obligation, or `mode: source_link` plus bounded plain-text `text`. Source-link attribution requires the permitted/requested safe source URL. Other obligations are unsupported and deny. |

Freshness is `last_observed_at <= evaluation_time < last_observed_at + max_age_seconds`; permission expiry is independently exclusive. Future observations, closed/unknown state, invalid facts, unknown/ineligible geography, excluded/unknown role and old policy fail. The assessment itself does not close, purge or reconcile omitted postings. Numeric source policy values require source-specific human review.

Application and requested/required source links require bounded HTTPS, exact approved DNS hosts and unambiguous valid authorities, without credentials, controls, whitespace, backslashes or IP/localhost destinations. They are navigation values only; this function never resolves/fetches them and is not an outbound SSRF policy. Reviewed full-description/snippet kind must match; no truncation or reconstruction supplies missing rights.

The result exposes only `eligible`, fixed reason codes, current authorization ID, evaluation time, requested fields and a frozen supported attribution obligation. It returns no posting body or private permission evidence. Coarse locations/compensation field names require the explicit projection below, never raw child dictionaries/evidence. Actual website/index/API delivery must recheck/enforce current eligibility, permitted projection, attribution and revision consistency at its delivery transaction boundary. Concurrent withdrawal/removal and index/cache invalidation are not implemented by returning this assessment.

No adapter publish flag bypasses this boundary. Never union one source's salary, another source's location and a third source's application link. The evaluator is per posting; current web/API/notify views and representative selection provide the integrated delivery boundary. The separate readiness runtime still has no private-posting grants.

### Internal permission-filtered projection

`postings.projection.project_posting(posting_id, *, operation, fields, now=None)` reevaluates publication policy and materializes one representation in a PostgreSQL repeatable-read, read-only transaction. It does not accept an earlier decision as authority. Actual identity must be `jobindex_ingest`, or `jobindex_migrator` only on `jobindex_test`; outer transactions are refused. Runtime and ordinary development migration identities cannot read private facts through this service. There is no new role, grant, HTTP endpoint or live ingestion permission.

The frozen result separates **private `decision` metadata** from `payload_json`. A policy denial returns no payload. An eligible result contains fully materialized JSON with exactly two top-level members, `posting` and `attribution`; only explicitly requested and permitted posting fields appear. Never serialize the result/decision wholesale: its authorization ID is private. `ProjectionError.code` provides bounded infrastructure/stored-shape errors without SQL, backend diagnostics or partial payloads.

| Representation | Explicit projected values |
| --- | --- |
| Scalar fields | Recognized scalar names from `PUBLIC_FIELDS`; original text, nullable facts and normalized labels are preserved. Source datetimes use full-precision ISO8601. Description requires its permitted/requested content-kind label; no truncation or inferred full-description rights. |
| `geography` | Only `eligible_countries`, `excluded_countries`, `worldwide` and `restriction_text`; country arrays contain normalized two-letter ASCII codes, worldwide is boolean/null, restriction text is bounded text/null. Extra private keys are omitted; malformed nested types are refused rather than dumped. |
| `locations` | At most 20 rows, stable insertion-ID order, each with `location_key`, `original_text`, `city`, `region`, `country_code` and `work_model`. No database ID, posting FK or evidence. Foreign locations remain foreign, not relabeled Canadian. |
| `compensation` | At most 20 rows, stable insertion-ID order, each with `scope_kind`, `scope_text`, `lower_amount`, `upper_amount`, `currency`, `period`, `basis` and the posting-local `location_key` or null. Exact decimal strings preserve cents; unknown bounds stay null; predictions, currencies and periods are not converted or merged. No database IDs/FKs or evidence. |
| Salary/location dependency | Requesting compensation also requires requested/permitted locations. Otherwise deny `compensation_requires_locations`, rather than disclose unrequested location context or lose salary scoping. Overflowing child counts fail closed; never silently truncate. |
| Attribution | Only supported `mode` and optional plain-text `text`. Source-link mode already requires the safe permitted/requested `posting.source_url`; private review/resource/retention metadata is not copied. |

All projected fields/children belong to one source posting; this private helper does not itself select a representative or synthesize group facts. Run keys/digests/errors, permission evidence, classification/child evidence and observation internals remain private. Positive fictional approvals exist only in disposable tests/smoke data; ordinary synthetic records remain denied.

**This is a consistent snapshot, not a delivery-time permission token.** A content/child/permission change committed during the read cannot produce an old decision joined to new facts. The next call sees the new state. An in-flight private snapshot can still return its old permitted representation after a concurrent withdrawal commits; freshness/permission deadlines can also pass before actual use. Integrated public consumers perform fresh visibility/content rechecks as documented above; never cache or expose this private result as proof that later publication is allowed.

Text remains untrusted plain text, including HTML-looking descriptions. JSON is not safe inline-script content. Current integrated templates escape text, use safe links and enforce attribution; public views/API and fresh delivery rechecks are distinct from this private helper. No real source, operated deployment or quality/performance acceptance follows from private projection.

## Implemented synthetic-ingestion path

After the [local setup and capability launcher](local-development.md#initialize-schema-and-synthetic-scope), bootstrap the fixed enabled scope `synthetic:canada-tech:v1` using the protected migration identity. It has provider `original-fixture`, tenant `local-demo`, kind `synthetic` and no permission approval. Matching bootstrap is reusable; paused/mismatched scopes are refused without repair. Scope kind/key/provider/tenant/region cannot be rewritten into another identity.

### Original executable fixtures

| File | Deliberate behavior |
| --- | --- |
| [`original-baseline.json`](../postings/fixtures/synthetic/original-baseline.json) | Three fictional valid postings: Canadian/foreign locations, location-linked explicit/predicted compensation, Canada-remote and unknown remote geography |
| [`original-replacement.json`](../postings/fixtures/synthetic/original-replacement.json) | One complete replacement, declared partial coverage; changes facts and removes optional facts/children |
| [`original-invalid.json`](../postings/fixtures/synthetic/original-invalid.json) | Three rejections: known invalid complete update, summary non-overwrite and unsafe destination; no invented new posting |
| [`original-classification.json`](../postings/fixtures/synthetic/original-classification.json) | Seven fictional technical/adjacent, corporate, ambiguous and conflicting-seniority examples; no supplied derived labels |

All content is original and fictional, without real contacts or downloaded job data. Synthetic HTTPS navigation hosts end in `.invalid`. The command never fetches them, resolves source hosts or accepts a URL/path as a fixture argument.

In the PowerShell session containing `Invoke-JobindexCapability`, run:

```powershell
Invoke-JobindexCapability ingest @("ingest_synthetic", "original-baseline.json", "--run-key", "demo-baseline")
Invoke-JobindexCapability ingest @("ingest_synthetic", "original-baseline.json", "--run-key", "demo-baseline")
Invoke-JobindexCapability ingest @("ingest_synthetic", "original-baseline.json", "--run-key", "demo-refresh")
Invoke-JobindexCapability ingest @("ingest_synthetic", "original-replacement.json", "--run-key", "demo-replacement")
Invoke-JobindexCapability ingest @("ingest_synthetic", "original-invalid.json", "--run-key", "demo-invalid")
```

On a fresh dataset, the first command creates three postings/jobs; its exact replay returns the same run/counts. A new unchanged observation creates none and changes no content revision. Replacement reports one change and a partial outcome; invalid input reports three rejections and preserves last-valid facts. Summary JSON contains run ID/outcome/coverage/checkpoint/counts, never posting bodies. Record rejection is a completed partial run, not a command-level exception. Reuse a run key only for its identical snapshot; use a new key for a new observation. Optional `--observed-at` must be timezone-aware ISO8601 and comes from the coordinator, not record content.

For the role/level demonstration, run `Invoke-JobindexCapability ingest @("ingest_synthetic", "original-classification.json", "--run-key", "demo-classification-v2")`. On a fresh dataset it accepts seven records with the decisions shown above. Exact replay reuses the run. On retained data, do not reuse a run key saved under the older geography-only policy: the compatible-metadata check intentionally refuses it. Use a new observation/run key to reevaluate unchanged facts under the new bundle without changing content revision; do not reset the database or rewrite old run metadata.

The fixtures-only `.gitattributes` rule pins JSON line endings to LF even when Windows Git enables automatic CRLF conversion. Checkout must not silently change the bytes identifying an existing run. Actual file edits still require the same exact-byte replay check; the importer does not normalize away a mismatch.

### Input and resource contract

The UTF-8 JSON envelope has exactly `schema_version: 1`, `coverage` and `records`. Limits: 256 KiB bytes, 100 records, nesting depth 8, and 20 locations/20 compensation rows per record. Duplicate JSON keys, nonfinite numbers, invalid UTF-8, unknown keys and unsupported schema versions are rejected. Fixture arguments must be lowercase basename slugs ending in `.json` under the fixed repository fixture directory; paths, URLs, streams, symlinks and nonregular files are refused. Reads are bounded even if a file grows.

Each record declares `record_kind: complete` and supplies nonblank opaque `external_id`, employer, title, description, content kind, application URL and application-link kind. Required wire names and optional source facts are shown in the executable fixtures. Missing optional facts replace old values with null/empty/unknown; summary records cannot overwrite facts or validation. Input may not supply source scope, observation time, derived labels or publication authority.

Bounds: external ID 200 characters, employer 240, title 300, description 20,000, original location 2,000, auxiliary text 4,000 and navigation URL 2,048. Location keys are unique within a posting. Country/currency codes are source-stated ASCII letters, uppercased without country inference. Source timestamps require a timezone. URLs require HTTPS, a valid `.invalid` host and no credentials, whitespace/control characters or backslashes; they are stored navigation values only.

Salary amounts are finite, nonnegative exact decimal values fitting `Decimal(14,2)`, with at least one bound and ordered endpoints. Excess precision, including extra fractional zeroes, is rejected rather than rounded. No currency conversion/annualization occurs. A location salary must reference that record's location; the database additionally enforces same-posting ownership. Missing currency/period remains unknown; predicted values remain labeled.

### Transactions and interruption recovery

The shared internal service is `postings.ingestion.ingest_fixture(scope_key, run_key, payload: bytes, observed_at=None) -> IngestionRun`; it is not an HTTP endpoint. It requires PostgreSQL, an enabled synthetic scope and actual `jobindex_ingest`, or `jobindex_migrator` only on the explicitly disposable `jobindex_test` database. Every live scope is refused even if an approval row exists.

Acquire a per-scope session advisory lock without retries; check pause state after acquisition and at each record boundary. Within each record transaction, write the job/posting, replacement children and run checkpoint/counters together. A failure rolls back that record, preserves earlier commits and records only a bounded interrupted diagnostic if the connection still works. Process death may leave outcome running; matching input resumes the last committed index. Always release the session lock, or close the connection if unlock fails.

No payload archive, automatic retry, scheduler, fault-injection CLI flag, absence expiry, duplicate matching or source adapter is added. Role/level decisions and the internal eligibility assessment do not publish anything: the runtime still has no private-posting grants or job routes. Destroy only an owned disposable demonstration dataset, never an unrelated volume.

### Private operational status

`synthetic_status` reads only committed metadata for the fixed `synthetic:canada-tech:v1` scope. Use the existing ingestion capability and [local command examples](local-development.md#inspect-committed-synthetic-run-status). A missing scope is refused without bootstrap; a live scope is refused regardless of permissions. Paused synthetic scopes remain inspectable and are never repaired or enabled.

| Contract | Behavior |
| --- | --- |
| Selection | Latest run IDs descending, independent of observation timestamps; default page size 20, explicit `--limit` from 1 through 100. `--before-id` is a positive PostgreSQL bigint exclusive cursor; alternatively `--run-key` is an exact case-sensitive bounded key of at most 120 characters. The selectors cannot be combined. |
| Pagination | `next_before_id` is the last returned ID only when another row exists; otherwise null. Newer inserts do not repeat earlier pages. Each request takes a fresh snapshot; the command does not freeze history across pages or prevent deletion by another authorized process. |
| Output | One JSON object with transaction `snapshot_at`, fixed scope key/enabled state, runs and optional next cursor. Each run contains `run_id`, stored outcome/coverage, observed/started/finished timestamps, normalizer/policy versions, total/checkpoint and accepted/created/changed/rejected/stale counts. Datetimes retain ISO8601 precision; unfinished timestamps remain null. |
| Omitted | Coordinator run keys, input digests, raw diagnostics/error maps, permission evidence and all posting facts, bodies, locations, compensation and URLs. The exact lookup key is not echoed. |
| Transaction | PostgreSQL repeatable-read, read-only transaction; actual server identity must be `jobindex_ingest`, or `jobindex_migrator` only on `jobindex_test`. Reject an outer transaction. Scope and runs come from one coherent snapshot; no advisory/row lock, write, resume or freshness refresh occurs. |
| Errors | Bounded developer-controlled codes for invalid selection, missing scope/run, wrong identity/scope and database failure; no copied input, SQL or backend connection details. |

This is stored progress, **not a worker heartbeat, health check or recovery decision**. Process death can leave `outcome: running` and a committed checkpoint; even complete declared coverage does not mean all records were processed. `snapshot_at` is the database transaction timestamp, not source observation or worker activity. The command cannot prove that matching replay bytes or a compatible normalizer/policy are available. Resume remains a separate exact-input ingestion operation.

The existing ingestion credential still has its previous dataset write privileges: a read-only command transaction is not a new read-only database role. No grants, HTTP surface, scheduler, live-source authority or operated monitoring service are added.

### Private synthetic full-text search

`synthetic_search QUERY [--limit N]` is an original-data diagnostic, not a public publication/search path. It searches only the enabled `synthetic:canada-tech:v1` scope with `kind=synthetic`, `provider=original-fixture`, `tenant=local-demo` and null region. A missing, paused or mismatched scope is refused; no caller can select another scope. It does not bootstrap, approve, repair or enable anything.

| Contract | Behavior |
| --- | --- |
| Query | Nonblank, UTF-8-encodable text without NUL, at most 256 characters. PostgreSQL `plainto_tsquery` with `simple` configuration requires all parsed terms. Case folds lexemes; punctuation follows PostgreSQL's parser. Quotes, `OR`, `-` and SQL-looking text are not accepted as tsquery/web operators. No stemming, accent folding, fuzzy/prefix/synonym search or location/salary filters. A query with no lexemes returns no matches, never all rows. |
| Search and order | Build weighted vectors from title A, employer B and description C at read time; PostgreSQL default rank weights D/C/B/A are 0.1/0.2/0.4/1.0. Sort rank descending, posting ID ascending. This defines the private demonstration's ordering, not an approved public relevance policy. No stored vector, GIN index, migration, cache or performance target. |
| Inclusion | Persisted current-policy facts must be valid/open, Canadian-eligible and role-included. Unknown/conflicting seniority alone is allowed. Require a singleton job across all scopes and latest valid run in the same scope, succeeded/partial, with observation equal to last observation and not in the future. Do not infer closure from absence, expiry from age or source health from run state. |
| Result bound | Integer `--limit` 1–100, default 20. Read at most N+1 result rows, return top N and truthful `has_more`. No offset/cursor paging or total count; `has_more` is not a continuation token. Database work remains under the existing three-second statement timeout; output limits do not bound rows scanned/sorted. |
| JSON | `synthetic: true`, fixed `scope_key`, database `snapshot_at`, `results` and `has_more`. Each result contains only `posting_id`, `external_id`, title, employer, content kind, seniority and numerical rank. No description body, URLs, run keys/digests, evidence, authorization metadata or query echo. Text is untrusted plain data, not HTML or terminal markup. |
| Access and consistency | Same actual ingest/test-only migration identity boundary as private status; PostgreSQL repeatable-read/read-only transaction, no outer transaction, no producer/advisory lock. Matching/ranking/selection use one snapshot of current facts, without a separate index to go stale. Later calls see committed content, invalidation, closure and pause changes; in-flight snapshots do not cancel on concurrent changes. |
| Errors | Developer-controlled query/limit, scope/identity/transaction/PostgreSQL and database-unavailable codes. No partial JSON, copied input, SQL or connection diagnostics. No write, run resume, observation refresh or transaction-mode leak. |

The public evaluator/projection still **denies every synthetic posting**. This private command deliberately uses the existing persisted geographic/role/validation/open-state facts without calling that live-only evaluator or inventing authorization metadata. It does not prove live rights, public index/display field permission, freshness policy, real-source quality or candidate-facing filter/relevance semantics. See the [local recipe](local-development.md#search-original-synthetic-postings-privately) and [historical private-search PR](https://github.com/AlmisAli/jobindex/pull/7).

### Local-only synthetic browser read model

The separately approved browser uses `jobindex_demo` and the unmanaged `SyntheticDemoPosting` read model over `postings_synthetic_demo`, not the seven writable domain tables. The migration-owned PostgreSQL security-barrier view restricts direct SQL as well as HTTP to the exact enabled original scope and current valid/open, Canadian-eligible, included-role, singleton and matching succeeded/partial observation facts used by private search. Future observations and more than 20 location or compensation children are withheld. The SQL policy version is pinned by migration: a classification-policy bump requires a replacement view migration before those newly classified rows appear.

Only title/employer/plain description, content kind, seniority/source-level and authorization text, fixture timestamps, and explicitly whitelisted location/compensation facts are exposed. Foreign locations, unknowns, predicted/explicit basis, one-sided ranges and exact decimal strings retain their meaning. No raw evidence/geography, URL/application destination, external identity, scope/run metadata or permission record is exposed. The normal runtime cannot select the view; demo cannot read its base tables or migration history, mutate data, use sequences or assume another role. The opt-in SQL is explicit after migration and never rotates an existing password.

`GET /` browses at most 20 rows ordered by title/ID, or accepts `q` using the same 256-character validator and shared plain `simple` A/B/C PostgreSQL ranking as the CLI. Blank means browse; punctuation without lexemes means no matches. The optional browser filters below restrict eligible candidates before ranking and the 21-row sentinel read. One sentinel indicates more results, not a total or continuation token. `GET /jobs/<posting_id>/` resolves only current view rows; hidden/missing rows return 404, including after invalidation, closure or pause. There is no salary filter, pagination, public API, active application link, third-party asset, script or outbound source request.

Each data request uses a fresh repeatable-read/read-only snapshot with actual `jobindex_demo` (test-only migrator exception on `jobindex_test`); later requests see committed changes, while in-flight snapshots do not cancel on concurrent pause/update. Only GET/HEAD is served, malformed queries/filters return 400 and unavailable data returns a generic 503. Separate loopback/Host checks, escaped templates, a local-only stylesheet, restrictive CSP and `no-store` apply to the demo surface. Search/filter state is visibly retained in the form/result/detail/back links and browser history, not request logs; do not enter personal or secret text. Snippets are not reconstructed, fixture observations are not vacancy freshness, and every page identifies the data as fictional.

#### Synthetic browser filter semantics

All parameters are optional; an empty value means no restriction. Every active filter combines with the other filters and plain full-text search using AND. Filtering stays within `postings_synthetic_demo`; it neither expands eligibility nor grants access to private tables.

| Parameter | Contract |
| --- | --- |
| `location` | UTF-8-encodable text without NUL, at most 128 characters before stripping surrounding whitespace. Case-insensitive **literal substring** of a supplied location's `original_text`, `city`, `region` or `country_code`. No regex/wildcard operators, accent folding, geocoding, abbreviation expansion or remote-country inference. Foreign offices can match on an already Canadian-eligible posting. |
| `work_model` | Exactly `onsite`, `hybrid`, `remote` or `unknown`. With location text, both predicates must match **the same location entry**. On the baseline, Ottawa + hybrid matches Aurora, while Ottawa + onsite does not match its Boston onsite office. Unknown matches an explicit unknown model, or an empty location list only when location text is blank. Missing facts never satisfy a known model or a supplied location. |
| `seniority` | Exactly one current classification: `intern`, `entry_level`, `junior`, `mid`, `senior`, `staff`, `principal`, `lead`, `manager`, `director`, `executive` or `unknown`. Levels/tracks are not collapsed into a range. Unknown includes missing/conflicting evidence and is not a real career level; source-level text is not reinterpreted by the filter. |

Invalid enum values, excessive lengths, NUL and malformed UTF-8 return 400 rather than silently broadening results. GET form submissions and encoded result/back links retain all selected state. **Clear filters, keep search** removes only the three filters. Detail parameters preserve navigation context, not an additional authorization predicate: a currently eligible row can still be opened directly even when it does not match that context. The private search CLI is unchanged and has no structured filters.


This is a local original-data demonstration, not an exception to the live-only evaluator/projection: both still deny synthetic publication and no source approval is created. See the [launch recipe and exercised limits](local-development.md#browse-the-original-synthetic-postings-locally).


### Behavioral acceptance examples and coverage boundaries

PostgreSQL regressions and actual CLI/process-death/policy scenarios exercise the synthetic invariants below. Fictional future-live policy metadata is constructed only in disposable test/smoke transactions, not bootstrapped as real approval. Live withdrawal/removal and public search/detail/API enforcement remain future gates, not executed outcomes. Use controlled T1 < T2 < T3; synthetic rows stay nonpublic.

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

This implementation adds no raw-body archive, posting-version history or indefinite quarantine. Current facts, evidence, authorization metadata, run diagnostics and backups need approved retention/removal rules before any live or operated persistence. Original repository fixtures and their disposable output are not a real-source retention precedent.

A required purge must remove the affected source contribution, its child rows, any copied public representation/index/cache/export, and other material required by the approved removal policy. Do not delete another source's independently permitted contribution merely because it shares a job. Nor may grouping preserve withdrawn source facts by copying them to the job. With no personal features or other references in the first slice, an empty unreferenced job can be removed; future saved-job/deletion behavior needs its own approved policy. Backups and minimized audit evidence require their own treatment, not a promise of instantaneous physical deletion everywhere.

The configured ingestion identity reads registry/authorization metadata and mutates only the five local ingestion-data tables; it cannot approve/enable a scope or alter schema/grants. The normal readiness web identity reads migration metadata only, not private facts or diagnostics. The separate local demo identity reads only its synthetic view. This is disposable-dataset capability separation, not live source-row/RLS isolation or a tested personal-data boundary; no account/saved/alert tables exist.

## Traceability and implementation gates

| Requirement | Design coverage | Evidence required after implementation |
| --- | --- | --- |
| FR-01; SEC-002, SEC-006, SEC-018, SEC-019 | Scoped identity, separate authorization revisions, field/retention gates, synthetic/live separation | Actual authorization denial, role denial, field minimization and deletion scenarios |
| FR-02, FR-04; NFR-04; SEC-012, SEC-013 | Source facts, multi-location/compensation, unknowns, safe plain text and link kinds, separate timestamps | Stored representation, provenance and unsafe-content/link behavior |
| FR-03; SEC-015 | Geographic decision/evidence separate from technology, work authorization and sponsorship | Approved eligibility examples plus consistent public exclusions when that surface exists |
| FR-05; SEC-016 | Composite uniqueness, per-record transaction, replay/ordering contract, honest partial runs | Actual repeated/changed/failed synthetic persistence; interruption proof, not mocked database echoes |
| FR-07, FR-08, FR-09, FR-11, FR-17 | Explicit source lifecycle/expiry, operator grouping with provenance, public search/filter/UI/API and source discovery contracts above | Fictional scoped-role/SQL/browser regressions and smoke evidence in local development; source-specific legal/quality/load acceptance remains external |

The owner approved the original synthetic/classification slices and subsequently authorized consolidated product implementation. Current runtime/CLI/browser/mail/TLS/recovery evidence is in [local development](local-development.md#integration-verification-evidence). Exact source rights/semantics and permitted examples, actual host/egress/secrets/provider/retention configuration and agreed quantitative targets remain [launch gates](roadmap.md#remaining-launch-gates).

Synthetic persistence/private helpers and fictional approval metadata never imply real source permission or production acceptance. Integrated implementation contracts above supersede the former future-work notes without changing historical ADR scope.

## Historical design issue brief — not created on GitHub

- **Title:** Propose source-neutral posting identity and a synthetic-ingestion contract.
- **Outcome:** A reviewable schema proposal and future behavioral acceptance cases, sufficient to choose the identity model before implementation.
- **Dependencies:** Accepted ADRs 0001–0005; requirements/security baseline; initial source evaluation. Live rights are not a dependency for designing original synthetic examples, but remain a hard gate for live ingestion.
- **Scope:** Proposed entities/constraints, provenance and timestamp semantics, update/closure/publication boundaries, network-free demonstration path, permission/retention boundaries and unresolved decisions.
- **Non-goals:** Implementing models, migrations, fixtures, commands, adapters, search, accounts, scheduling, concurrency coordination, CI, infrastructure or source permissions; narrowing the required final product.
- **Acceptance:** Proposal separates accepted requirements from new choices; compares identity alternatives; covers DM-01–DM-14; maintains source rights and safety gates; documentation renders and local links resolve; no runtime or executed-scenario claim.
- **Verification:** Render Markdown and check local links/fragments, parse the illustrative JSON, check synthetic URL/identity/unknown-value consistency, and review the proposal against linked requirements. No ingestion/application/security tests or performance measurements are implied.
- **Review and AI disclosure:** The original proposal was drafted/reviewed by the coordinating AI assistant. The owner subsequently approved identity, runtime and executable synthetic ingestion in ADRs 0006–0008. This historical brief describes the documentation feature, not current implementation limits; current code/verification and AI disclosure are in ADR 0008 and the local instructions. No independent human review, issue number or assistant remote publication is claimed.
