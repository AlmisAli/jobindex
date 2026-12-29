# jobindex

A Canadian technology job search/indexing application built with Django and PostgreSQL, with isolated ingestion and notification workers.

**Status: the locally runnable product is implemented and exercised with original fictional data. No real source is authorized, no production deployment has been performed, and no real email has been sent.** A public launch still requires exact source permission/access evidence, a production host/domain and secrets, Resend sender/domain verification and real delivery testing, plus agreed workload/quality/cost targets. See [launch gates](docs/roadmap.md#remaining-launch-gates).

## Implemented product

- Source-scoped registry/review history and disabled-by-default adapters: licensed canonical JSON, Greenhouse Job Board JSON, Lever postings JSON and bounded employer-page JSON-LD. Provider support is not permission to use a provider or employer.
- Scheduled per-source workers: quotas, bounded downloads/records, leases, retries/backoff, incremental/checkpointed updates, reviewed removals and explicit expiration/erasure policy.
- PostgreSQL row-level isolation bound to the authenticated source login, not a caller-selected scope variable; workers cannot read accounts or delivery credentials.
- Operator-reviewed exact cross-source grouping/unmerge with preserved source facts and audit. No fuzzy automatic merging or mixed-source field synthesis.
- Search/detail pages and `/api/v1/jobs/` / `/api/v1/jobs/<job_id>/`: operation-specific permission views, current eligibility, minimized fields, attribution, freshness, abuse limits and a fresh delivery recheck.
- Full-text search, location/work-model/seniority and exact-decimal salary filters; canonical server-side recommended/newest/title sorting and signed, search-and-sort-bound forward/backward keyset pagination, 20 results per page.
  The responsive results/detail workspace uses progressive same-origin enhancements over native links and forms, with mobile filters and persistent light/dark/system appearance. Counts and location suggestions use permission-filtered catalog data, never invented listings or totals.
- Accounts, email verification, password reset/change, saved jobs/searches, explicit alert consent, unsubscribe and account deletion.
- Durable provider-independent mail outbox: **Mailpit SMTP locally; Resend HTTPS in production**. Only new jobs with explicit source publication dates after subscription generate alerts. Send/retry rechecks preferences, publication permissions and current content.
- Permission-gated automated discovery from one approved employer HTML endpoint into an inert candidate registry. No traversal or automatic approval of discovered links.
- Non-root application image, private Compose networks, Caddy TLS, scoped process environments, CI/release workflows, private source monitoring and encrypted backup/isolated restore operations.
- Separate loopback-only synthetic browser and private original-fixture CLI. Fictional fixtures never enter ordinary public permission views.

Canadian eligibility requires explicit Canadian location/remote eligibility, or unqualified worldwide eligibility without contradictory restrictions. Ambiguous/conflicting eligibility is not published. Eligibility does not imply visa sponsorship or personal work authorization. Technical and selected adjacent roles qualify at any employer; employer industry alone does not qualify a role.

## Run locally

Follow [local development](docs/local-development.md): create the virtualenv, initialize PostgreSQL, migrate, apply explicit role grants, then use the isolated launcher:

```powershell
Invoke-Jobindex web @("run_local_web")
# In another capability-isolated session/process:
Invoke-Jobindex notify @("run_notifications", "--once")
```

Web: <http://localhost:8000/>. Mailpit: <http://localhost:8025/>. Use only disposable fictional accounts/data. An empty public catalog is expected until an exact source is authorized; do not fabricate a real approval to populate it. The separate synthetic browser demonstrates fictional jobs without active application links.

`run_local_web` binds only `127.0.0.1` and needs no migration-history grants. Django `runserver` is not supported with the restricted web identity. The readiness-only profile remains separate; it is not the product web profile.

The frontend uses local CSS, JavaScript and icons with system fonts, not external font/UI dependencies. Search/details load same-origin HTML fragments; enhanced save actions use CSRF-protected POSTs and JSON responses. Native navigation and forms remain usable without JavaScript. See the runbook for [frontend behavior](docs/local-development.md#start-and-exercise-the-runtime) and the testing strategy for [smoke steps](docs/testing-strategy.md#evidence-required-per-feature); these descriptions are not new verification evidence.

## Verification

Local evidence and limitations are recorded in [the runbook](docs/local-development.md#integration-verification-evidence): PostgreSQL regressions; actual scoped worker/group/expiry/purge flows; browser pagination/account/mail/unsubscribe; production-mode Gunicorn/Caddy on loopback TLS; and encrypted backup restored to a network-isolated database. This is not a live-source quality study, production load benchmark or independent security assessment.

The [frontend review packet](docs/frontend-review.md) records the redesign's 208-test run, actual account/search/mail browser flows and reviewed desktop/tablet/mobile screenshots. Populated screenshots use isolated fictional test fixtures; the ordinary local catalog remains empty.

SMTP cannot guarantee exactly-once delivery across a crash after provider acceptance. Stable message IDs and bounded retries reduce ambiguity; Resend uses a stable idempotency key and unchanged request fingerprint. An accepted message is not proof of inbox delivery, and already accepted mail cannot be recalled by unsubscribe.

## Documentation

| Document | Purpose |
| --- | --- |
| [Local development and operations](docs/local-development.md) | Executable setup, isolated commands, Mailpit, Docker/TLS, backup/restore and observed evidence |
| [Product requirements](docs/product-requirements.md) | Full functional/non-functional scope and unresolved acceptance inputs |
| [Roadmap / remaining gates](docs/roadmap.md) | Implementation coverage versus actual launch acceptance |
| [Architecture](docs/architecture.md) | Modules, process/network separation and selected execution design |
| [Data model and public contract](docs/data-model.md) | Identity, permissions, lifecycle, filters, API and privacy semantics |
| [Security requirements](docs/security-requirements.md) | Required controls and release gates |
| [Threat model](docs/threat-model.md) | Trust boundaries, implemented mitigations and residual risks |
| [Access matrix](docs/access-control-matrix.md) | Human/service permissions and concrete database capabilities |
| [Testing strategy](docs/testing-strategy.md) | Behavioral verification and measurement methodology |
| [Source evaluation register](docs/source-evaluation-register.md) | Candidate-specific rights/access evidence; no source approved |
| [Source research](docs/sources/initial-api-evaluation.md) | Provider restrictions and authorization prerequisites |
| [Development workflow](docs/development-workflow.md) | Owner merge/deployment authority, CI/release and AI disclosure |
| [Architecture decisions](docs/adr/0001-architecture.md) | Approved decision history |

## Development and review

The owner authorized completing the product in one integration PR and verified feature-branch commits/pushes. **The owner merges PRs and authorizes production deployment.** No direct `main` push, assistant merge or production activation is implied. Original ADRs document their historical feature scope; the current integration contracts are in the linked runbook/model/architecture documents.

This repository is intended to be public. Never commit secrets, personal information, private permission evidence, unauthorized datasets or fabricated metrics. No project software license has been selected; public visibility is not a reuse license. Source-data rights are separate.

## AI assistance

Implementation, documentation and verification used AI coding assistance, including independent source, account/mail and operational integration slices. The coordinating assistant integrated the boundaries and exercised actual PostgreSQL, HTTP/browser, scoped-role, local mail, TLS/container and recovery scenarios. AI review and passing checks are not source authorization, human feature acceptance or production-readiness certification.
