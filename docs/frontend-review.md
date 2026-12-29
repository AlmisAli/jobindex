# Frontend redesign review

Implementation revision: `c0bdfbf`.

Issue: [#11](https://github.com/AlmisAli/jobindex/issues/11). Implementation branch: `feat/frontend-redesign`.

## Data and environment boundary

The ordinary local product at `http://localhost:8000/` retained its existing `jobindex_dev` database and returned **zero public jobs** in both HTML and JSON. No source was approved or fetched to fill the interface.

Populated screenshots and flows used a separate temporary web process against **`jobindex_test`**, using original repository fixtures (`notifications.test_fixtures.PublicAlertFixture` and catalog test location/compensation helpers). The initial 25 distinct fictional jobs exercised the real permission views, SQL filters/counts/sorts, 20-row keysets and account persistence. Follow-up 1024/360px, loading/error and withdrawal checks used one original fixture with no compensation supplied. Invented test permissions are not real authorization. Repeated fixture titles and small fixture salary values are not representative market data. All review rows were removed before the final regression suite; they were never inserted into the user's ordinary catalog.

Mail used the actual notifier and loopback Mailpit with fictional `.invalid` recipients, not Resend or an external relay. Only this review's three captured messages were removed afterward. Application/source URLs were inspected for correct destinations and safe link attributes; fictional external destinations were not visited.

## Observed verification

- Complete PostgreSQL suite: **208 tests, OK, one Windows symlink-privilege case skipped**. Executed with an isolated migration-capability environment and `jobindex_test`: `python manage.py test --settings=jobindex.settings_test --keepdb --noinput`.
- Migration consistency: `python manage.py makemigrations --check --dry-run --settings=jobindex.settings_test` reported `No changes detected`.
- `docker build --tag jobindex-frontend:review .` succeeded, including production manifest/static compression: six static files copied, eighteen post-processed. No image was pushed or deployed.
- Actual Chromium browser flows: keyword/location search; keyboard location selection from permitted SQL data; removable chips; sidebar collapse; mobile filter dialog and explicit Apply; pay-context validation; server sort; 20/5 forward paging and history restoration; split details and mobile Back; genuine save/unsave and search save/delete; per-search/global consent; password visibility/change; signup, verification and reset via local captured mail; unsubscribe confirmation/POST; permanent deletion; invalid capability screens.
- Delayed search request exercise observed loading skeletons and cancellation without an older response replacing the latest query. An injected 503 produced a visible retained-search error; Retry returned to actual backend results. An already scheduled debounce did not close an open filter dialog.
- Reproduced and corrected confirmed-withdrawal defects: a detail 404 left a stale shown count; a save 404 retained the old card/detail; a missing selected-job permalink hid mobile results. After correction, both failed detail and save removed source content, reported `0 shown · Availability changed.`, offered recovery, and left unavailable mobile links on usable results. Standalone withdrawal also clears the source-derived document title. These checks used an actual scope withdrawal, not a fabricated 404.
- JavaScript-disabled browser: native search returned zero matching rows, native next-page navigation returned five fixture rows, and a native detail link opened the real server-rendered detail and source application link.
- Light/dark persisted across navigation/reload. System mode responded to emulated dark/light OS preferences; reduced motion yielded a `0s` button transition. Blocking local storage left a usable search with no script errors.
- Ordinary HTML/API responses retained no-store behavior and the product CSP: scripts, styles, images, fonts and connections restricted to self; no inline-script allowance, external fonts, logos or UI libraries.
- Keyboard menus and native modal Tab/Escape were exercised; background page controls never received focus while the dialog was modal. Native Chromium may allow a stop in browser chrome, rather than trapping browser UI itself. Sort controls and filter chips measured 44px high at 1024px and 360px.
- Text-token contrast was calculated after correcting translucent placeholders: light body/muted/placeholder/primary pairs were 14.45/4.66/5.01/5.39:1; dark pairs were 15.57/8.13/7.28/8.35:1. This is a check of those pairs, not full WCAG certification.

The suite includes meaningful permission/field-redaction, display-versus-API, count/suggestion, sort/keyset, ownership and mutation regressions. Browser inspection supplements it; this is not an automated cross-browser/accessibility certification or a real-source relevance/load study.

## Screenshot review

Reviewed in Chromium on Windows at CSS viewports **1440×1000 desktop**, **1024×1000 and 820×1180 tablet**, and **390×844 and 360×800 mobile**, with light and dark search captures at every width. The host uses display scaling, so image pixel dimensions differ from CSS viewport dimensions. Desktop results and details scroll independently; mobile details have a fixed application/save bar. Account checkbox/help layout, saved-card alignment, full-width recoverable errors and source-withdrawal states were corrected during review. Narrow search/account/auth surfaces had no horizontal overflow.

### Ordinary catalog — no fixture listings

![Ordinary local catalog with zero public jobs](screenshots/catalog-empty-desktop-light.webp)

### Isolated fictional-fixture workspace

![Desktop dark search with isolated fictional fixtures](screenshots/search-desktop-dark.webp)

| Surface | Light | Dark |
| --- | --- | --- |
| Desktop search | [Screenshot](screenshots/search-desktop-light.webp) | [Screenshot](screenshots/search-desktop-dark.webp) |
| Tablet search, 1024px | [Screenshot](screenshots/search-tablet1024-light.webp) | [Screenshot](screenshots/search-tablet1024-dark.webp) |
| Mobile search, 360px | [Screenshot](screenshots/search-mobile360-light.webp) | [Screenshot](screenshots/search-mobile360-dark.webp) |
| Tablet search | [Screenshot](screenshots/search-tablet-light.webp) | [Screenshot](screenshots/search-tablet-dark.webp) |
| Mobile search | [Screenshot](screenshots/search-mobile-light.webp) | [Screenshot](screenshots/search-mobile-dark.webp) |
| Mobile filters | [Screenshot](screenshots/filters-mobile-light.webp) | — |
| Mobile job details and actions | — | [Screenshot](screenshots/detail-mobile-dark.webp) |
| Sign in | [Screenshot](screenshots/login-mobile-light.webp) | — |
| Signup | [Screenshot](screenshots/signup-mobile-light.webp) | — |
| Account settings | [Screenshot](screenshots/account-mobile-light.webp) | — |
| Saved jobs | [Screenshot](screenshots/saved-jobs-desktop-light.webp) | — |
| Saved searches | [Screenshot](screenshots/saved-searches-desktop-light.webp) | — |
| Mobile detail, 360px | [Screenshot](screenshots/detail-mobile360-light.png) | — |
| Loading | [Screenshot](screenshots/search-loading-desktop-light.webp) | — |
| Retryable error | [Screenshot](screenshots/search-error-desktop-light.webp) | — |
| Confirmed withdrawal | [Screenshot](screenshots/withdrawn-job-desktop-light.webp) | — |

Human acceptance, Safari/Firefox and assistive-technology review, real source authorization, production deployment and real delivery verification remain separate gates. No real listings, salaries or usage statistics were fabricated for the product.
