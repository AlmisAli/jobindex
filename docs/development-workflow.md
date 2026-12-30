# Development workflow

## Current state and authority

The owner merged earlier source-neutral/synthetic, classification, status, projection, private search, browser and filter PRs, then authorized consolidated product completion with fewer routine approval stops. The later component/live-source request is tracked by [#13](https://github.com/AlmisAli/jobindex/issues/13). Current evidence includes original fictional workflows and a bounded Jobicy live integration under its explicit public reuse grant; see [local development](local-development.md). Production activation, real email, additional source rights and quantitative acceptance remain separate. A machine-recorded source review is not human feature acceptance.

The human owner retains final authority over architecture, feature acceptance, publication and deployment. AI assistants may propose, draft and explain approved work; they must not treat their own review or a passing check as human acceptance. Unresolved architectural choices and feature-scope changes still require the owner's decision.

The [README](../README.md), [product requirements](product-requirements.md), [roadmap](roadmap.md), [architecture](architecture.md), [testing strategy](testing-strategy.md) and [source evaluation register](source-evaluation-register.md) are the baseline. The roadmap's proposed sequencing does not authorize execution or reduce the full target scope.

### Standing authorization for local commits

After the foundation was presented for review, the owner authorized continued work without reviewing each commit. Local commits for completed, verified work may proceed without a separate approval prompt. Report actual changes, verification, limitations and commit identifiers afterward. That local-commit grant alone does not authorize external publication, merges, deployment or independently deciding unresolved architecture. Source access and data-use permissions remain mandatory.

The owner subsequently authorized continuing approved work through feature branches and PRs, stating that the owner will merge the PRs. This separately authorizes the associated feature-branch pushes and PR creation without another per-push prompt. It does not authorize pushing to `main`, assistant merging, deployment, unapproved features, live requests or data use, or unrelated remote issue/repository administration.

The owner additionally instructed the assistant to **notify when each PR is submitted, then continue eligible work without waiting for a response or merge**. PR submission is a notification point, not an automatic pause. Continue independent work from current `main`; if a real dependency requires an unmerged change, identify the dependency/base explicitly rather than silently including it. This does not authorize assistant merges, direct `main` pushes, deployment, live-source access or unresolved material architecture choices. A genuine approval/evidence blocker still returns to the owner.

For this consolidated integration the owner selected self-hosted Docker, Mailpit local capture and provider-independent Resend HTTPS production delivery. Account verification, password reset and opt-in alerts/unsubscribe are included. Production sender/domain configuration and real delivery testing are explicitly deferred until before launch. This authority permits the final feature-branch push/PR, not assistant merge, direct `main` push, deployment, source collection or unrelated repository administration.


## Feature lifecycle and approval gates

1. **Define the feature issue.** Describe the user outcome, scope/non-goals, dependencies, acceptance criteria, relevant risks, security criteria, verification plan and open design decisions. Link existing requirements and ADRs. An issue is a planning record, not permission to implement. If issue tooling is unavailable, retain an honest draft without inventing a number or URL.
2. **Resolve decisions with the human.** Present meaningful alternatives, trade-offs and a recommendation, one decision at a time. Record approved choices in ADRs. Keep unapproved auth, hosting, queue/scheduler, schema, API, source choices, limits and performance budgets open. A library or infrastructure choice is not authorized simply because it makes drafting or implementation easier.
3. **Obtain feature approval.** Confirm the human-approved scope and acceptance criteria before implementation. A documentation approval authorizes documentation only. Source research, network ingestion, credentials, deployments and other external effects require their own applicable authorization.
4. **Work on a feature branch.** Keep `main` stable; do not implement directly on it. Use a descriptive feature branch tied to the real issue when one exists, such as `docs/project-foundation` for the foundation or `docs/source-api-evaluation` for source research. Do not create artificial branches or commits to simulate progress. Coordinate file ownership when multiple assistants are used.
5. **Implement only approved scope.** Maintain requirements, ADRs, threat/security documentation and tests alongside the feature. Avoid unrelated rewrites and preserve user changes. Record known limitations and technical debt without pretending an incomplete acceptance criterion is finished. An uncertain requirement goes back to human decision, not a silent shortcut.
6. **Verify and present evidence.** For implementation features, report actual unit/integration and feature smoke outcomes, security review, relevant measurements and limitations under the testing strategy. Documentation-only changes require an appropriate rendering/link review rather than invented application test results. The coordinating reviewer reports what was actually checked; never label planned checks as executed.
7. **Review evidence and commit completed work.** Inspect actual changes, verification results or explicit not-run status, unresolved risks and the conventional commit message. Under the standing local-commit authorization, commit cohesive verified work without asking for per-commit review, then report the result. Human feature acceptance remains distinct from a local commit; neither automated checks nor a commit authorize publication or waive unresolved design decisions.
8. **Publish the approved feature branch.** Check public-repository hygiene, then push under the owner's recorded branch/PR authorization when the work is within its scope. Ask only when the proposed action or scope is outside that grant; local commit permission alone remains insufficient.
9. **Open and review a pull request.** Compare the feature branch against `main`, link an actual issue if one exists, describe decisions and exercised acceptance evidence, identify AI assistance/limits and request owner review. Do not invent issue numbers or treat PR authorization as unrelated remote-issue/repository administration authority.
10. **Leave merging to the owner.** Resolve findings and report the final revision/check status. The owner will merge reviewed PRs; do not merge, push to `main` or bypass review on the assistant's authority. Passing checks, local commits, pushes and PR creation never substitute for merge/deployment authority.
11. **Close out and continue eligible work.** Notify the owner when the PR is submitted, with exercised evidence and limitations, then proceed without waiting for review/merge where dependencies and existing approvals permit. Leave merge authority with the owner. Verify an actual merge before calling a feature merged; never infer it from submission. Bring unresolved architecture, source rights and other genuine approval blockers back to the owner. Deployment remains separately authorized.

Approvals must be explicit about the action and scope. If approval is ambiguous, do not perform that action. Do not reset, rewrite or manufacture history to make development look more active, and do not alter the user's unrelated work.

## Stable main and pull-request review

The policy is stable `main`, feature branches and owner PR review. GitHub CI now verifies disposable data and builds the image; manual verified-main release can publish a commit-addressed GHCR tag, never activate a host. Repository branch protections and required reviewers for the `release` environment have not been configured/verified by this work. Configure those controls before relying on protected publication; pin a reviewed image digest for deployment.

A PR review should inspect:

- Scope and acceptance criteria against the issue and approved decisions, including any intentional documentation-only boundaries.
- Correctness and maintainability; normal, edge and failure behavior for implementation features; honest verification evidence and known limitations.
- Relevant security threats, least privilege and trust boundaries; secrets, sensitive logs, personal information and dataset permissions.
- Current source authorization for any collection, content, fixtures or redistribution. A source's existence in the register is not approval.
- Updated documentation, ADRs, test coverage and operational instructions appropriate to the feature. Do not imply a schema, API or deployment exists before it does.
- Transparent AI contribution, reviewer responsibility and the absence of fabricated measurements, issue links, approvals or history.

For later executable features, agreed checks must pass before requesting merge unless the human explicitly reviews and accepts a documented exception. Exceptions do not turn an unrun check into a pass and do not waive separate merge approval. Prefer resolving failures rather than hiding them or weakening acceptance criteria.

## Conventional commits and authentic history

Use a meaningful conventional commit type and concise summary appropriate to actual changes, such as `docs:`, `feat:`, `fix:` or `test:`. Group cohesive completed work; split only when there is a real reviewable boundary. Link an issue only after it exists; do not fabricate an issue number, author, timestamp, review or co-author identity. Do not backdate, pad empty commits or split changes solely to inflate activity.

The foundation was committed locally as `09c766f` with this message:

```text
docs: establish project requirements and security baseline
```

The owner has granted standing authorization for verified local commits and, separately, approved-work feature-branch pushes/PRs. Later features use messages matching their actual changes. Merging remains the owner's action; deployment and source rights remain separately gated.

## AI transparency and public-repository hygiene

Document AI assistance in the feature issue or PR: what was drafted or implemented, what the human reviewed, which verification was actually performed and what remains uncertain. Do not claim unaided authorship or invent AI/human review evidence. The human remains accountable for accepting the work. Do not publish private prompts, local personal file paths, credentials, private correspondence or unauthorized content as proof of transparency.

Before any proposed public change, inspect for secrets, identifying personal data, proprietary inputs, third-party data rights and misleading claims. Use synthetic examples and permitted fixtures. If sensitive material is discovered, stop publication and follow an approved remediation process; do not place the material into an issue or PR as a demonstration. No secret-management system, scanner, CI workflow or access-control configuration is installed by this document.

## Foundation feature issue draft

The GitHub CLI (`gh`) is unavailable in the current environment. **No issue has been created**, and no issue number or URL is assigned. This draft is usable through an approved GitHub interface when the human authorizes issue creation; do not install tools or invent an issue reference as a workaround.

This draft records foundation scope before subsequent source research. Current source statuses live in the register; the later evaluation has its own [uncreated issue brief](sources/initial-api-evaluation.md#feature-issue-brief--not-created-on-github). Historical unverified-source criteria below are not a claim that no later research occurred.

### Title

Establish project requirements, architecture and security baseline

### Purpose

Document a production-oriented Canadian job posting search/indexing product before implementation, preserving the full target scope while making approved choices, unresolved decisions, security requirements and the human-led workflow explicit.

### Scope

- Project README; functional and non-functional product requirements; provisional feature roadmap and dependencies.
- Architecture description and trust boundaries for a Python/Django modular monolith with separately running isolated ingestion workers, PostgreSQL authoritative storage and initial full-text search, and Django templates with selective HTMX.
- Initial security requirements, threat model and access-control expectations, expressed as required design behavior rather than already deployed protections.
- Testing strategy with feature smoke proof, meaningful unit/integration cases, deterministic permitted fixtures and honest measurement/evaluation methods.
- Source evaluation register containing every candidate from the brief, all UNVERIFIED / NOT APPROVED, with evidence, rights, access and reapproval gates.
- Human-led development workflow, explicit commit/push/merge approval gates and AI transparency.
- Five ADRs, `docs/adr/0001-architecture.md` through `docs/adr/0005-canadian-eligibility.md`, record the user-approved system structure, backend, storage/search, frontend and Canadian eligibility decisions. See the [ADR directory](adr/). Their architectural acceptance does not imply implementation or acceptance of this documentation feature.

### Approved decision baseline

- Python and Django; modular monolith with separately running isolated ingestion workers.
- PostgreSQL authoritative data and initial full-text search; Django templates with selective HTMX.
- Public web/API separated from private databases, potential queues/search infrastructure and administrative services.
- Canadian eligibility means explicit Canadian location or remote explicitly open to Canada. Unqualified worldwide remote qualifies absent contradictory restrictions. Unknown or conflicting eligibility is excluded pending clarification. Authorization and sponsorship remain separate facts.

### Non-goals and open decisions

No application code, dependencies, infrastructure/configuration, network collection, adapters, authentication integration, database schema implementation, API implementation or deployments. No source is approved or researched by this feature. Auth provider, hosting, queue/scheduler, schema, API, specific source selection, exact limits and performance budgets remain open. No commit, push, merge or next feature is authorized by this issue draft.

### Acceptance criteria

- [ ] Documents preserve all requested product capabilities; core search before discovery expansion/accounts/alerts is a provisional sequence, not a scope cut.
- [ ] Approved architecture and eligibility decisions are consistent across requirements, architecture and ADRs; open decisions are clearly distinguished.
- [ ] Security documentation covers public/private boundaries, least privilege, auth/access control, secrets, crawler isolation, outbound requests/SSRF, XSS/injection, validation, abuse prevention, privacy/retention, dependency/CI/CD and deployment security without claiming implementation.
- [ ] Testing strategy maps ingestion, lifecycle, dedupe, search, eligibility, accounts, alerts, security and deployment to meaningful tests and feature smoke evidence, includes deterministic permitted fixtures, and contains no fabricated results or thresholds.
- [ ] Source register includes all twelve named candidate categories, keeps each UNVERIFIED / NOT APPROVED, and requires scoped evidence, licensing/content rights, storage/retention, attribution, automated access permission, quotas, human approval and re-evaluation/revocation.
- [ ] Workflow records standing authorization for verified local commits without per-commit review, preserves owner authority over architecture/scope, and requires separate push/merge/deployment approvals; AI assistance and unavailable issue tooling are honestly recorded.
- [ ] Documentation links and planned ADR coverage are reviewed; no unapproved code/configuration/dependency/infrastructure or data collection changes are included.
- [ ] The coordinating reviewer reports actual documentation checks and limitations; no test, formatter, source-research, deployment or benchmark result is fabricated.
- [ ] Continued work stays within the owner's approved direction; unresolved architecture or scope decisions return to the owner rather than being inferred from local-commit authorization.

These boxes are draft acceptance criteria, not completed-task assertions. Check them only against actual review evidence.

### Verification and review plan

Review the documents together for requirement coverage, consistent approved decisions, clear open questions, valid relative links, source authorization boundaries and accurate security/status language. Inspect the proposed changes for unintended implementation or sensitive data. No tests or formatters run during drafting; the coordinating reviewer reports only checks actually performed afterward. Report completed local commits under standing authorization; obtain separate permission for publication and deployment.

### Security and permission considerations

The repository is public. Do not publish secrets, personal details, unauthorized posting content, private evidence or fabricated metrics. No public availability, repository license or robots directive is treated as blanket ingestion/redistribution permission. Documentation must distinguish required future controls from working safeguards. Preserve the owner's authority over features, decisions and all publication actions.
