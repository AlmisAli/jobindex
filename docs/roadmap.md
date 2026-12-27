# Development roadmap and remaining acceptance

Status: the owner authorized the remaining product in one integration PR. Local implementation now covers ingestion/lifecycle, public search/API, discovery, accounts/alerts and self-hosted operations. **Implementation is not a completed public launch:** no real employer/feed has been authorized, production is not deployed and real email delivery is deferred explicitly.

The original M0–M6 sequence remains useful for acceptance. It no longer means code for later modules is absent. [Product requirements](product-requirements.md) retain the full scope; [local evidence](local-development.md#integration-verification-evidence) separates observed behavior from external gates.

## Delivery coverage

| Milestone | Implemented and locally exercised | Acceptance still open |
| --- | --- | --- |
| M0 — requirements/security | Requirements, ADR history, source research, explicit privileges and honest evidence | Owner review/acceptance; no legal/source approval by implication |
| M1 — authorized ingestion path | Source registry/revision review, disabled configuration, source-bound roles/RLS, pinned bounded fetcher, licensed JSON/Greenhouse/Lever/JSON-LD adapters, original-file ingestion and checkpoints | **First exact authorized live source**, access credentials, provider-specific completeness/open-state/identity semantics and representative permitted examples |
| M2 — lifecycle/deduplication | Due times, quotas, leases, retries/backoff, serialized incremental writes, explicit removal/expiration, guarded erasure; exact operator grouping/unmerge with provenance | Measured real-source freshness/throughput/deduplication quality; approved second scope for real cross-source evidence; no fuzzy automatic merge claim |
| M3 — public search | Permission-specific views, current-field search, salary/location/work-model/seniority filters, signed 20-row forward/back paging, HTML/detail/API, fresh rechecks and abuse budgets; actual browser/API proof | Representative relevance/accessibility/load evaluation and agreed targets; authorized live corpus and actual public deployment |
| M4 — expansion/discovery | Several offline-verified adapter contracts; automatic extraction from one explicitly approved HTML endpoint into inert candidates; separate candidate import; revoked-scope removal | Rights/access for every additional source, actual discovery permission and measured coverage; no unrestricted crawling or guessed partner APIs |
| M5 — personal features | Verified email, auth/reset/session invalidation, own saves/searches, explicit alert consent, durable provider-independent mail, current-content matching, unsubscribe/deletion; Mailpit capture proved | Production Resend sender/domain/configuration and authorized real-delivery/bounce/suppression checks; operated privacy/backup-retention policy |
| M6 — operations | Non-root image, private networks, Caddy/Gunicorn TLS, isolated secrets/profiles, CI and manual image-release workflow, source-status CLI, encrypted backup and isolated restore proof | Actual host/domain/firewall/egress, protected release-environment approvals, off-host backup schedule/retention and restore drills, operator alerting/on-call, agreed SLO/cost/RPO/RTO and production security review |

Core search and personal flows need no client JavaScript. Template rendering escapes source data; source application links remain navigation only. The separate fictional browser is not a source-authorization exception.

## Remaining launch gates

1. **Exact source authorization/access:** supply an employer/feed/tenant scope and verifiable evidence for the precise fetch method, allowed fields/actions, storage/display/index/API/notification purposes, attribution, quotas, completeness, expiration and erasure. Do not treat a provider's public API documentation as redistribution permission. No real postings were fetched to work around this gap.
2. **Live quality acceptance:** obtain a permitted representative evaluation set, validate adapter/Canadian eligibility/technical-role/seniority interpretation, evaluate false merges/exclusions and relevance, and declare the sampling denominator. Local fictional fixtures cannot replace this evidence.
3. **Production host/domain/security:** select/provide the actual host/domain, DNS and TLS setup, protected secrets/volumes, firewall/private networking/egress and operator access. Configure the GitHub `release` environment's required reviewers. Activate a reviewed image digest only after owner approval; release publication is not deployment.
4. **Production email:** configure authorized sender and Resend API credential in notifier-only secret storage; verify the domain and complete real delivery/bounce/suppression checks before enabling real notifications. The user expressly deferred these launch actions; Mailpit is the local delivery target.
5. **Operated retention/recovery/monitoring:** select encrypted off-host backup destination/retention and schedule, source-permission review cadence, minimized terminal-audit retention, recovery drill cadence, paging destination/on-call and incident/rollback procedure. Account deletion and source rights erasure are implemented; backups and accepted external mail cannot be retroactively recalled.
6. **Numeric acceptance:** agree representative corpus/query/load, relevance/classification/dedupe quality, request latency, freshness/throughput, availability, resource/cost and RPO/RTO targets. None has been approved, so no production performance/availability acceptance is claimed.
7. **Owner delivery decision:** review/merge the single integration PR, observe hosted CI, then separately authorize production activation. No direct `main` push or assistant merge/deployment is included.

## Runtime decisions selected by this integration

- PostgreSQL-backed per-source pollers/leases and durable mail outbox; no broker or external search service.
- Explicit conservative exact operator grouping; source-specific fields never become a merged union.
- Django local accounts, password validation, verification/reset and per-user saved-state authorization.
- Mailpit SMTP locally, provider-independent content/queue, Resend HTTPS in production; separate web/notifier signing keys and scoped shared unsubscribe key.
- Self-hosted Docker/Caddy/Gunicorn, least-privilege database/process identities, explicit operations and age-encrypted recovery.
- GitHub disposable-data CI and manual verified-main image publication. No remote host automation or unattended production cutover.

These choices complete implementation contracts without inventing source rights, infrastructure credentials, production email evidence or measurable service targets. ADRs remain historical decision records; the current [architecture](architecture.md), [data contract](data-model.md) and [runbook](local-development.md) describe the integrated behavior.
