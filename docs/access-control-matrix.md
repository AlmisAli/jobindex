# Access control matrix

## Status and interpretation

This is the target authorization contract, not an inventory of deployed controls. The [local runtime](local-development.md#database-privilege-boundary) exercises separate bootstrap/migration/runtime identities plus an ingestion identity restricted to application tables in the whole disposable synthetic dataset. Registry/authorization writes and web private-data reads are denied. This is not live-source row isolation or implementation of all human/service capabilities below; the relevant [security gates](security-requirements.md#acceptance-gates-and-evidence) still apply.

The approved architecture is a Django modular monolith with separately running isolated ingestion workers and private PostgreSQL. Templates and selective HTMX do not change the authorization boundary: every request must receive the same server-side checks as an API call. See [architecture](architecture.md), [security requirements](security-requirements.md), [threat model](threat-model.md) and [product requirements](product-requirements.md).

All permissions are default deny. An unlisted action, principal or resource is denied until explicitly reviewed. A grant does not imply network reachability, public exposure, permission to delegate it or access to unrelated rows/columns. Human privileges must be individually attributable. Application-level capabilities below are not a decision to create one database role per human user.

The internal [publication eligibility assessment](data-model.md#internal-publication-eligibility) and [permission-filtered projection](data-model.md#internal-permission-filtered-projection) grant no database or public capability. Projection reuses the existing ingestion/test-migrator identity boundary and returns minimized JSON from one read-only snapshot; private decision identifiers are not a public response. Reviewed public contracts/rendering, delivery-time authorization and withdrawal/removal enforcement remain required; runtime private-posting access is still denied.

The private [synthetic run-status command](data-model.md#private-operational-status) reuses actual `jobindex_ingest`, with the same `jobindex_migrator` exception only on `jobindex_test`. It opens a read-only transaction and returns bounded committed metadata for one fixed synthetic scope; it adds no database grant, read-only role or HTTP capability. The ingestion credential still has its previous write privileges outside that transaction. Runtime and normal-development migration identities cannot use the command to read private tables.

The private [synthetic-search CLI](data-model.md#private-synthetic-full-text-search) uses the same ingest/test-only migration boundary in a read-only snapshot, returning minimized original-data summaries for the exact enabled synthetic scope. It does not reuse synthetic results as public publication approval or grant the web process private-table access. Existing write privileges outside the command are unchanged; no new role, grant, source authority or remote operator path is added.

### Permission notation

- **Read published**: approved public job fields only, including approved attribution/freshness metadata; no raw source payloads or internal state.
- **Own**: authenticated owner only, checked server-side on every operation; identifiers are not proof of ownership.
- **Scoped**: limited to an approved source, task, environment, resource or job function.
- **Denied**: no privilege is granted. Emergency privilege, if later approved, is temporary, audited and not inherited by ordinary runtime access.
- **Planned A**: capability is not available until the accounts/personal-features gate passes. It remains target scope, not implemented functionality.
- **Conditional**: applies only if the corresponding future component is approved. It does not select a queue, external search service or delivery architecture.

## Human-to-application permissions

All listed administrative actions are through a private authenticated administrative access path, never a public management endpoint. Private network location alone is not authentication. Human administration does not imply unrestricted SQL or access to secrets.

| Principal | Published jobs/search | Source configuration, ingestion status | Personal saves/searches/destinations | Operational logs | Administration, credentials and deployment |
| --- | --- | --- | --- | --- | --- |
| Anonymous visitor | Read/search within bounded public contract; no job writes | Denied, except approved public attribution/freshness fields | Denied | Denied | Denied |
| Signed-in user — Planned A | Same public read-only job access | Denied | Create/read/update/delete own saves and searches; manage own verified alert destination/consent; no other user's records | Denied | Own approved account/session lifecycle only; no administrative authority |
| Source operator — planned private role | Read published | Review approved-source configuration/status; pause/resume only approved integrations; inspect minimized ingestion diagnostics | Denied | Scoped ingestion diagnostics with redaction; no account/delivery logs | No deployment, source permission approval by implication, database grants, secret-value reads or arbitrary URL-fetch capability |
| Support/account operator — Planned A | Read published | Denied unless separately assigned source role | No blanket read/export; only explicitly approved, minimum support actions with audit and privacy review; no impersonation by default | Minimum scoped support events, not raw queries/destinations | Approved account support actions only; no role elevation, source control or deploy privilege |
| Security/operations reviewer — planned private role | Read published | Read relevant operational state | Denied by default; exceptional incident access requires explicit authorization and minimized scope | Read scoped security/operational events; no secret-bearing logs | Review evidence/access policy; not automatic deployment, credential retrieval or data mutation authority |
| Release/deployment maintainer — planned protected role | No extra application privilege | Denied unless separately assigned | Denied | Scoped deployment/health evidence | Approve/release an approved artifact within assigned environment; no routine personal-data access |
| Project owner/authorized approver | Public read; no implicit runtime bypass | Approve integrations only after permission review; approve role assignments/design | No routine personal-data access implied by project ownership | Sanitized review evidence; additional incident access explicit | Approve implementation/releases and bounded emergency access; does not create a shared all-powerful runtime identity |

Roles may be held by the same person initially, but responsibilities, grants and actions must remain distinguishable and audited. Do not create unnecessary role machinery before a feature needs it. A small team does not justify granting every role to the public process or worker.

## Service-to-resource permissions

The public HTTP interface and a process's private database connection are different boundaries. The public search/API contract is read-only for job data; it is not a promise that the application can never write to any database table. Future authenticated personal features need narrowly authorized writes without job-ingestion or administrative privileges.

| Service identity/capability | Published jobs and search | Ingestion data and controls | Accounts, sessions, saves and alerts | Logs/secrets/configuration | Explicitly forbidden |
| --- | --- | --- | --- | --- | --- |
| Public Django runtime — initial public phase | Read published through restricted PostgreSQL grants/views or equivalent approved field boundary; read-only job operations | Denied to raw payloads, quarantine, source credentials and ingestion control writes | Denied before A; no accidental personal collection through unused endpoints | Write bounded sanitized application events; receive only its own runtime configuration/credentials | Job mutation; database ownership/superuser/DDL; worker execution; admin routes; deployment or credential administration |
| Django personal-feature capability — Planned A, within the modular monolith | Read published; no job writes | Denied | Only operations required for approved account/session lifecycle and owner-authorized saves/searches/preferences; no unrestricted personal export | Minimum personal-feature credentials and redacted events | Cross-user reads/writes via user-controlled IDs; source secrets; migration privileges; public cache of personal responses |
| Isolated ingestion worker — each approved source/task scope | Insert/update/expire only approved normalized job data and permitted publication state through reviewed ingestion operations | Minimum source-specific status/checkpoint/quarantine access and necessary source credential; bounded cleanup according to retention policy | Denied to accounts, sessions, saved jobs/searches, alert destinations and delivery secrets | Own source-scoped credential/configuration; sanitized ingestion events | Private administration, cloud/host control plane, arbitrary network targets, database ownership/DDL, runtime code changes, personal-data access |
| Alert execution capability — Planned A; placement undecided | Read published job data needed for matching | Denied; it is not an ingestion permission | Minimum approved active preferences/destinations and delivery state; read/write only what matching, consent, suppression and bounded delivery require | Scoped delivery credential and redacted events | Arbitrary account export, session credentials, source credentials, job mutation or broader ingestion-worker grants |
| Private Django administrative capability — not a public endpoint | Only approved operator actions; job publication/removal actions explicitly scoped and audited if approved | Approved source management and operational actions | Denied by default; narrowly approved account-support/incident actions only | Scoped administrative events/configuration; no routine display of secret values | Shared superuser runtime credential, arbitrary SQL/execution, unrestricted impersonation, self-granted deployment access |
| Schema migration identity — protected, non-runtime | Approved schema/data migration actions for that release | Only migration scope | Only migration scope; avoid exporting personal records | Required migration credential available only for approved operation; audit result | Use by web/worker; continuous interactive access; permission to retrieve unrelated infrastructure secrets |
| Backup identity — planned O | Read only what the chosen backup mechanism needs | Same limitation | Backups may contain personal data once A exists; encrypted and access restricted | Minimum backup storage authority, not general deploy access | Public backup storage, ordinary application use, restore authority by implication |
| Restore identity/operator — planned O | Restore approved backup to approved isolated target | Same limitation | Restricted restore access; no alert delivery or external ingestion automatically enabled | Minimum decryption/restore access with audit | Routine browsing/export; restoring sensitive data to public test environments; silent credential reuse |
| Untrusted PR/fork CI job — only if CI is adopted | Synthetic fixtures only | Synthetic fixtures only; no live source credentials | Synthetic identities only | No deployment secrets or privileged tokens; bounded logs/artifacts | Production network/data access, publishing trusted releases, write-capable repository tokens by default |
| Protected release/deployment job — tooling undecided | No routine query/export authority | No routine source/data access | Denied | Only scoped artifact/deployment credentials in approved environment; protected approval and auditable use | Granting privileges to untrusted PR code; permanent broad tokens; database browsing or source-secret retrieval unless separately required and approved |
| Any future queue/search service — Conditional | Only specifically approved indexing/task operations; published job corpus only if search is added | Scoped producers/consumers if queue is added | No personal payloads by default; any need requires a new review | Its own service credential/configuration only | Public listener, shared admin credentials, authority inferred from being on a private network |

The public job database role and worker database role must be distinct. The initial public runtime must not inherit worker or database-owner privileges. Personal features may add narrow application/database capabilities after design review; they must not make ingestion credentials capable of reading personal tables. Whether the monolith uses further database identities or equivalent enforced grants for its personal/admin capabilities remains open, along with the schema. Row ownership checks remain mandatory even when the application legitimately needs broader table access than one end user.

If sessions, rate-limit counters or other operational state require writes, approve their explicit resource/action grants; do not interpret public job read-only access as a blanket ban on all operational writes or as permission for unrestricted writes.

## Network and outbound permissions

| Origin | Permitted destination/action | Denied by default |
| --- | --- | --- |
| Internet client | Approved public web/search/API routes over the chosen encrypted public entry path | PostgreSQL, workers, management endpoints, backup storage, and any queue or separate search listener |
| Public Django runtime | Restricted private database access and explicitly approved dependencies required for its public/personal features | Worker control endpoints, metadata endpoints, infrastructure control plane, source crawling, arbitrary URL fetch/proxy behavior and general administrative access |
| Ingestion worker | Approved source destinations through enforced fetch policy; reviewed restricted ingestion database/control path; necessary approved name resolution | Accounts/personal data, admin services, control plane, metadata, unrelated internal addresses and arbitrary internet targets; proxies that bypass policy |
| Authorized private administrator | Approved private administration path after authentication and authorization | Public administrative exposure or authority from network location alone |
| Alert capability — Planned A | Approved minimal database operations and chosen delivery destination/provider after review | General source retrieval, internal services and recipient-controlled arbitrary callback URLs |
| Build/release identity | Explicit approved build/deployment endpoints | General production data plane or private services not required for the job |

DNS, TLS, proxies and redirect handling must preserve the outbound restrictions; see SEC-007 through SEC-011. This matrix describes required outcomes, not a selected firewall, proxy, network topology or hosting service.

## Verification and change control

Implement and test these permissions before the relevant I/P/A/O exposure gates. For each grant, record principal, resource, exact actions/fields/rows, environment, business purpose, approver and credential lifecycle. Test positive access and denial separately using the actual runtime identities, not only a privileged test account.

Minimum negative cases include anonymous writes; cross-user saves/searches and destination changes; job mutation by signed-in users; raw-payload access from public endpoints; personal-table reads by workers; schema changes by runtimes; public admin access; untrusted CI secret access; and unauthorized source/proxy connections. Include authorization tests for HTML, HTMX and API routes and any exports/background actions, not only the visible UI.

Review grants when a source, feature, runtime identity, CI trigger or deployment boundary changes. Remove obsolete grants and credentials when a role/component is retired. Evidence format and exception rules are in [security requirements](security-requirements.md#acceptance-gates-and-evidence). The exact identity provider, database schema/grants, private-admin access mechanism and optional service inventory require later decisions; no missing decision grants permission in the meantime.
