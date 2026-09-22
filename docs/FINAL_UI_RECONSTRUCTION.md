# MedForensics UI reconstruction — 12 September 2026

## 1. Active login template

app/templates/auth/login.html, now extending auth/login_shell.html for MedForensics.
The separate Meridian login retains its old content in auth/_legacy_login.html.

## 2. Active authenticated base template

layout/shell.html, reached through base.html and the dashboard/shell.html alias.
Temporary LOGIN and AUTH HTML markers were observed over live HTTP on login, home,
Cases, Readiness, Audit and Account before redesign. Markers were then removed.

## 3. Why the earlier result did not show these images

The earlier task explicitly preserved the dark theme and login and changed only the
sidebar. In addition, the narrow preview collapses the sidebar. The current task
supersedes that restriction: both the login and authenticated skin are now changed.
This run confirmed one listener on port 5077, restarted only the owned development
server and loaded the new versioned stylesheets. No authentication bypass was used.

## 4. Login files modified

auth/login.html, auth/login_shell.html, auth/_legacy_login.html,
static/css/login-spec.css and static/js/login-spec.js.
The real username/password fields, hidden CSRF token, next parameter, POST and
flashed messages remain. Password visibility is a local form affordance.

## 5. Dashboard files modified

static/css/product-spec.css controls the new presentation of existing dashboard
partials. Real metric, case, finding, system and audit projections remain unchanged.
The decorative hero plate replaces the old dark art visually; HTML owns its text,
CTA and annotations. The previous heart image is hidden, not a second live graphic.

## 6. Shared shell files modified

layout/shell.html loads the versioned product stylesheet, dashboard/_icons.html
adds consistent line icons, and static/js/dashboard.js starts with the specified
light presentation rather than allowing an old saved theme to override it.
The existing shared sidebar, its route mappings and permission guards are retained.

## 7. Decorative assets

Local files in app/static/images/medforensics:

- login-hospital.webp: extracted/reconstructed hospital scene without any login UI.
- hero-hospital.webp: hospital/anatomical-heart plate without UI or lettering.
- mountain-panorama.webp: continuous mountain footer without lettering.

The built-in image-generation tool was used to remove UI from the supplied artwork.
No full supplied screenshot is used as a flattened page. Intermediate extraction
PNGs and mountain-detail.webp are retained as working assets, not loaded by the
final pages. tools/prepare_ui_art.py records the source crops.

Prompt set: preserve the supplied composition, heart placement, hospital geometry
and blue lighting; remove all typography, buttons, cards and controls from the
login/hero plates; remove lettering and the partial card from the mountain strip.
Inpaint only the removed areas. Keep outputs decorative and text-free.

## 8. Old navbar

The MedForensics authenticated shell has no old horizontal navbar. The separately
owned Meridian application is not redesigned or merged into MedForensics.

## 9. Sidebar mapping

| Label | Existing route |
|---|---|
| Command Center | / |
| Cases | /cases |
| Evidence | /cases/<case_id>/evidence |
| Analysis | /cases/<case_id>/findings |
| Timelines | /cases/<case_id>/timeline |
| AI Insights | /cases/<case_id>/ai |
| Readiness | /admin/readiness |
| Audit | /audit |
| Research & Evaluation | /research |
| Edge Lab | /edge/devices |
| Search | /search |
| Users | /admin/users |
| Demo Center | /demo |
| Reports | /cases/<case_id>/reports |
| Threat Detection | /detection/rules |
| System Health | /security/status; authorized fallback /system-architecture |
| Project Administrator | /admin/users/<current_user.id> |
| About | /about |
| Settings | /account |
| Present | POST /presentation-mode |
| Sign out | POST /logout |

Case scope and role restrictions are unchanged. Navigation has four sections and an
independent vertical scroller. Utilities remain accessible at the bottom.

## 10. Login visual comparison

At 1536px, the card begins at x832/y150, width488, with normal no-message height771;
the image card begins at x832/y150, width487, height768. Major composition, artwork,
heading positions, fields and submit geometry were compared in the running browser.
The background is a clean artwork plate, with all text and controls rendered in HTML.

## 11. Dashboard visual comparison

Hero: x260/y80, width911, height430. Image hero: x237/y80, width934, height430.
The 23px difference accommodates the explicitly required 260px expanded navigation.
Right rail begins at x1183/y96, width337, matching the specified horizontal geometry.
Real long case/finding titles increase row and rail height; data is not clipped or
rewritten to force the supplied demo values.

## 12–29. Workspace results

| Item | Page | Result |
|---|---|---|
| 12 | Cases | Shared skin, HTTP 200; actual search form submitted successfully |
| 13 | Evidence | Shared skin, HTTP 200; existing intake and inventory preserved |
| 14 | Analysis | Shared skin, HTTP 200; existing findings preserved |
| 15 | Timelines | Shared skin, HTTP 200; chronology workspace preserved |
| 16 | AI Insights | Shared skin, HTTP 200; disabled-safe AI state preserved |
| 17 | Readiness | Shared skin, HTTP 200; 12 checks displayed |
| 18 | Audit | Shared skin, HTTP 200; existing records and filters preserved |
| 19 | Research & Evaluation | Shared skin, HTTP 200 |
| 20 | Edge Lab | Shared skin, HTTP 200 |
| 21 | Search | Shared skin, HTTP 200 |
| 22 | Users | Shared skin, HTTP 200; administrator guard preserved |
| 23 | Demo Center | Shared skin, HTTP 200; no demo execution triggered |
| 24 | Reports | Shared skin, HTTP 200; no reports regenerated |
| 25 | Threat Detection | Shared skin, HTTP 200 |
| 26 | System Health | Shared skin, HTTP 200 |
| 27 | Project Administrator | Shared skin, HTTP 200 |
| 28 | About | Shared skin, HTTP 200 |
| 29 | Settings | Shared skin, HTTP 200 |

## 30. Tests

98 automated tests passed across shared shell, sidebar migration, dashboard,
Phase 16 integration, Phase 11 security, architecture separation and final UI tests.
Live browser: 19 destinations at 1536, 1440,1366px = 57 successful layout checks.
Live HTTP: normal CSRF login POST 302 to /, then all 19 destinations HTTP 200,
session preserved, one active link, shared stylesheet loaded.
These checks are not a new exhaustive certification of every forensic workflow.

## 31. Screenshots

outputs/ui-spec contains the login captures, individual authenticated page captures,
browser-checks.json and http-checks.json. Command-Center-1536.png, Cases-1536.png,
Readiness-1536.png and Login-1536.png are the final primary captures.

## 32. Horizontal overflow

No page-level horizontal overflow detected at the three required desktop widths
for all 19 authenticated pages or login. Vertical scrolling is intentionally allowed.

## 33. Authentication

Existing admin account used without password reset. CSRF, roles, session policy,
redirect validation and logout backend unchanged. Login and logout were executed.

## 34. Database

No schema changes or forensic data edits. Normal authentication and read audit events
are produced by the existing application during validation.

## 35. Backend

No models, routes, parser, evidence, hashing, custody, AI, report or authorization
logic changed. New tools are diagnostic scripts, not application endpoints.

## 36. Remaining visual differences

The clean artwork is reconstructed rather than identical at every pixel. The native
ECG/utility icons and Times New Roman/Segoe UI font rendering differ in fine detail.
Full navigation requires a wider sidebar and scrolling. Real values, long titles,
unmeasured AI accuracy/uptime and stored activity replace the image's illustrative
values. SSO is explicitly disabled; persistent-login and self-service reset are not
invented. The native focus outline is deliberately retained for keyboard access.

## 37. Verdict

The real running UI is reconstructed and functional validation passed. Pixel-exact
identity is not claimed; the differences listed above remain visible.
