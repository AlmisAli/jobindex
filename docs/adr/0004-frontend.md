# ADR 0004: Django templates with selective HTMX

Status: accepted by the user during planning. The Django-template/progressive-enhancement architecture is implemented; the redesign uses local native JavaScript rather than introducing the planned HTMX library.

## Problem

Public job and search pages should be crawlable, accessible and interactive without adding a separate application/runtime unless the user experience requires it. The website and public API should share publication rules and search logic.

## Alternatives

1. **Django templates with selective HTMX:** server-rendered pages, one application stack and incremental HTML updates. Less client-state machinery; highly interactive experiences may need more JavaScript and demonstrate less React-specific work.
2. **Next.js with a Django API:** React ecosystem and server rendering, suited to rich interaction. Adds a frontend runtime, contracts and authentication/deployment integration.
3. **React SPA with a Django API:** explicit frontend/backend split and rich interaction. Requires extra rendering work for public job-page SEO and separate client-state/build management.

## Decision and reasoning

Choose option 1. Render public pages in Django and add HTMX only where partial updates improve the experience. Keep core search navigable with ordinary links/forms and no JavaScript. A public API remains in scope; templates need not make internal HTTP calls to it when shared application logic suffices.

This does not select a CSS framework, frontend asset toolchain, HTMX version or API library.

Implementation note: the consumer frontend now fetches same-origin Django-rendered HTML fragments with a small local controller. Native fetch/AbortController handle debouncing, cancellation, history, split details and modal interactions without another dependency. Ordinary links/forms remain the fallback, and HTML does not substitute API permission for display permission. The original alternatives/decision above record the planning choice; [current browser evidence](../frontend-review.md) describes the delivered implementation.

## Consequences

- One application stack for public HTML and backend behavior.
- Shared safe publication/search logic must prevent UI/API disagreements.
- Full-page and partial responses need consistent authorization, safe rendering and cache behavior.
- Source HTML is never trusted just because a response fragment is server-rendered; templates and injected fragments require safe content handling.
- Keyboard navigation, focus, result announcements, validation and ordinary browser navigation require actual surface verification.

## Verification obligations

Use the actual browser for full-page and fragment flows, back/forward navigation, keyboard use and no-JavaScript core search. Confirm malicious source content does not execute in full or partial renders. Record observed results separately from these obligations; the implemented frontend's review packet is linked above.

Previous: [ADR 0003](0003-storage-and-search.md). Next: [ADR 0005 — Canadian eligibility](0005-canadian-eligibility.md).
