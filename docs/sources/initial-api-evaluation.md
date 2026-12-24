# Initial source API and permission evaluation

Reviewed: 2026-12-24. Status: completed public-documentation evaluation; **no integration is approved or enabled**. Recommendation remains a proposal, not an ADR or source approval.

## Scope and method

Evaluate Greenhouse, Lever and Ashby as potential first ATS integrations, then compare Adzuna's official job-search API because it documents a public-listing use case. Read official API documentation, support material, partner guidance and terms. Two read-only research agents assisted with Greenhouse/Lever evidence gathering; the coordinating assistant reviewed their findings and the primary references used here.

This work did not request live posting endpoints, discover employer tenants, ingest jobs, register accounts, obtain credentials, contact providers, accept a paid plan, or create a GitHub issue. Documentation examples are not production payloads or benchmark fixtures. Published documentation was inspected; response shape, provider behavior and permissions for a particular employer/account were not runtime-tested. No authorization is inferred from search snippets, unanswered GitHub questions, an open endpoint or a repository license.

Read with the [source register](../source-evaluation-register.md), [requirements](../product-requirements.md), [roadmap](../roadmap.md) and [security baseline](../security-requirements.md).

## Comparison and disposition

| Candidate / method | Observed technical fit | Permission finding | Current disposition |
| --- | --- | --- | --- |
| Lever public Postings API, one approved employer | Posting IDs, plain/HTML descriptions, country and multiple locations, work model, optional salary, hosted/application URLs; pagination | Official docs anticipate third-party scraping, but reviewed texts do not establish this project's content redistribution, retention or attribution terms | IN REVIEW / NOT APPROVED; recommended first technical candidate conditional on scoped permission |
| Greenhouse Job Board API, one approved employer | Explicit post ID vs internal job ID, descriptions, office/department metadata, update timestamp, application URL | Official guidance is employer-careers-site oriented; no independent aggregation/content-use grant established; partner applications currently paused | IN REVIEW / NOT APPROVED; viable alternative after source-specific approval |
| Ashby public Job Postings API | Rich location, employment, description and compensation fields | Official partner guidance explicitly says aggregators of this API are not supported | Rejected method for this project; do not implement public-API aggregation |
| Ashby dedicated partner feed | Employer opt-in; JSON/XML; posting and employer IDs; publication/update timestamps; locations and compensation | Documented job-board integration route, but partnership/feed terms and access have not been granted to this project | IN REVIEW / NOT APPROVED; partnership candidate |
| Adzuna official search API | Canadian country selection; search/filter/pagination; descriptions are snippets; returned links are Adzuna redirect URLs | Public free-to-user attributed display has an express permitted use case, but account terms, indexing/retention, general-terms compatibility and product-specific use remain unresolved | IN REVIEW / NOT APPROVED; not a drop-in replacement for the full requested product |

The eight other candidate categories in the register remain unverified. Four platform evaluations do not establish market coverage or exhaust all possible permissions. No ranking here is based on a measured posting count or performance benchmark.

## EVAL-LV-01 — Lever

### Official evidence

- [Postings API documentation](https://github.com/lever/postings-api), Introduction and API Methods: designed to create a company job site; published postings are public and the documentation says they "may be scraped by third parties." This recognizes third-party collection, but does not spell out a license covering independent republication, cached descriptions or this project's public API.
- The same documentation, Get a list of job postings / Get a specific job posting: HTTPS list/detail endpoints, global and EU instances, company/site namespace and `skip`/`limit` pagination. No authentication requirement is specified for these public GET methods; authenticated application submission is a separate operation.
- [Lever Terms of Service](https://www.lever.co/legal/terms-of-service), last updated August 25, 2023; preamble, 1.1, 1.2 and 4.2: describes customer service access/internal use and retained customer-data rights. It does not supply this unaffiliated project with employer-content rights. Do not convert customer-scoped clauses into either a blanket public-GET prohibition or a third-party license.

Documented GET patterns are `https://api.lever.co/v0/postings/{site}?mode=json` and `https://api.eu.lever.co/v0/postings/{site}?mode=json`, plus a posting-ID path for detail. These are documentation patterns, not approved fetch targets. The exact employer/site and hosting region are not selected.

### Data and operating implications

- `id`, title text, category/location information, nullable country, `allLocations`, `workplaceType`, plain/HTML descriptions, `hostedUrl`, `applyUrl` and optional salary fields are documented. Unknown fields remain unknown.
- Prefer source-provided plain text where appropriate, but still treat every field and URL as untrusted. A nullable country or a remote work model is not evidence that Canada is eligible.
- The reviewed public field list does not establish a reliable source-update/closure stream or polling guarantee. Our observation timestamps must not be labeled source publication/update times without source evidence.
- Public list/detail calls have no numeric GET quota established by the reviewed documentation. The documented **2 application POSTs/second** limit applies to submitting applications, not reading postings. It must not be reused as a GET allowance.
- Browser CORS support is described for the employer's domains/subdomains. CORS does not grant data-use rights; server-side fetching is not a way to bypass a permission decision.

### Approval still required

Confirm exact employer/site/region, the rights holder's authority, permitted automated GET scope/frequency, fields/description rights, normalization and local full-text indexing, public display/API exposure, attribution, permitted storage/history/backup retention, expiry/removal and withdrawal obligations. No record of such permission exists. A generic job-board API key or permission to submit applications would not settle these questions.

## EVAL-GH-01 — Greenhouse

### Official evidence

- [Job Board API](https://docs.greenhouse.io/job-board.html), Introduction, Authentication, List jobs and Retrieve a job: exposes an employer's published jobs for career-site presentation. The docs identify application-submission POST as requiring Basic Auth; published-job GET list/detail are documented without that authentication. `content=true` adds descriptions, departments and offices.
- [Greenhouse API overview](https://support.greenhouse.io/hc/en-us/articles/10568627186203-Greenhouse-API-overview), Job Board API: describes exporting employer public job-board data for custom career/application sites and warns that requests may be rate-limited for security/traffic reasons. No numeric public Job Board GET quota is established there.
- [Master Subscription Agreement](https://www.greenhouse.com/master-subscription-agreement), last updated February 1, 2026; sections 1, 2, 3 and 4: customer/internal-use scope, customer-to-Greenhouse data license and customer API fair-use/Order Form limits. These are not an onward employer-content license to jobindex, and they must not be treated as automatically governing every unaffiliated public GET.
- [Integration partner program](https://www.greenhouse.com/integration-partner), How the program works and FAQs: applications are currently paused; official partnership involves qualification/agreement/review and at least one mutual customer. Program membership is not automatically obtained by submission. The pause is a dated observation, not a permanent platform limitation.

Documented list pattern: `https://boards-api.greenhouse.io/v1/boards/{board_token}/jobs?content=true`. No real board token is selected or approved.

### Data and operating implications

- `id` identifies a post; `internal_job_id` identifies the underlying job and can be null for prospect posts. Do not confuse the two when designing source identity or treat prospect posts as ordinary vacancies without a reviewed rule.
- `updated_at`, location text, `absolute_url`, language and employer-exposed metadata are available in documented responses. Office/location text is not guaranteed structured Canadian eligibility.
- Descriptions can contain encoded HTML. Preserve source evidence and choose safe normalization/rendering rather than decoding directly into an active HTML sink.
- No deletion feed, completeness guarantee or numeric GET quota was established by the reviewed texts. Fetch failure/partial response cannot establish that every unseen posting closed.

### Approval still required

Exact employer/board, automated-access compatibility, content rights, permitted fields and transformations, local index/public API use, attribution, retention/deletion obligations and bounded request policy. Partner/customer terms or an employer's enablement alone must not be assumed sufficient for every proposed use. Request a scoped determination through the applicable source/rights-holder route.

## EVAL-AS-01 — Ashby

### Public API: not the aggregator route

[Integration Partners](https://developers.ashbyhq.com/docs/integration-partners), updated December 11, 2026, says: "We don’t support tools that aggregate postings from our Job Postings API." It directs job boards to dedicated partner feeds or the APIs in its API Reference. This is a concrete method restriction; do not implement broad public-API aggregation while claiming that no-key access is permission.

The [public API documentation](https://developers.ashbyhq.com/docs/public-job-posting-api) is framed around an organization's own career page. It documents plain/HTML descriptions, locations, employment/workplace type, compensation options and `isListed`. Notably, `isRemote` is true for both Remote and Hybrid; `workplaceType` distinguishes them. `isListed=false` is documented as direct-link-only, not eligible for a publicly searchable listing. These facts are relevant to evaluation but do not authorize this project to use that endpoint.

### Dedicated partner route

[Dedicated Partner Job Feeds](https://developers.ashbyhq.com/docs/dedicated-partner-job-feeds), updated December 11, 2026, describes a feed provisioned to a partner. Employers enable that partner integration to opt in. The JSON/XML feed is updated hourly and includes posting/employer IDs, employer name, description, employment type, application link, source publication/update times, locations and optional compensation tiers.

Country values in the feed are not guaranteed to be country codes; address fields can be absent. Hourly feed updates are a provider-documented cadence, not a measured end-to-end freshness result or an SLA. A feed snapshot still needs reviewed failure/completeness/removal semantics.

[Ashby Customer Terms](https://www.ashbyhq.com/resources/terms), last updated September 29, 2025, sections 4.1, 4.2 and 5.1, describe customer data/integrations and acceptable use. They do not replace a partner agreement or license this project independently.

### Approval still required

Partner acceptance, specific feed access, permitted employer opt-in scope, publication/indexing/API and retention rights, attribution, refresh/usage limits, removal/termination behavior and any fees. No application was submitted and no feed or credentials were obtained. Do not substitute the public API, broad credentialed account access or another route to evade the partner gate.

## EVAL-AD-01 — Adzuna

### Official evidence

- [API Terms of Service](https://developer.adzuna.com/docs/terms_of_service), Permitted Use / Access and limits / Commercial use / Obligations / Termination: permits a public, free-to-user job website/app displaying attributed listings with Adzuna links without a commercial license. A free key is described as an evaluation tier, not guaranteed ongoing production capacity. Account plans define limits and features.
- The same terms require a commercial license for uses including full job descriptions, listings behind login/paywall, figures derived from the listings, commercial analysis and prospecting. Commercial evaluation is limited to 14 days and does not authorize ongoing work from evaluation data. Attribution/refresh/removal requirements and plan-specific terms apply.
- [General Terms and Conditions](https://www.adzuna.co.uk/terms-and-conditions.html), incorporated by API terms: includes a restriction on accessing the Services to build a similar/competitive product. The page also has separate advertiser/partner programs and terms. The relationship of these clauses to this independent index needs clarification; do not assume the permissive public-display clause resolves every proposed use or silently apply unrelated partner-program terms to an unregistered API account.
- [Overview](https://developer.adzuna.com/overview): account registration yields `app_id`/`app_key`, supplied on requests; JSON should be explicitly selected. No credentials were registered or supplied here.
- [Search documentation](https://developer.adzuna.com/docs/search): responses include source IDs, titles, employer/location, creation time, snippet descriptions, salary fields/prediction flag and `redirect_url`. It explicitly says descriptions are snippets. Some examples use HTTP; the reviewed overview specifies an HTTPS API base. Any later approved implementation must use HTTPS and must not copy insecure examples.
- [Published OpenAPI document](https://developer.adzuna.com/swagger/spec/test2.json), search path country enum: includes `ca`. This is Canadian endpoint metadata, not proof of Canadian technology-job coverage, current live availability or complete market coverage.

### Product and security implications

- A source snippet is not the full description. Do not reconstruct missing text or fetch the employer page without independent authorization.
- Returned Adzuna links are redirect/tracking links, not evidence of a direct employer application URL. Do not silently replace required source links or claim FR-11's direct-application requirement has been met; resolve the product/permission trade-off first.
- Label predicted salaries as estimates if approved for display; never normalize them into an employer-reported salary. Country selection alone does not resolve a remote posting's Canadian eligibility.
- Query credentials can leak through logs, error traces, proxy diagnostics or shared URLs. Keep authenticated retrieval server-side and redact credential parameters; never store real query URLs in this public repository.
- API obligations include source attribution, regular refresh and closed-job removal. The reviewed terms describe a minimum Adzuna attribution size/link; exact local-domain and account-specific rendering requirements need review before UI implementation.
- Search-result windows and filter changes are not authoritative complete snapshots; absence from a result page is not closure evidence.

### Approval still required

Accurate account/use registration; applicable plan, numeric quotas and budget; compatibility with local persistent indexing/search, normalization/deduplication and public API redistribution; precise storage/history/backup retention; source links/attribution; saved-job/login/alert behavior; full-description rights if needed; removal obligations and the general-terms conflict. No account, plan acceptance, paid commitment or authorization exists. Do not use the no-commercial-license display clause as blanket approval for the full product.

## Recommendation and next gate

**Recommend Lever as the first employer-scoped technical candidate, conditional on establishing the actual permissions.** It offers plain descriptions and useful location/work-model/salary fields without requiring application-submission functionality or a new paid service. This is a design recommendation based on documented field shape, not proof of rights, response quality, quota or employer coverage. Greenhouse remains a plausible alternative if its permissions can be established first. Ashby should use its supported partner route. Adzuna needs explicit product/terms reconciliation rather than silently narrowing the application to a snippet/link widget.

Before any source adapter is implemented or enabled, complete the relevant [source evaluation record](../source-evaluation-register.md#per-source-evaluation-template):

1. Identify the exact employer/site or provisioned feed and rights holder; verify authorized automated-access scope.
2. Record permission for fields, transformations, persistent/local full-text indexing, public display/search API and attribution. An employer's content permission does not override platform access restrictions.
3. Agree numeric request/concurrency/retry budgets, credential custody if needed and failure/closure evidence.
4. Approve retention/removal across source records, canonical groups, indexes, caches/history and backups; handle revoked permissions independently from ordinary expiry.
5. Obtain human source/feature approval, then implement required SEC-006 through SEC-016 controls before live requests. Use permitted synthetic data for local development; synthetic tests do not prove an external integration works.

While permission is outstanding, provider-neutral schema design and synthetic normalization/eligibility behavior can be planned as separate features. They do not authorize a source adapter, a live request, or invent absent evidence. No source is marked approved as a result of this report.

## Feature issue brief — not created on GitHub

Title: Evaluate initial job-source APIs and permission gates.

Scope: compare the four named platforms using primary references, document explicit method restrictions and unresolved rights, update candidate status, and recommend a first candidate without ingestion. No account creation, outreach, code, dependencies, infrastructure, paid commitments or remote Git changes.

Acceptance: each material finding has a primary reference and a reviewed date; GET/POST quotas and source/publication permissions remain distinct; unknown facts remain explicit; original product scope and all twelve source candidates remain represented; documentation links/rendering and file scope are checked; report actual verification and make a meaningful local documentation commit under standing authorization.

The GitHub CLI is unavailable and no issue number/URL is claimed. This brief and the source recommendation are not human source approval. Re-review before activation and on changed documentation/terms, permission withdrawal, endpoint/field changes, new destinations or changes in intended use. No review cadence or permission-expiry duration has been approved yet.
