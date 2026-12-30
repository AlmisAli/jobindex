# Frontend redesign review

## Component workspace revision

Tracking: [#13](https://github.com/AlmisAli/jobindex/issues/13), branch `feat/component-ui-live-sources`.

The current direction is a compact, warm off-white/ink workspace with deep-teal actions and amber fixture notices. The existing stylesheet's tokens and layout rules were changed in place rather than layered with a second theme. Desktop keeps independently scrollable results/details and a narrow filter rail; mobile retains the native modal filter drawer and focused details view. Empty results use one full-width compact surface, not an empty details column. Accounts retain their existing forms, CSRF handling and native fallbacks.

### Reproducible, self-hosted assets

Run `npm ci --ignore-scripts` followed by `npm run build:frontend` before Django `collectstatic` or starting a host preview. Keep npm optional dependencies enabled: Tailwind's native compiler and esbuild's platform binaries are provided by locked optional packages. Production needs no Node runtime, CDN, external fonts or browser compiler.

`frontend/build.mjs` compiles Tailwind utilities from `frontend/input.css`, bundles only Flowbite's class-based Collapse component from `frontend/components.js`, copies HTMX locally, and generates the subset Lucide symbol sprite while preserving the existing Django icon include names. Outputs live in `catalog/static/catalog/`: `utilities.css`, `components.js`, `htmx.min.js`, `icons.svg`, and `THIRD_PARTY_LICENSES.txt`. The build copies upstream license texts (including Lucide's Feather-derived notices). Exact direct versions and all transitive integrity hashes are recorded in `package.json`/`package-lock.json`.

Tailwind utilities provide real layout/spacing/type treatments for the fixture notice, workspace badge and disclosure control. Flowbite's actual Collapse implementation controls “How filters work”; only this class-based component is bundled, avoiding Popper's inline position styles and retaining the existing accessible native dialog/menu controllers. Its content stays visible without JavaScript.

HTMX owns search/detail HTML requests through its documented `ajax` API and a custom response handler. Existing `app.js` continues to own sequence guards, AbortController cancellation, history restoration, focus, selected cards and confirmed-404 withdrawal clearing. There are no competing `hx-*` handlers or duplicate fetch requests for that HTML. JSON autocomplete and CSRF-protected save mutations keep their existing fetch contracts. HTML requests retain `X-Jobindex-Fragment: search`/`detail`; response status, Retry-After and text remain available to the existing controller.

The base template configures `allowEval:false`, `allowScriptTags:false`, `includeIndicatorStyles:false`, `selfRequestsOnly:true`, `historyCacheSize:0` and disables HTMX history ownership. No inline scripts, `hx-on`, evaluation triggers or injected indicator styles are needed; the self-only CSP remains unchanged.

`local_visual_fixture` adds an unmistakable amber banner and labels on cards/details, omits all account endpoints/assets, and renders disabled save/apply controls. Catalog URL names stay within the separate fixture workspace. Fixture source/application URLs are not exposed as outbound actions. Nothing in this template context grants ingestion permission or represents a live listing.

### Library references reviewed

- [Tailwind CLI installation](https://tailwindcss.com/docs/installation/tailwind-cli): static compilation and explicit source scanning.
- [Flowbite official repository guide](https://github.com/themesberg/flowbite#install-using-npm): Tailwind v4 plugin/theme integration; installed official `flowbite` README and Collapse implementation were reviewed. The live Flowbite docs endpoint returned HTTP 429.
- [HTMX JavaScript API](https://htmx.org/api/): programmatic AJAX context/handler and CSP configuration.
- [Lucide static assets](https://lucide.dev/guide/static): static SVG/sprite delivery, without client-side icon mutation.

### Current observed verification — 2026-12-30

- Frontend build succeeded with the locked dependencies; `npm audit` reported **zero known vulnerabilities**. The production Docker build succeeded with ten static files copied and thirty post-processed. Runtime inspection confirmed UID 10001, a static manifest, no Node binary and no visual-fixture modules; no image was pushed/deployed.
- Full PostgreSQL suite: **243 tests, OK, two platform-specific cases skipped**, using `python manage.py test --settings=jobindex.settings_test --keepdb --noinput` (79.478 s). Fixture isolation, parser validation, ownership/publication rules and HTTP 429 due-time behavior are covered.
- Actual Chromium: 1440px light/dark desktop and 390/360px mobile; 36 fictional rows with 20/16 paging and stable backward navigation; Python/Django, remote and salary filters; sorting; keyboard location selection; Flowbite disclosure; theme persistence; mobile modal filters/details. No horizontal overflow in the exercised narrow views. The generated Flowbite plugin disables its forms reset so native radio controls remain usable under the self-only CSP.
- Actual HTMX fragment headers/configuration were inspected. A delayed search was aborted without replacing newer results; an injected 503 retained the query and Retry recovered. A JavaScript-disabled tab exercised native search/details. Scope withdrawal in an isolated disposable database returned a real 404 and removed stale cards/details/counts.
- Live Jobicy catalog: three permission-filtered results at 23:17 UTC; search, title sorting and USD salary filtering returned actual matching rows. A disposable account saved a job in the card/detail workspace, persisted a saved search and rendered source attribution in Saved jobs. Save/unsave synchronization and missing-CSRF rejection (403) were also exercised in the isolated database runtime. The account and its saved state were deleted through the real UI. Live mobile filters and supplied-source Apply links were exercised without following outbound application links; both final live tabs reported no browser errors.
- [The live-cycle report](local-development.md#jobicy-live-cycle-evidence--2026-12-30) distinguishes the first measured feed sample from the refreshed catalog. These checks are not a representative relevance study, cross-browser/accessibility certification, source-status completeness guarantee or human acceptance.
- Windows scheduler runtime correction: the safe system-environment allowlist preserves `SYSTEMDRIVE`, preventing Windows child runtimes from expanding it into a literal workspace cache directory. An actual child `cmd.exe` resolved the correct drive; the seven scheduler regressions passed with one POSIX-only skip. Scheduler restart preserved PostgreSQL due state and launched no early fetch.

### Current fictional screenshot review

All populated captures below contain **original fictional roles in the separate local visual profile**, never real market claims. Desktop uses the shared templates with independently scrollable results/detail panes; mobile uses a modal filter drawer and focused detail view. The empty capture records the ordinary catalog before real-source activation, not its present count.

| Desktop light | Desktop dark |
| --- | --- |
| ![Fictional desktop light workspace](screenshots/components-desktop-light.png) | ![Fictional desktop dark workspace](screenshots/components-desktop-dark.png) |

| Mobile light | Mobile dark | Mobile detail |
| --- | --- | --- |
| ![Fictional mobile light filters](screenshots/components-mobile-light.png) | ![Fictional mobile dark workspace](screenshots/components-mobile-dark.png) | ![Fictional mobile detail](screenshots/components-detail-mobile-dark.png) |

![Compact ordinary empty state before live activation](screenshots/components-empty-desktop.png)

The older evidence below is **historical**, retained for the earlier redesign only.

## Historical redesign review

Historical implementation revision: `c0bdfbf`.

Historical implementation branch: `feat/frontend-redesign`.

### Historical data and environment boundary

The ordinary local product at `http://localhost:8000/` retained its existing `jobindex_dev` database and returned **zero public jobs** in both HTML and JSON. No source was approved or fetched to fill the interface.

Populated screenshots and flows used a separate temporary web process against **`jobindex_test`**, using original repository fixtures (`notifications.test_fixtures.PublicAlertFixture` and catalog test location/compensation helpers). The initial 25 distinct fictional jobs exercised the real permission views, SQL filters/counts/sorts, 20-row keysets and account persistence. Follow-up 1024/360px, loading/error and withdrawal checks used one original fixture with no compensation supplied. Invented test permissions are not real authorization. Repeated fixture titles and small fixture salary values are not representative market data. All review rows were removed before the final regression suite; they were never inserted into the user's ordinary catalog.

Mail used the actual notifier and loopback Mailpit with fictional `.invalid` recipients, not Resend or an external relay. Only this review's three captured messages were removed afterward. Application/source URLs were inspected for correct destinations and safe link attributes; fictional external destinations were not visited.

### Historical observed verification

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

### Historical screenshot review

Reviewed in Chromium on Windows at CSS viewports **1440×1000 desktop**, **1024×1000 and 820×1180 tablet**, and **390×844 and 360×800 mobile**, with light and dark search captures at every width. The host uses display scaling, so image pixel dimensions differ from CSS viewport dimensions. Desktop results and details scroll independently; mobile details have a fixed application/save bar. Account checkbox/help layout, saved-card alignment, full-width recoverable errors and source-withdrawal states were corrected during review. Narrow search/account/auth surfaces had no horizontal overflow.

#### Historical ordinary catalog — no fixture listings

![Ordinary local catalog with zero public jobs](screenshots/catalog-empty-desktop-light.webp)

#### Historical isolated fictional-fixture workspace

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
