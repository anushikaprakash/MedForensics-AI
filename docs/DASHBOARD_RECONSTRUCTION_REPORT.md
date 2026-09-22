# Dashboard reconstruction — 10 September 2026

## 1. Exact UI golden master match

Implemented the real dashboard from the single supplied 1536 × 1024 image. All controls, headings, labels, tables, and status indicators are HTML/SVG/CSS. Only decorative regions were extracted. Ten numbered browser rendering passes and a final pass are saved in `outputs/dashboard-reconstruction/`. The result is implemented but does not meet a claim of exact pixel equivalence.

## 2. Files modified

- `app/templates/index.html`: replaced the previous dashboard composition with the new isolated shell, hero, metrics, cases, monitoring rail, and expandable additional metrics. Existing case-scoped dashboard data is reused.

## 3. Files created

- `app/templates/dashboard/shell.html`: dashboard-only header, search, account/notification menus, footer, CSRF-protected logout and presentation controls.
- `app/templates/dashboard/_sidebar.html`: actual navigation routes; case module shortcuts target the most recently updated authorized case or case selection when none exists.
- `app/templates/dashboard/_icons.html`: local SVG line-icon macro; no external icon dependency.
- `app/templates/dashboard/_hero.html`: real heading, investigation CTA, decorative heart and HTML annotations.
- `app/templates/dashboard/_metrics.html`: four cards using real counts and an explicitly unmeasured accuracy value.
- `app/templates/dashboard/_cases.html`: four recent authorized records, actual statuses, readable titles and working links.
- `app/templates/dashboard/_rail.html`: stored findings, actual engine configuration/status, audit activity and honest empty states.
- `app/static/css/dashboard.css`: isolated palette, geometry, type, responsive rules and dashboard light variant.
- `app/static/js/dashboard.js`: local theme toggle, mobile navigation and Escape dismissal.
- `app/static/images/dashboard/heart.webp`, `hospital.webp`, `mountains.webp`: decorative extracted assets.
- `tools/extract_dashboard_art.py`: repeatable decorative extraction from the supplied source; removes original footer lettering before adding real HTML text.
- `tools/render_dashboard_preview.py`: SQLite query-only render of authorized existing records for visual QA; does not change evidence or account credentials.
- `tools/dashboard_visual_check.cjs`: headless Edge screenshot, bounding rectangle, overflow and interaction checks. Credentials, when used, come from environment variables.
- `tests/test_dashboard_reconstruction.py`: asset isolation, real-route, escaping, neutral-state and authentication regressions.
- This report and generated screenshot/geometry QA artifacts.

## 4. Decorative assets created/extracted

Heart: source rectangle (735,80)–(1035,506), 300 × 426, 39,620 bytes. Hospital atmosphere: (240,80)–(734,177), 494 × 97, 1,728 bytes. Mountain region: (0,919)–(1200,1024), 1200 × 105, 10,048 bytes; original decorative lettering removed through local interpolation. Total artwork is approximately 50 KiB. The whole dashboard image is never used as the page background.

## 5–12. Sidebar, header, search, hero geometry, hero typography, heart, environment and annotations

Sidebar is 237 px wide, begins at y=80, and includes the selected navigation treatment, quote and actual release version. Header is 80 px high. Search is x=370, y=19.5, width=564, height=40. The hero is x=249, y=80, width=922, height=426. Heart is x=735, y=80, width=300, height=426. The headline uses a local Times New Roman serif, 63 px on the measured desktop, with the required three lines. The CTA is x=288, y=444.31, width=229, height=41. Annotations are HTML with CSS rules. The hospital background is a reconstructed crop rather than the exact unoccluded environment; this remains a visual difference.

## 13. Threat Monitor match

Right rail x=1186, width=333. Findings are high/critical records from the existing authorization-scoped query, with actual dates and case references. `Latest` describes reload-time data; no fake live feed was added. Long real titles make this panel 361.69 px tall versus approximately 318 px in the master. Text remains readable and untruncated.

## 14. System Health match

Actual six core engine statuses are used. Disabled AI is shown neutrally. An uptime percentage is not available from the existing dashboard data, so the circular display contains a dash and `Engine status`. Its ring is a neutral decorative state, not an uptime chart. Current rectangle: x=1186, y=471.69, width=333, height=224.

## 15. Forensic Activity match

Vertical timeline renders existing case-scoped security audit records. The current preview contains no matching audit rows, so it shows the honest empty state. No example activities were inserted. Current rectangle: x=1186, y=709.69, width=333, height=275.

## 16. Metric row match

Row x=249, y=521, width=922, height=123. Card x positions: 249, 483.84, 723.14, 958. Widths: 221.84, 226.30, 221.86, 213. Real counts are active cases, evidence items and active findings. Secondary counts use verified evidence and high/critical findings. AI accuracy shows `— / Not measured here`; no evaluation value is injected. Invented trend sparklines are omitted.

## 17. Recent Cases match

Table x=249, y=660, width=922. Current height=289.28 because real titles wrap. The master panel is approximately 258 px tall. Columns retain Case ID, Title, Type, Status and Last Updated, with actual values and working case links. No database statuses were renamed to screenshot examples.

## 18–19. Mountain/horizon and footer match

Extracted landscape and warm horizon are present, with real spaced footer text and serif brand. Footer starts at y=1015.69 in this dataset because readable panels extend the document. Landscape is reconstructed from the supplied crop; horizontal scaling and texture removal are remaining differences.

## 20. Color audit

Source samples include sidebar (8,14,19), low sidebar (12,17,23), monitor area (16,17,22), border region (28,36,42). CSS uses dark blue-black surfaces, steel borders, off-white type, cyan, blue, green, amber and red accents. No purple decorative palette was introduced.

## 21. Typography audit

Compared Georgia with Times New Roman through screenshot passes. Times New Roman is closer to the lighter editorial headline and brand. Application type uses Segoe UI/Arial. Exact original font identification is unavailable, so typography is an approximation rather than an exact match.

## 22. Geometry / getBoundingClientRect validation

Every pass records major rectangles in `geometry-01.json` through `geometry-10.json`; `geometry-final.json` also includes the headline and CTA. The primary 1536 × 1024 viewport matches header, sidebar, search, hero, heart, metric row and table starting coordinates closely. Right-rail vertical coordinates and footer position differ due to actual content.

## 23. Vertical scroll status

Normal document scrolling is allowed. Final desktop document height: 1102 px for a 1024 px viewport. No internal scrolling is imposed on the data cards. Account/notification popovers can scroll when long.

## 24. Horizontal overflow status

Validated document scrollWidth equals viewport width at 1536, 1280, 1024 and 390 px. No horizontal overflow was found in those viewports.

## 25. Real data connections

All data continues to come from `app.investigation.workflow.command_center(current_user)`. Cases/counts use the existing scoped queries; findings use recent high/critical findings; activity uses scoped SecurityAuditLog rows; health uses `engine_statuses`; notification menu uses existing case alerts; identity uses `current_user`; version uses `app_version`; search submits to the existing `/search` endpoint. No synthetic records were created to match the image. Digital Twin remains a navigation destination, not a merged dashboard.

## 26. Functional regression results

21 targeted tests passed: dashboard reconstruction and Phase 16 integration. These cover authentication redirects, scope/isolation, real case module routes, safe escaping, assets, neutral values, presentation mode, and the existing integrated workflows. Browser checks passed for rendering without JavaScript errors, responsive overflow, theme toggle, account menu and Escape dismissal. Tests use temporary databases.

Live browser login with the previously supplied password failed once. No password reset or repeated guesses were made. Visual captures therefore use HTML rendered by the actual Flask templates and actual existing authorized records under SQLite query-only mode, served to headless Edge through request interception. Authenticated route regression is covered by test accounts in the test suite; successful live login is NOT claimed. No backend authentication behavior was changed.

## 27. JavaScript changes

One dashboard-only deferred script adds a page-local light/dark switch, mobile navigation toggle, and Escape closing of native details menus. Existing global JavaScript remains unchanged. No animation framework or package was installed.

## 28. Backend changes

No application backend Python, routes, models, migrations, forensic logic, or original evidence files were changed. The new Python utilities are offline artwork/QA tools. Ordinary failed-login audit behavior occurred during the one login check.

## 29. Remaining visual differences

Actual records and user identity differ from the master. Long findings and titles increase panel heights and move lower sections downward. Current audit data is empty. Unavailable accuracy/uptime values remain neutral, and sparklines are omitted because no trend series was supplied. Some line icons and font shapes differ. The reconstructed hospital atmosphere and rescaled landscape are not pixel-identical. These prevent an exact-match completion claim.

## 30. Localhost URL

http://127.0.0.1:5077/ — authenticated dashboard. Development server was started and is reachable; login requires a valid current account password.

## 31. Viewports tested

1536 × 1024 (desktop master), 1280 × 1024, 1024 × 1024, 390 × 1024. Full-page screenshots preserve the document's natural vertical height.

## 32. Final verdict

EXACT UI RECONSTRUCTION INCOMPLETE

The reconstruction is implemented and tested. The verdict reflects the documented remaining differences and live-login limitation, not an inspection-only outcome.
