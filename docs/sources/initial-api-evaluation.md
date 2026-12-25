# Source API and permission evaluation

Review history: Greenhouse, Lever, Ashby and Adzuna reviewed 2026-12-24; Workday, SmartRecruiters, Simplify.jobs, Jobright.ai and Canada Job Bank added 2026-12-25. The original four findings were not refreshed by the extension. Status: completed bounded public-documentation review; **no integration is approved or enabled**. Recommendations remain proposals, not ADRs or source approvals.

## Scope and method

Evaluate nine named platforms through official API documentation, support material, partner guidance, terms and, where identified, dataset licensing. The original review compared three ATS platforms with Adzuna. The extension covers the five remaining named platforms, not unidentified GitHub repositories or individual employers. Two read-only research agents assisted the original review; three assisted independent documentation slices in the extension. The coordinating assistant reviewed their findings and the primary references used here, including Workday's JavaScript-rendered Developer Guidelines in a browser.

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
| Workday authorized customer integration | Tenant/user-scoped REST and SOAP APIs; security policies and registered clients | Authenticated access is not a cross-employer feed or content redistribution grant; no customer scope established | IN REVIEW / NOT APPROVED; no tenant or undocumented careers endpoint selected |
| SmartRecruiters customer Posting API | Customer career-site postings; documented customer API limits | Published visibility is not aggregation permission; incorporated API policy restricts systematic extraction outside endorsed pathways | IN REVIEW / NOT APPROVED; requires a specifically authorized customer use |
| SmartRecruiters Job Board API | Partner-specific purchased publications, delivery details and publication status | Marketplace partner/key route, not an open whole-platform feed | IN REVIEW / NOT APPROVED; partnership and scoped rights required |
| Simplify.jobs website / user MCP integration | Account-linked assistant search/job tools, not a documented bulk source feed | Terms restrict automated collection and job-database/index creation without the required express authorization | IN REVIEW / NOT APPROVED; website harvesting rejected under reviewed terms |
| Jobright.ai website | No approved job-data API/feed established in reviewed evidence | Terms prohibit automated/nonhuman access and restrict systematic retrieval and redistribution | IN REVIEW / NOT APPROVED; website harvesting rejected under reviewed terms |
| Canada Job Bank outbound XML feed | Direct Job Bank postings; request-based route for qualifying Canadian employment websites | Access eligibility and attribution documented; feed access, operating and downstream-use conditions unresolved | IN REVIEW / NOT APPROVED; no request submitted or feed obtained |
| Canada Job Bank catalogued monthly dataset | English/French CSV resources; mixed direct-employer and contributor provenance | Catalog explicitly assigns Open Government Licence–Canada; covered information has a reuse grant subject to its conditions/exclusions | IN REVIEW / NOT APPROVED; dataset-specific licensed option, not a substitute live/full-description feed |

Nine platform documentation reviews do not establish market coverage or exhaust all possible permissions. Three candidate categories remain unscoped and unverified: Simplify GitHub repositories, Jobright GitHub repositories and individual employer career pages. No ranking here is based on measured posting counts, resource downloads or performance benchmarks.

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

## EVAL-WD-01 — Workday

Reviewed 2026-12-25. Scope: official integration/security documentation and Developer Guidelines, not employer tenants, careers pages or job data.

### Evidence and interpretation

- [REST API Security](https://developer.workday.com/documentation/dan1370797986071/ConceptWorkdayRESTAPISecurity) documents OAuth plus tenant/user domain or business-process security. GET access requires View permission; endpoint access remains limited by the current user's authorized resources. This is not an open cross-employer jobs feed.
- [SOAP API Authentication and Security](https://developer.workday.com/documentation/GUID-4c354bdb-06cd-461d-a632-ea8303beaedb-enHYPHENus) describes registered API clients, OAuth/API Gateway flows and integration-user or initiating-user security, depending on the integration. Published service documentation is not a grant to access another customer's tenant.
- [Developer Guidelines](https://developer.workday.com/terms/developerguidelines), inspected after browser JavaScript rendered the text, require respect for third-party rights (§1.4), documented platform limits (§2), secure external transfer and transparent storage/access (§§6.1, 6.3), data minimization and no circumvention of technical API limits (§6.4), secret protection (§6.6), privacy/least privilege (§7), verification of customer rights to external data (§8.1), and appropriate customer consents (§9.1). The reviewed text does not grant this project a general job-content redistribution licence.

### Disposition and approval still required

IN REVIEW / NOT APPROVED. No employer/customer, authorized integration relationship, tenant, client, credentials, endpoint version or numeric jobs-retrieval budget is selected. Establish both authorized platform access and rights for the actual fields, persistent storage/indexing, normalization, public display/API redistribution, attribution and retention/removal. No authorized route for undocumented tenant careers interfaces was established; none was requested. Additional customer/partner agreement terms remain outside this review.

## EVAL-SR-01 — SmartRecruiters

Reviewed 2026-12-25. Scope: customer/partner documentation and the API policy it incorporates, not API responses or postings.

### Evidence and interpretation

- [Posting API](https://developers.smartrecruiters.com/docs/posting-api) is documented for customer career sites and published postings. It warns that authenticated access with `internal_postings_read` can expose internal postings without enforcing role/access-group restrictions. Authentication must not be mistaken for a public-only data boundary.
- [Customer API Overview](https://developers.smartrecruiters.com/docs/customer-overview) distinguishes customer integrations/API keys from productized Marketplace/OAuth integrations. Some public endpoints need no authentication. Its general limits are **10 requests/second and 8 concurrent requests per individual Customer API user**, with operation-specific exceptions. These are not a Job Board feed quota or permission for third-party aggregation.
- [Job Board API](https://developers.smartrecruiters.com/docs/partners-job-board-api) serves Marketplace job-board partners receiving publications customers purchased for that partner. A partner API key, delivery details and publication status workflow are documented. This is not an unrestricted cross-employer source feed.
- [The SmartRecruiters Platform](https://developers.smartrecruiters.com/docs/the-smartrecruiters-platform) incorporates the [SAP API Policy, v.4.2026a](https://help.sap.com/doc/sap-api-policy/latest/en-US/API_Policy_latest.pdf), with the stated SmartRecruiters substitutions. The policy limits published APIs to documented uses (§1.1), restricts nonpublished/internal interfaces (§1.2), makes endpoint-specific limits applicable (§2.1), and prohibits undocumented uses and systematic extraction outside expressly endorsed pathways (§2.2). It also addresses autonomous/generative-AI API sequencing and prohibits bypassing enforcement through intermediaries (§3). An AI, proxy or third-party collector is not a workaround.

### Disposition and approval still required

IN REVIEW / NOT APPROVED. Select a specifically authorized customer integration or a provisioned Marketplace job-board partnership and its purchased-publication scope. Establish content authority, permitted fields, storage/indexing, public display/API redistribution, attribution, retention/removal and route-specific limits. Do not ingest internal postings or creator/contact data merely because credentials expose them. No partner registration, API key, publication purchase or API call occurred.

## EVAL-SI-01 — Simplify.jobs

Reviewed 2026-12-25. The website and any separately scoped GitHub repository are distinct candidates.

### Evidence and interpretation

- [Terms of Service](https://simplify.jobs/terms), updated August 19, 2026, limit default content use and require express permission for commercial copying, aggregation, display or distribution beyond authorized functionality. The Prohibited Activities provisions on automated means/authorized automated access require authorization for the actual purpose, method and conditions. Public accessibility or absence of technical blocking is explicitly insufficient.
- The same terms restrict automated copying, indexing, caching, downloading and extraction outside authorized access. Creating or maintaining a dataset, index or job database requires prior written permission. Obtaining extracted material through another party does not remove these restrictions.
- [Official MCP help](https://help.simplify.jobs/en/articles/8107058-use-simplify-in-claude-chatgpt-codex-grok-and-gemini-mcp) documents an account-linked OAuth assistant integration for a user's job-search and related tools. Its existence is not a bulk feed, external indexing licence or general redistribution grant. No account was connected or tool invoked.

### Disposition and approval still required

IN REVIEW / NOT APPROVED; website harvesting is rejected under the reviewed terms absent the required authorization. Any future route needs express scope covering JobIndexer's actual retrieval, fields, persistent index/database, display/API redistribution, attribution, retention/removal and limits, plus applicable underlying content rights. No unidentified repository is approved or evaluated by association.

## EVAL-JR-01 — Jobright.ai

Reviewed 2026-12-25. Scope: official service terms, not job-search results or a live integration.

### Evidence and interpretation

- [Terms of Service](https://jobright.ai/legal/service), updated July 29, 2026, provide limited personal/noncommercial or internal-business use and reserve broader copying, aggregation, display/distribution rights (§2). This is not permission to operate this project's public job index/API.
- The terms prohibit automated/nonhuman access (§3). Their Prohibited Activities provisions (§9) restrict systematic retrieval into collections/databases/directories without written permission, data-mining/robot/scraping activity, and job seekers' harvesting or redistribution of job/employer data. Ordinary browser/search exceptions are not an aggregator licence.
- No approved job-data API/feed for JobIndexer was established by the reviewed evidence. No account, permission request, provider contact or data retrieval occurred.

### Disposition and approval still required

IN REVIEW / NOT APPROVED; website harvesting is rejected under the reviewed terms absent appropriate authorization. Establish a written authorized route and content-use scope covering the actual product, fields, storage/indexing, public display/API redistribution, attribution, retention/removal and limits, including underlying source rights where needed. Separately unidentified Jobright GitHub repositories remain unverified.

## EVAL-JB-01 — Canada Job Bank

Reviewed 2026-12-25. Keep three different resources separate: the website/account services, the requested outbound XML feed, and a specifically catalogued monthly open-data dataset.

### Website and XML-feed evidence

- [Job Bank network](https://www.jobbank.gc.ca/network), modified December 1, 2026, offers an outbound XML feed of jobs posted directly on Job Bank. Applicants need an active Canadian Business Number and an established Canadian-audience employment website; job access must be free and without account creation, and each posting must link directly to Job Bank. Access must be requested. The reviewed page does not establish feed schema, numeric quotas, persistent indexing/public API rights or retention/removal terms.
- The same page's option to **send** Job Bank an XML feed is the opposite direction: another board contributes postings. Its noncommercial, unmodified widget option is not a licence to build a local database/index.
- [Employer Terms of Use](https://www.jobbank.gc.ca/termsofuseemployer), modified December 1, 2026, prohibit automated scripts, robots, crawlers, screen scrapers, automated queries and AI access in their user-registration provisions, and describe account suspension for suspected automated access. These are employer terms; do not misquote that clause as identical wording on every public page.
- [Job Seeker Terms of Use](https://www.jobbank.gc.ca/termsofuseseeker), also modified December 1, 2026, permit removal of accounts accessed through automated devices/software/processes. Neither reviewed account route establishes unaffiliated harvesting rights. No account, XML-feed request or website-scraping experiment occurred.

### Dataset-specific licence evidence

- The official catalog record [Job Postings Advertised on Canada's National Job Bank Website](https://open.canada.ca/data/en/dataset/ea639e28-c0fc-48bf-b5dd-b8899bd43072), published by Employment and Social Development Canada, explicitly assigns **Open Government Licence–Canada**. It lists monthly English/French CSV resources and describes direct-employer and external-contributor provenance, including fields such as occupation/title, location, vacancies, wages/benefits, hours, requirements and employment terms; external-source fields can be unavailable.
- [Open Government Licence–Canada v2.0](https://open.canada.ca/en/open-government-licence-canada) grants worldwide, royalty-free, perpetual, nonexclusive reuse of covered information, including commercial copying, modification, publication, adaptation and distribution. This is positive permission evidence, not merely a government-hosting inference. A new provider letter is not inherently required for uses already covered by that licence.
- Attribution is required using the provider's statement and, where possible, a licence link. The licence's fallback wording is: **Contains information licensed under the Open Government Licence – Canada.** Exclusions include personal information, third-party rights the provider cannot license, and official marks/logos; endorsement must not be implied. Noncompliance terminates the granted rights.
- **Initial review scope:** only catalog metadata and the licence were inspected for EVAL-JB-01; no CSV resource, preview or job record was fetched in that review. Metadata alone did not establish exact schema, stable posting/application links, live-current status, full descriptions or closure/removal semantics. The dataset licence does not automatically license different website/feed content or override access restrictions on those services.

### Disposition and approval still required

IN REVIEW / NOT APPROVED. The requested XML feed remains a separate potential route with eligibility, access and downstream-use terms unresolved. The catalogued monthly dataset is a genuine licensed-data option. EVAL-JB-02 records the subsequent metadata/schema-documentation review, and EVAL-JB-03 records the bounded November header inspection after the owner's continuation. Neither approves job-row collection, adapter implementation, ingestion or activation. No extra provider permission is presumed necessary for covered licensed uses, and no source approval is inferred from the licence alone.

## EVAL-JB-02 — Job Bank monthly dataset product fit

Reviewed 2026-12-25 after the owner selected **Job Bank licensed dataset** for bounded catalog/schema-documentation research. This is not source/adapter approval. Dataset ID: `ea639e28-c0fc-48bf-b5dd-b8899bd43072`; publisher: Employment and Social Development Canada. The existing [product requirements](../product-requirements.md#functional-requirements) remain unchanged.

### Exact documentation scope and observations

- The [dataset catalog](https://open.canada.ca/data/en/dataset/ea639e28-c0fc-48bf-b5dd-b8899bd43072) explicitly states **monthly** maintenance. Its linked [package metadata JSON](https://open.canada.ca/data/api/action/package_show?id=ea639e28-c0fc-48bf-b5dd-b8899bd43072) reports `frequency: P1M`, 94 resources, and metadata modified December 3, 2026. The listed resource formats/types are CSV datasets; no separate dictionary-document resource was identified. This catalog-metadata endpoint is not a job-record API.
- The latest listed pair is November 2026: [English resource metadata](https://open.canada.ca/data/en/dataset/ea639e28-c0fc-48bf-b5dd-b8899bd43072/resource/3d8b5b95-44cd-4f5f-8018-b3e2da4beb2a) and [French resource metadata](https://open.canada.ca/data/en/dataset/ea639e28-c0fc-48bf-b5dd-b8899bd43072/resource/a30d69fc-0b42-4ec1-8513-944ca3ee38a3). Both report data last updated December 2 and metadata/creation December 3, 2026. Neither inspected page exposes a data dictionary or has a created resource view; package metadata marks their datastore inactive. These dates describe resources, not individual job publication, observation or closure times.
- Official-documentation search located a dictionary embedded in the [August 2026 English resource metadata](https://open.canada.ca/data/en/dataset/ea639e28-c0fc-48bf-b5dd-b8899bd43072/resource/07546deb-70f5-4638-b34b-7c4321264972). Its static HTML exposes **65 named fields, all typed `text`**, without field descriptions or value-domain definitions. Only the static metadata/dictionary was inspected: no viewer iframe, Data API, datastore dump or CSV download was requested. This older English dictionary is evidence for that resource, not proof of November or French schema equivalence.
- The package metadata explicitly identifies OGL-Canada (`license_id: ca-ogl-lgo`, licence title and URL), consistent with the visible catalog, but also contains `isopen: false`. Record that inconsistent machine indicator rather than interpreting it as either a new licence grant or a revocation. The explicit licence and its conditions/exclusions remain the positive rights evidence described in EVAL-JB-01; no new provider letter is presumed necessary for covered uses.

### Requirement-to-evidence matrix

The field names below come from the **August English dictionary only**. Absence means absent from that 65-field dictionary, not a claim that no later resource could contain the fact.

| Product requirement | Documented evidence | Fit and unresolved facts |
| --- | --- | --- |
| FR-02, FR-05: source identity and repeatable updates | `ythWIC Job Location Snapshot ID`, `External Indicator`, `Official Language` | Snapshot/location naming does not establish persistent posting identity, source/employer identity, cross-month stability, cross-language equivalence or multi-location cardinality. Resource UUIDs identify files, not jobs. Do not use the snapshot ID as an approved ingestion key without its semantics. |
| FR-02, FR-09: employer/title/description search | `Job Title`, `Original Job Title`, NOC 2016/2021 codes/names and `NAICS` | Title/occupation information exists. No employer-name or full-description column is listed. Occupation/industry codes cannot reconstruct employer identity, requirements or description text. Full product search/detail coverage is not established. |
| FR-02, FR-11: direct application links | No posting URL or application-URL column listed | Direct application navigation cannot be implemented from this dictionary alone. Do not manufacture links from a snapshot ID or fetch employer/Job Bank pages to fill gaps under this research scope. |
| FR-03: Canadian eligibility and original locations | `Province/Territory`, `City`, `Work Location Postal Code`, `Economic Region`, `Various Location` | Useful Canadian-location evidence is possible, but value domains, multi-location representation, remote eligibility and contradictory restrictions are undocumented. The catalog title or a postal field alone does not resolve all eligibility cases. |
| FR-04, FR-10: role, level and work-model filters | Title/NOC fields, `Education LOS`, `Experience Level`, `Employment Type`, `Employment Term Telework` | No reviewed codebook maps these text values to the approved technical-plus-adjacent, seniority or remote/hybrid policy. Education/experience is not automatically seniority; telework is not automatically worldwide/Canada eligibility. |
| FR-04, FR-10: salary and hours | `Salary Minimum`, `Salary Maximum`, `Salary Per`, salary-condition/commission fields; hours minimum/maximum/per and work-hours fields | Numeric syntax, currency, units, intervals, condition flags and null handling need definitions. All dictionary types are text; do not infer numeric parse safety or CAD merely from dataset geography. Catalog notes say `NA` can mean unavailable, not zero. |
| FR-06, FR-07, FR-11; NFR-04: freshness, updates and expiry | Monthly catalog cadence; `First Posting Date`, employment-term start/end fields; file-level update times | No individual current-open/closed flag, last-updated or closing-date field is listed. Employment end date is not application closure. A monthly release does not prove current availability, complete snapshots or deletion/revocation signals; absence from another month is not closure evidence. |
| FR-08: deduplication and bilingual/multi-source provenance | External/direct distinction, official-language and snapshot/location fields | No documented original contributor posting ID/URL, cross-language key or equivalence policy. Do not merge by title/location alone or treat English/French resources as independent jobs. |
| FR-01, FR-17; NFR-06: licensed public output and minimization | Catalog's explicit OGL-Canada assignment and documented licence conditions | Covered reuse rights are real, but do not supply missing product fields. Preserve attribution, avoid implied endorsement, and apply exclusions/minimization before any approved records are retained or exposed. No actual personal-data incidence was measured. |

### Decision and next permissible step

**Metadata-only decision: do not select this monthly dataset as the first current-job adapter on the present evidence.** The August dictionary could not supply several required public fields; November schema and job-lifecycle semantics were unverified at that gate. This was a product-fit finding, not rejection of the open licence or proof that every resource lacked these fields. EVAL-JB-03 below resolves November column coverage through a bounded header inspection, not row sampling.

The metadata-only review was complete before the owner's further continuation. That continuation was bounded to the exact November English/French headers, not job rows or filling missing fields by scraping other services. The original current-job product and source approval gates remain unchanged.

## EVAL-JB-03 — November English and French header inspection

Reviewed 2026-12-25 after the owner said to keep going following the metadata-only review and its stated next header-inspection gate. Scope: the exact November English/French resources linked in EVAL-JB-02; header comparison only, no job-row parsing/storage, bulk download, adapter or source activation. This extends the earlier metadata-only research scope; it does not retroactively claim that EVAL-JB-02 fetched CSV bytes.

### Bounded retrieval and observed representation

- Canonical download links were re-verified on the two resource metadata pages. Both returned HTTP 302 to `opencanada.blob.core.windows.net`. Only that inspected HTTPS hostname and the exact resource UUID/filename were followed; no arbitrary redirect traversal. The storage query was signed: it remained private/in memory and was discarded, not copied to documentation, logs or source configuration.
- Requested `Range: bytes=0-4095` with identity transfer encoding. Before reading a body, required HTTP 206, the matching `Content-Range` window and a 4,096-byte `Content-Length`; an unbounded/full response would have been closed without reading. Each successful stream was consumed bytewise only through its encoding-aware first newline and then closed. A bounded response window or network buffer can contain following-row bytes in flight; **no job row was decoded, parsed, printed or retained**, and the header-consumption counts below are not a claim about exact wire traffic.
- The initial UTF-8 decode failed on the English BOM; the corrected inspection recognized UTF-16. Comma parsing produced one column, so the already-consumed header was reparsed as tab-separated without another network request. The catalog's CSV format label alone is insufficient to choose UTF-8/comma parsing.

| Resource | Response window / total bytes reported | Header bytes consumed by reader | Representation | Columns |
| --- | --- | --- | --- | --- |
| November English, `3d8b5b95-44cd-4f5f-8018-b3e2da4beb2a` | HTTP 206, `0-4095/52609834` | 2,612 | UTF-16 with BOM, tab-delimited | 65 |
| November French, `a30d69fc-0b42-4ec1-8513-944ca3ee38a3` | HTTP 206, `0-4095/62184232` | 3,450 | UTF-16 with BOM, tab-delimited | 65 |

These are header observations, not validation of CSV rows, value domains, source completeness or current job availability. Additional initial redirect checks and the failed English decoding attempt occurred; the successful-read counts are not cumulative download totals.

### Column comparison and current product decision

- The English header has the same documented field categories as the August dictionary: title/occupation, contributor/language, initial posting date, location, employment terms, salary/benefits and hours. Its first column is `WIC Job Location Snapshot ID`, not the older displayed dictionary's `ythWIC Job Location Snapshot ID`; the actual economic-region spelling contains two spaces (`Economic  Region`). Do not silently treat display/dictionary spellings as an exact machine schema.
- The French header also has 65 columns with corresponding translated categories, including `ID WIC Lieu emploi`, `Appellation d'emploi`, `Date initiale affichage de l'offre d'emploi`, `Conditions d'emploi Virtuel` and `Salaire Minimum`. Equal column counts and translated labels do not prove shared IDs, row correspondence, translation quality or one-to-one posting equivalence; no rows were inspected.
- **Neither November header includes employer name, full description, posting/application URL, an explicit current-open/closed flag or a job-level last-updated field.** The prior dictionary gaps are therefore confirmed for these exact November resources, not merely assumed from August. Both still expose first-posting and employment-term dates; employment end is not application closure. Snapshot/location ID labels do not establish stable posting identity.
- **Do not use these November resources as the first adapter for the unchanged current-job product.** Required employer/description/application-link facts (FR-02, FR-09, FR-11) cannot be supplied from their declared columns alone, and lifecycle semantics remain undocumented. Sampling job rows cannot add missing columns or justify manufacturing facts. Do not build an analytics substitute or scrape linked services to repair the fit.
- Close this dataset's first-source suitability investigation at the header gate. Its explicit OGL-Canada reuse rights remain valid evidence for covered uses, but a different analytics feature or combination with another authorized resource would need a separate product/source decision. No such feature, record sampling, ingestion or enabled source is approved here.

## Recommendation and next gate

**Recommend Lever as the first employer-scoped technical candidate, conditional on establishing the actual permissions.** It offers plain descriptions and useful location/work-model/salary fields without requiring application-submission functionality or a new paid service. This is a design recommendation based on documented field shape, not proof of rights, response quality, quota or employer coverage. Greenhouse remains a plausible alternative if its permissions can be established first. Ashby should use its supported partner route. Adzuna needs explicit product/terms reconciliation rather than silently narrowing the application to a snippet/link widget.

The extended review does not establish an approved live feed. Workday requires a scoped authorized customer integration; SmartRecruiters has documented customer and partner routes with policy restrictions; Simplify and Jobright require authorization rather than website harvesting. Job Bank's November monthly resources have an explicit reuse licence but lack required employer/description/application-link columns; their first-current-source suitability investigation is closed without implementing an adapter or narrowing the product. The separate XML-feed route still requires access and operating/content-use terms.

Before any source adapter is implemented or enabled, complete the relevant [source evaluation record](../source-evaluation-register.md#per-source-evaluation-template):

1. Identify the exact employer/site, provisioned feed or dataset resource and rights holder; verify authorized automated-access scope.
2. Record permission for fields, transformations, persistent/local full-text indexing, public display/search API and attribution. An applicable open licence can supply covered content rights without a new provider letter; evaluate its conditions/exclusions. Content permission does not override restrictions on a different platform or access method.
3. Agree numeric request/concurrency/retry budgets, credential custody if needed and failure/closure evidence.
4. Approve retention/removal across source records, canonical groups, indexes, caches/history and backups; handle revoked permissions independently from ordinary expiry.
5. Obtain human source/feature approval, then implement required SEC-006 through SEC-016 controls before live requests. Use permitted synthetic data for local development; synthetic tests do not prove an external integration works.

While permission is outstanding, provider-neutral schema design and synthetic normalization/eligibility behavior can be planned as separate features. They do not authorize a source adapter, a live request, or invent absent evidence. No source is marked approved as a result of this report.

## Feature issue brief — not created on GitHub

Historical initial feature title: Evaluate initial job-source APIs and permission gates.

Historical scope: compare the original four named platforms using primary references, document explicit method restrictions and unresolved rights, update candidate status, and recommend a first candidate without ingestion. No account creation, outreach, code, dependencies, infrastructure, paid commitments or remote Git changes were included in that initial research scope.

Acceptance: each material finding has a primary reference and a reviewed date; GET/POST quotas and source/publication permissions remain distinct; unknown facts remain explicit; original product scope and all twelve source candidates remain represented; documentation links/rendering and file scope are checked; report actual verification and make a meaningful local documentation commit under standing authorization.

The GitHub CLI is unavailable and no issue number/URL is claimed. This brief and the source recommendation are not human source approval. Re-review before activation and on changed documentation/terms, permission withdrawal, endpoint/field changes, new destinations or changes in intended use. No review cadence or permission-expiry duration has been approved yet.

## Extended source-review brief — no GitHub issue created

- **Title:** Evaluate the remaining named platforms' documented access and content-use conditions.
- **Direction and scope:** The owner requested continued work and PR notifications without waiting for merge. Review official documentation/legal/partner pages for Workday, SmartRecruiters, Canada Job Bank, Simplify.jobs and Jobright.ai. Do not select unidentified GitHub repositories or employers, fetch postings/search results/feeds, create accounts, contact providers, obtain credentials or implement an adapter.
- **Acceptance:** Separate documented API/partner routes from unapproved scraping; distinguish access from ownership, storage, indexing, public display/API redistribution and retention rights; cite inspected primary evidence, preserve access limitations and unknowns, and leave all unapproved sources disabled. No empirical coverage/performance claim.
- **Independence:** This documentation branch starts from merged `main` and does not require the pending [projection PR #4](https://github.com/AlmisAli/jobindex/pull/4). Its open status was observed, not treated as a reason to wait or as a merged feature. The owner retains merging and source/feature/deployment approval.
- **Verification (2026-12-25):** Markdown-it 4.4.0 rendered all 22 Markdown files, including the comparison table and all five new evidence headings. All 193 local links/fragments resolved. Windows PowerShell parsed all 9 fenced PowerShell examples without syntax errors. All 68 repository files were scanned for private workstation paths, high-confidence credential-token patterns and transient URL-secret patterns, with zero findings; this bounded scan is not a full security audit. No application/PostgreSQL tests, resource downloads or live-source experiment were performed for this documentation-only change.
- **AI disclosure:** Three read-only AI research agents investigated independent official-documentation slices; the coordinating AI reviewed primary evidence, integrated the findings and ran the documentation checks. No independent human review or source approval is implied.

## Licensed-dataset review brief — no GitHub issue created

- **Owner decision:** Job Bank licensed dataset selected for bounded catalog/schema-documentation and product-fit review; no CSV/job-record downloads, previews, ingestion or adapter implementation.
- **Acceptance:** Identify exact documentation/resources, distinguish older schema evidence from current unknowns, map fields/identity/application links/freshness to the existing requirements, preserve applicable licence rights and restrictions, and make no empirical completeness or current-availability claim.
- **Branch and delivery:** `docs/job-bank-dataset-fit` is stacked on the submitted platform-review branch for [PR #5](https://github.com/AlmisAli/jobindex/pull/5); it does not wait for or imply a merge. The owner merges and retains source/feature/deployment approval. No application/runtime design changed.
- **Verification (2026-12-25):** Markdown-it 4.4.0 rendered all 22 Markdown files, both report tables and the dataset-fit heading. All 195 local links/fragments resolved. The bounded 68-file scan for private workstation paths, high-confidence credential-token patterns and transient URL-secret patterns returned zero findings; it is not a full security audit. No application/PostgreSQL or record-level test was run. Static catalog/resource metadata, linked package metadata JSON and the August dictionary supplied the evidence; no viewer iframe, job-record API, datastore dump or CSV was requested.
- **AI disclosure:** The coordinating AI performed this bounded follow-on research, integration and verification; no additional research agent or independent human/legal reviewer is implied.

## November header-review continuation brief

- **Scope and acceptance:** Continue the selected Job Bank review through exact November English/French column headers only; verify representation and missing required fields without parsing/storing rows or changing the product. Bounded partial responses, exact redirect destinations and private signed-query handling are required for this research, not a claim that live-source outbound controls have been implemented.
- **Delivery:** Update the existing dataset-fit feature branch and PR rather than create another stacked PR for the same investigation. Earlier metadata-only verification above remains historical evidence for its original scope.
- **Verification (2026-12-25):** The bounded reader observed HTTP 206 and parsed exactly 65 UTF-16/tab-separated header fields for each November resource; application-level header consumption stayed below 4,096 bytes per successful stream. Initial redirect/encoding/delimiter findings and transfer-accounting limits are recorded in EVAL-JB-03. Markdown-it 4.4.0 rendered all 22 Markdown files, all 3 report tables and the new inspection heading; all 196 local links/fragments resolved. The bounded 68-file workstation-path/credential/transient-URL scan returned zero findings. No application/PostgreSQL tests or job-row inspection; the throwaway reader was not added to the repository.
- **AI disclosure:** Coordinating AI research/integration; no independent human/legal source approval.
