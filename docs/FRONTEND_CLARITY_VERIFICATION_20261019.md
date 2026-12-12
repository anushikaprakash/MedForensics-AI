# Dashboard and Settings clarity refinement — 19 October 2026

Dashboard, Settings and their shared shell were refined without rebuilding either composition. Cards now use opaque, sharply bordered surfaces; foreground backdrop blur is removed; metadata has stronger contrast; account values and buttons use 16px type. All three visible portraits were replaced with the existing monochrome SVG user icon. The approved medical-and-justice emblem is traced as vector paths, with the MedForensics wordmark preserved.

## 1. Checkpoint and diagnosis

Before editing, the existing working tree was captured at `fd91c6ee841c9247d8bcfb9962ded3e1597f2295`, ref `refs/checkpoints/frontend-clarity-before-20261019`. A temporary Git index preserved existing uncommitted work without moving HEAD or changing the ordinary index. A SHA-256 baseline recorded 1,357 protected files.

The new Dashboard and Settings attachments have identical decoded pixels and dimensions to the original approved assets already in the repository. PNG file hashes differ because their encodings/metadata differ. Comparisons use those unchanged approved pixels.

The hierarchy is `base.html` → `layout/shell.html`, with the Dashboard in `index.html` and Settings in `auth/account.html`. The shared shell owns the header, profile menu, background decoration and fixed navigation. The older shell stylesheet supplies secondary workflow styling; `medforensics-mono-v4.css` supplies the approved monochrome layout. The new scoped clarity sheet follows both.

Measured causes before editing:

- Cards had `backdrop-filter: blur(22px)`; the dock used `blur(24px)`. These blur the backdrop rather than the glyphs directly, but introduce unnecessary translucent foreground compositing. Foreground surfaces now use solid colors/gradients with no backdrop filter.
- Settings descriptions used `#8b929b`; dock metadata used `#7a828b`. The small Courier New strokes and pale colors weakened legibility. Account values and compact buttons rendered at 14px.
- Disabled switches had 0.8 opacity. They remain disabled, with solid, distinct neutral styling.
- The emblem embedded the entire raster reference and applied an SVG color filter. Its actual emblem region was only 81 × 76 source pixels.
- Portraits were CSS crops of the approved Dashboard photograph in three places: shared account control, Lead Investigator, and Account Settings. Those crops and their CSS rules have been removed.
- Central artwork used independently stretched background dimensions. At a **3840 × 2160 CSS viewport**, the heart rendered at approximately **1596 × 324px**, and the shield at **1404 × 210px**. These were visibly distorted and enlarged far beyond their source regions.
- There was **no text-ancestor blur, CSS zoom, or scaling transform** in the measured pages. Visible text already had a 14px floor; the problem was not universally undersized CSS declarations. These correct properties were preserved.

Before captures and the computed audit are in [before/](../outputs/frontend-clarity-20261019/before/).

## 2. Changed frontend files

Only these six production presentation files changed relative to the new checkpoint:

| File | Change |
|---|---|
| [medforensics-clarity.css](../app/static/css/medforensics-clarity.css) | New scoped rendering/typography module; opaque cards, contrast, borders, neutral avatar, Dashboard chart/case refinement, Settings spacing, bounded art, dark-theme colors and ultra-wide width limits. |
| [medforensics-mono-v4.css](../app/static/css/medforensics-mono-v4.css) | Removes unused portrait sprite rules; retains the established page/workspace layouts. |
| [layout/shell.html](../app/templates/layout/shell.html) | Loads the clarity stylesheet with cache revision and renders the neutral circular SVG user control. Existing search, menus, CSRF logout, routes and dock actions remain. |
| [layout/_brand.html](../app/templates/layout/_brand.html) | Uses vector contours traced from the approved emblem instead of a filtered raster image; wordmark/tagline remain real text. |
| [index.html](../app/templates/index.html) | Neutral investigator icon; visible chart counts use existing evidence bindings; clearer chart caption; SVG recent-case arrow. |
| [auth/account.html](../app/templates/auth/account.html) | Neutral account icon; existing three-row grid, actions, policy states and data bindings remain. |

Verification-only changes:

- [run_browser_qa.py](../tests/frontend/run_browser_qa.py): configurable test spec/output directory; retains the isolated SQLite online-backup workflow and normal CSRF login.
- [browser.spec.cjs](../tests/frontend/browser.spec.cjs): configurable output directory for the existing regression suite.
- [clarity.spec.cjs](../tests/frontend/clarity.spec.cjs): actual viewport/DPR, computed fonts/effects/contrast, geometry, portraits, art proportions, clearance and interaction checks.
- [compare_clarity.py](../tests/frontend/compare_clarity.py): reproducible native-pixel comparisons and computed summary.
- This verification document.

## 3. Shared typography and rendering

Actual computed families are **Times New Roman** and **Courier New**. No font files, browser zoom, text scaling, font-smoothing tricks or rasterized interface text were introduced.

| Role | Computed sizes |
|---|---|
| Desktop Dashboard / Settings hero | 60px Times New Roman, bold |
| Dashboard hero on narrow screens | 48px Times New Roman, bold |
| Card headings | 24px Times New Roman, bold |
| Main counts | 30–40px Times New Roman; overview 38px, status 32px |
| Body, account values, action buttons | 16px Courier New |
| Technical metadata / table values | 14–15px Courier New |
| Dock labels | 14px Courier New, bold |

Every final audited visible text node is at least **14px**. Sampled computed field, label, metadata, audit-table and navigation contrast is at least **7.085:1** against its opaque/gradient surface. This is a measured sample of those foreground roles, not a claim about every pixel of the atmospheric artwork. Recent-case photographs have a dark overlay bounded to at most approximately `#444` even over a white source pixel, keeping their white text clearly separated.

No measured foreground element on Dashboard or Settings has blur, backdrop filtering, reduced opacity, zoom or a scale transform. Blur remains only in the separate decorative `.medical-scene` layer. Profile controls, interface icons, rings, bars and the emblem are vector or native CSS/HTML.

[Phase 2 shared header](../outputs/frontend-clarity-20261019/phase2/after/shared-header.png) · [computed rendering summary](../outputs/frontend-clarity-20261019/computed-rendering-summary.json) · [complete computed audit](../outputs/frontend-clarity-20261019/after/clarity-audit.json)

## 4. Dashboard comparison and alignment

The investigator/overview left column, central hero/heart, analysis/status right column, and lower risk/recent-case row remain in their original grid areas. Data still comes from the existing authorization-scoped dashboard projection. Counts and case titles were not replaced with reference examples.

Chart bars now show the existing per-case evidence counts as well as their real case suffixes. Legends and metrics have clearer spacing, the ring diagrams remain SVG, and recent-case body text is 16px against a stronger photographic overlay.

At the exact 1448 × 1086 reference viewport, upper columns begin at y=124px. Their bottoms align at y≈757.88px. Risk Assessment and Recent Cases share y≈775.88px and the same height. No measured sibling cards overlap. The heart retains its approximately 605:357 source proportions and is capped at 605 × 357 CSS pixels. At the reference width it renders approximately 560 × 331px.

[Before/after Dashboard](../outputs/frontend-clarity-20261019/dashboard-before-after.jpg) · [approved/reference comparison](../outputs/frontend-clarity-20261019/dashboard-reference-comparison.jpg) · [1920px capture](../outputs/frontend-clarity-20261019/after/dashboard-1920x1080-dpr1.png) · [bottom content](../outputs/frontend-clarity-20261019/after/dashboard-bottom.png)

Differences from the reference are explicit: mandated Times/Courier typography, the MedForensics name without AI, larger readable metadata, neutral avatars, real saved records, and truthful status values. Longer records and larger text add natural scrolling. The photographic background and recent-case source photos remain the existing substitutes, as documented in the preceding asset inventory.

## 5. Settings and navigation

The exact desktop grid is preserved:

1. Account Settings | centered Settings hero/security illustration | Security & Authentication.
2. Notifications | Integrations | Theme Preferences.
3. System Preferences | Audit Log Preview spanning the remaining two columns.

At the reference width, all row-one panels begin at y=124px and share approximately 427.75px height; row two begins at y≈565.75px and shares approximately 330.98px height; row three begins at y≈910.73px. The audit table uses readable 15px values with internal horizontal scrolling for complete columns. Longer audit records increase row height naturally.

Account values remain real and read-only where the backend does not support editing. Password management retains its existing route. Theme and density remain functional local preferences. Unsupported MFA and notifications remain explicitly unavailable/disabled. Meridian status comes from the existing API, and audit rows are fetched from the existing authorized audit workspace. No IP addresses are invented.

The shield is centered within its own hero and keeps its source proportions, bounded to 510 × 224 CSS pixels. It never overlaps neighboring cards. At the reference width it renders approximately 495 × 218px.

[Before/after Settings](../outputs/frontend-clarity-20261019/settings-before-after.jpg) · [approved/reference comparison](../outputs/frontend-clarity-20261019/settings-reference-comparison.jpg) · [1920px capture](../outputs/frontend-clarity-20261019/after/settings-1920x1080-dpr1.png) · [lower panels and clearance](../outputs/frontend-clarity-20261019/after/settings-bottom.png)

Additional **1448 × 1440 actual viewport** delivery captures show every panel and the dock together: [Dashboard](../outputs/frontend-clarity-20261019/delivery/after/dashboard-complete.png), [Settings](../outputs/frontend-clarity-20261019/delivery/after/settings-complete.png). These are additional tall-view captures, separate from the unchanged-dimension before/after comparisons.

One shared dock remains in use. At a fixed 1536 × 864 viewport, **dock and individual navigation-link position differences are 0px** across Dashboard, Settings and Cases. Back, forward and refresh also preserve geometry. The 64px desktop dock, responsive narrow dock, active states, history buttons, Tools menu and timestamp remain intact. Minimum measured end-of-scroll clearance above the dock is **35.76px**. Ultra-wide layouts are bounded rather than stretching tiny artwork across the screen.

Navigation screenshots: [Dashboard](../outputs/frontend-clarity-20261019/after/dashboard-navigation.png), [Settings](../outputs/frontend-clarity-20261019/after/settings-navigation.png), [Cases](../outputs/frontend-clarity-20261019/after/cases-navigation.png). Measurements: [results.json](../outputs/frontend-clarity-20261019/after/results.json).

## 6. Final browser and functional validation

Actual MS Edge viewport dimensions, with browser zoom at its default 100%:

| CSS viewport | Device pixel ratio | Dashboard / Settings |
|---|---|---|
| 1448 × 1086 | 1 | Exact-size, matching-aspect approved comparison |
| 1536 × 864 | 1 | Pass |
| 1920 × 1080 | 1 | Pass |
| 3840 × 2160 | 1 | Pass |
| 1920 × 1080 | 2 | Pass; actual 3840 × 2160 screenshot output |
| 768 × 1024 | 1 | Pass |
| 390 × 844 | 1 | Pass |

The 4:3 approved references are compared at their actual 4:3 dimensions. They were not stretched into the required 16:9 test viewports. Native-resolution captures for every test size are in [after/](../outputs/frontend-clarity-20261019/after/).

- **15 final clarity renders passed**, with no page overflow, primary-card overlap, clipped measured controls, dock overflow, undersized text, visible portrait, raster emblem, distorted artwork, forbidden foreground effects or JavaScript exceptions.
- **38 existing cross-route browser audits passed**, preserving Cases, Tools, Start Investigation, Evidence, Reports and the overview/AI/forensic workspaces at desktop, tablet and phone widths.
- Browser interactions passed for account menu → Settings, Start Investigation, real recent-case destinations, shared Cases navigation, Tools access, saved-record search and severity/date/reset/empty states, real authorized audit preview, persisted Light/Dark theme, density, six tool guidance panels, existing PDF download, connector retry/settled loading, Meridian selection, and history/refresh.
- The actual connector status returned **OFFLINE**. A browser-only network-failure injection separately verified the truthful **Unavailable** state; it did not alter the API or saved data. Live Meridian authentication is not claimed.
- **23 focused frontend/investigation/report integration tests passed**. The first run caught a stale cache-version assertion; the expected version prefix was retained while a new revision and stylesheet ensure cache refresh. The final suite is green.
- All **116 Jinja templates parse**. Both browser specs pass Node syntax checks.

Browser tests run the actual Flask application against an online backup of its existing SQLite database. A randomly credentialed verification account exists only in that copy. No operational cases/evidence/reports were manufactured for screenshot appearance. The local application is running at `http://127.0.0.1:5077/`; its normal sign-in remains required.

Logs/data: [integration tests](../outputs/frontend-clarity-20261019/frontend-integration-tests.log), [cross-route browser tests](../outputs/frontend-clarity-20261019/browser-preservation-tests.log), [clarity results](../outputs/frontend-clarity-20261019/after/results.json), [preservation browser audit](../outputs/frontend-clarity-20261019/preservation/browser-audit.json).

## 7. Backend preservation

**No production backend, Python application source, model, migration, route, authorization service, evidence engine, connector implementation or report generator changed.** SHA-256 comparison confirms all **1,357 protected files unchanged**. The checkpoint-to-final source diff records the precise six production presentation changes and verification-only additions.

[Backend preservation evidence](../outputs/frontend-clarity-20261019/backend-preservation.json) · [exact source diff](../outputs/frontend-clarity-20261019/frontend-source.diff) · [changed-file inventory](../outputs/frontend-clarity-20261019/changed-files.json)

## 8. Remaining limits

- The original heart/DNA and security illustrations are raster regions roughly 605 × 357 and 505 × 224 source pixels. Their proportions and size limits are corrected, but they do not gain native 4K detail. Their atmospheric softness is intentional decoration; the foreground interface is independently rendered. A higher-resolution original would improve those exact illustrations without changing the approved design.
- This is a clarity/fidelity refinement, not a pixel-identity claim. Dynamic content, requested fonts, readable sizing and truthful unsupported states necessarily differ from the example screenshots.
- Settings and long Dashboard records scroll naturally at shorter/reference-sized viewports. Bottom captures show all lower content clearing the dock; complete audit columns scroll inside their panel.
- Meridian was offline. Its real API, retry and failure presentation were tested; successful live authentication against a running service was not available.
- The complete research/model suite was not rerun. Testing targets the changed frontend and preserved investigation/report workflows; protected backend hashes provide independent source-preservation evidence.

Reproduce from the repository root in PowerShell:

```powershell
$env:MF_UI_SPEC='clarity.spec.cjs'
$env:MF_UI_OUTPUT='outputs/frontend-clarity-20261019'
.venv/Scripts/python.exe tests/frontend/run_browser_qa.py
.venv/Scripts/python.exe tests/frontend/compare_clarity.py
$env:MF_UI_SPEC='browser.spec.cjs'
$env:MF_UI_OUTPUT='outputs/frontend-clarity-20261019/preservation'
.venv/Scripts/python.exe tests/frontend/run_browser_qa.py
```

Local Edge/loopback/native-process permission is required for these browser checks. No deployment or external service change was made.
