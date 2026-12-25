# Source evaluation register

## Status and purpose

This is a candidate register, not an approved integration list. **No source is approved or enabled.** Greenhouse, Lever, Ashby and Adzuna have an initial public-documentation evaluation; their employer/feed scope, permissions and operating conditions remain unresolved. The other eight categories remain unverified. Documentation findings are not live-endpoint tests, data licenses or authorization to ingest/discover sources.

The [product requirements](product-requirements.md), [architecture](architecture.md), [roadmap](roadmap.md) and [ADRs](adr/) define the proposed product baseline. Prefer official APIs and authorized feeds when a source-specific review establishes that they are available and suitable. No source selection is decided here.

See the [initial API and permission evaluation](sources/initial-api-evaluation.md), reviewed 2026-12-24, for evidence, method restrictions, product trade-offs and a conditional first-candidate recommendation. Status IN REVIEW means research has begun, not that access or republication is permitted.

## Candidate inventory

Each candidate requires its own completed evaluation record. Platforms may have employer-specific tenants, endpoints and permissions; approval of one does not approve all. Repository groups and individual employer pages must be split into exact URLs and separately scoped records during authorized evaluation.

| Candidate | Exact URL / scoped resource | Status | Research and approval evidence |
| --- | --- | --- | --- |
| Greenhouse | [Job Board API documentation](https://docs.greenhouse.io/job-board.html); exact employer/board not selected | IN REVIEW / NOT APPROVED | [EVAL-GH-01](sources/initial-api-evaluation.md#eval-gh-01--greenhouse): documented public GETs; aggregation/content rights and numeric GET quota unresolved |
| Lever | [Postings API documentation](https://github.com/lever/postings-api); exact employer/site/region not selected | IN REVIEW / NOT APPROVED | [EVAL-LV-01](sources/initial-api-evaluation.md#eval-lv-01--lever): conditional first technical candidate; no scoped content/access approval or numeric GET quota |
| Ashby | [Partner guidance](https://developers.ashbyhq.com/docs/integration-partners); no provisioned feed | IN REVIEW / NOT APPROVED | [EVAL-AS-01](sources/initial-api-evaluation.md#eval-as-01--ashby): public Job Postings API aggregation rejected as a method; employer-opt-in partner feed requires approval |
| Workday | Not recorded; unverified | UNVERIFIED / NOT APPROVED | None recorded |
| SmartRecruiters | Not recorded; unverified | UNVERIFIED / NOT APPROVED | None recorded |
| Adzuna | [API terms](https://developer.adzuna.com/docs/terms_of_service); Canadian search supported in published metadata, no account/plan | IN REVIEW / NOT APPROVED | [EVAL-AD-01](sources/initial-api-evaluation.md#eval-ad-01--adzuna): attributed display use documented; snippet/link, indexing/retention, product and applicable-terms constraints unresolved |
| Simplify GitHub repositories | No exact repository, branch or path recorded | UNVERIFIED / NOT APPROVED | None recorded |
| Simplify.jobs | Not recorded; unverified | UNVERIFIED / NOT APPROVED | None recorded |
| Jobright GitHub repositories | No exact repository, branch or path recorded | UNVERIFIED / NOT APPROVED | None recorded |
| Jobright.ai | Not recorded; unverified | UNVERIFIED / NOT APPROVED | None recorded |
| Canada Job Bank | Not recorded; unverified | UNVERIFIED / NOT APPROVED | None recorded |
| Individual employer career pages | No exact employer, domain or page recorded | UNVERIFIED / NOT APPROVED | None recorded |

A GitHub repository and its associated website are distinct candidates. A repository license does not automatically license linked job postings, copied descriptions, employer trademarks or external websites. Access to a public page, an unauthenticated endpoint or a link in a repository does not establish permission to ingest, store or republish its content.

## Per-source evaluation template

Copy this structure into a scoped evaluation record only when evaluation is approved. Use explicit unknowns rather than inferring permission from silence. Do not store access tokens, private correspondence, personal contact details or restricted evidence in the public repository; record an appropriately redacted evidence reference and authorized reviewer access where necessary.

| Field | Required entry before approval |
| --- | --- |
| Record identity and scope | Candidate name, source owner/operator, exact employer/tenant/repository scope, record identifier and proposed purpose. |
| Exact URLs | Canonical source URL; exact API/feed/page endpoints; documentation, terms, license, privacy and attribution URLs; relevant repository revision/path if applicable. Mark each unverified until inspected. |
| Access method | Official API, authorized feed, repository access or specifically permitted page access; authentication requirements; credential custody and approved outbound destinations. Method remains unselected until verified. |
| Content and rights ownership | Who supplies the posting content; whether rights cover the actual descriptions and metadata, not merely adapter code or a repository wrapper; unresolved ownership questions. |
| Licensing and redistribution | Applicable license/terms version and evidence for normalization, indexing, public display, snippets/full descriptions, outbound application links, derivative records and redistribution. Record restrictions and unresolved interpretation. |
| Storage, retention and removal | Whether raw responses and normalized data may be stored; permitted fields, purposes, retention period, update/closure/deletion obligations, backups/caches, and withdrawal handling. Record unknowns explicitly. |
| Attribution | Exact required attribution wording, links, placement, branding restrictions and notice preservation requirements. |
| Automated access permission | Evidence covering the proposed automated retrieval/discovery, frequency, endpoints and use; explicit prohibition or ambiguity; approval correspondence reference if applicable. Public availability is insufficient. |
| Robots and technical restrictions | Relevant robots directives and observation date, plus other access restrictions. Robots rules are technical signals, not legal permission; permissive robots does not grant rights and restrictive signals must not be bypassed. |
| Quotas and limits | Verified rate, concurrency, pagination, daily/account quotas, commercial restrictions and response to rate limiting; authoritative evidence/date. Unknown limits do not mean unlimited access. |
| Data and safety review | Expected personal/sensitive content; minimization and retention needs; untrusted HTML/links, redirects and SSRF risk; validation, provenance and public-display constraints. |
| Product fit | Canadian eligibility evidence available, supported role types/fields, freshness/closure signals and limitations. Do not treat product fit as permission. |
| Evidence record | Exact reference, document title/version, relevant section, retrieved/reviewed date and permitted evidence excerpt or reference. Separate observed facts from interpretations and unresolved questions. |
| Reviewer and dates | Reviewing role or approved public identifier, evaluation date, latest evidence review date, next re-review date or approved trigger, and review rationale. No review date is implied by this template. |
| Decision and scope | UNVERIFIED, IN REVIEW, APPROVED FOR SPECIFIED SCOPE, REJECTED, SUSPENDED or REVOKED; human decision, date and evidence. Approval must identify permitted actions and restrictions, not merely the platform name. |
| Implementation prerequisite | Approved feature/issue reference, unresolved questions, required safeguards and explicit authorization before requests, credentials, adapter implementation or stored content. No issue is implied. |
| Revocation and change response | Stop conditions, responsible role, withdrawal contact/process where authorized, permitted disposition of existing content and downstream copies, and evidence of completion when exercised. |

These fields define what must be researched; they are not a finding that a particular source supports any API or grants any permission. Legal or contractual uncertainty requires an appropriately qualified review rather than an invented interpretation.

## Approval gates

1. **Candidate only:** record a possible source and its provenance. A discovered candidate or URL does not authorize fetching it, following its links or implementing an adapter.
2. **Authorize evaluation:** the human owner approves a bounded research/discovery activity and its access scope. Public documentation review and any network collection must stay within that scope; there is no blanket discovery crawl approval.
3. **Collect evidence:** complete the source record, distinguish facts from unresolved questions, and evaluate permissions, product fit and security. Do not bypass authentication, CAPTCHAs, paywalls, quotas, robots restrictions or other access controls. Missing or conflicting permission blocks integration approval.
4. **Human source approval:** obtain a documented decision covering exact resources, method, content usage, storage, attribution, limits and evidence validity. Approval for research is not approval for ingestion, and approval for retrieval is not automatically approval for redistribution.
5. **Separate feature approval:** propose the adapter or discovery feature with acceptance/security criteria and receive human authorization before implementation or operation. Credentials, deployment, push and merge retain their separate approval gates. Verified local commits follow the owner's standing authorization in the [development workflow](development-workflow.md#standing-authorization-for-local-commits); commit authorization does not grant source rights.
6. **Ongoing re-evaluation:** monitor approved change signals and re-review evidence under the source-specific approved review policy. No cadence is selected here. Evidence that is outdated, unavailable, contradictory or out of scope cannot justify continued access; suspend affected activity pending review.

Automatic discovery may suggest candidates only within an approved discovery scope. It must not auto-promote candidates, inherit permission from a referring repository, or treat an approved domain as permission for arbitrary URLs, employers or subdomains. Security validation of a URL is separate from authorization to retrieve or publish its content.

## Revocation and stale evidence

If permission is revoked, terms materially change, review evidence becomes stale, or an operator requests a stop, suspend affected retrieval and discovery; do not keep retrying under the previous approval. Record the signal and human review outcome without publishing private correspondence. Disable affected schedules and credentials as appropriate to the approved design, and review public display, indexes, raw/normalized data, caches, exports and backups against the applicable rights and retention obligations. Do not assume that stopping requests alone resolves existing-content obligations, or promise deletion capabilities that do not yet exist.

Reauthorization needs current evidence and a new human decision for the intended scope. Preserve an appropriately minimized audit trail of decisions and removal actions where permitted. Until the implementation exists, these are required design behaviors rather than deployed controls.
