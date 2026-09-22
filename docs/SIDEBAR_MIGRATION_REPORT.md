# Sidebar-only migration

## Shared component and scope

The authenticated shell uses one Jinja partial, app/templates/dashboard/_sidebar.html.
The legacy horizontal navbar was already absent from this shared shell. The remaining
profile-menu feature links and utilities are now in the sidebar, with no duplicate
profile navigation. The header retains search, notifications, theme control and user identity.
Branding moved into the fixed sidebar header.

No dashboard content, login templates, hero, cards, tables, backgrounds, backend logic,
route definitions, database schema or forensic logic were edited.
Normal login/logout verification writes the application's existing security audit records.

## Route mapping and exact section order

| Section | Item | Existing route |
|---|---|---|
| MAIN | Command Center | / |
| MAIN | Cases | /cases |
| MAIN | Evidence | /cases/<case_id>/evidence |
| MAIN | Analysis | /cases/<case_id>/findings |
| MAIN | Timelines | /cases/<case_id>/timeline |
| MAIN | AI Insights | /cases/<case_id>/ai |
| INVESTIGATION | Readiness | /admin/readiness |
| INVESTIGATION | Audit | /audit |
| INVESTIGATION | Research & Evaluation | /research |
| INVESTIGATION | Edge Lab | /edge/devices |
| INVESTIGATION | Search | /search |
| SYSTEM | Users | /admin/users |
| SYSTEM | Demo Center | /demo |
| SYSTEM | Reports | /cases/<case_id>/reports |
| SYSTEM | Threat Detection | /detection/rules |
| SYSTEM | System Health | /security/status |
| ADMIN | Project Administrator | /admin/users/<current_user.id> |
| ADMIN | About | /about |
| ADMIN | Settings | /account |
| Utilities | Present / Exit Presentation | POST /presentation-mode |
| Utilities | Sign out | POST /logout (existing auth.logout endpoint) |

Case module links retain the current record's case, otherwise the latest authorized case.
With no accessible cases, they open case selection. Project Administrator opens the
signed-in administrator's existing user-administration detail page; Settings opens
the existing account page. No new or duplicate backend routes were created.

## Permissions and active states

Users, Readiness, Demo Center and Project Administrator require Administrator.
Audit requires Administrator or Auditor. Research requires its feature flag and
Administrator, Reviewer or Auditor. Edge requires its existing feature flag.
System Health uses /system-architecture for roles without security-status access.
All server-side authorization remains unchanged.

Endpoint/blueprint matching selects one item. Own administrator detail/edit selects
Project Administrator; other user administration selects Users. Readiness and Audit
are no longer incorrectly labeled System Health or Settings.

## Layout and utility behavior

260px sidebar; fixed branding; independent vertical navigation scrolling; fixed bottom
utilities and dynamic app_version. Navigation rows are 45px with 19px line icons.
The long labels fit without clipping. Desktop content/header/footer offsets match
the sidebar. On mobile, navigation opens below the header. Existing wide content
scrolls within the main workspace instead of expanding the browser.
Present and Sign out retain POST, CSRF tokens, and existing session behavior.

## Changed files

- app/templates/dashboard/_sidebar.html: grouped links, active states, role guards, brand and utilities.
- app/templates/layout/shell.html: load sidebar stylesheet; move branding and profile navigation to sidebar.
- app/templates/dashboard/_icons.html: four consistent utility/identity icons.
- app/static/css/sidebar.css: scoped sidebar styling and shell alignment only.
- tests/test_unified_shell.py: expected active labels updated.
- tests/test_sidebar_migration.py: ordering, link access, role visibility and utility regression tests.
- tools/check_sidebar.cjs: reproducible live browser navigation/layout/utility checks.
- docs/SIDEBAR_MIGRATION_REPORT.md: this handoff.
- outputs/sidebar-migration/: generated browser results and desktop/mobile screenshots.

## Verification

95 automated tests passed: shared shell, dashboard, Phase 16 integration, Phase 11
security, architecture separation and new sidebar tests.
Live browser results are saved in outputs/sidebar-migration/results.json:
19 destinations at 1536, 1440 and 1366px, correct active states, 200 responses,
no legacy navbar, no sidebar clipping or desktop overlap. Present and logout were
executed successfully. Mobile navigation was checked at 390px.

This is navigation verification, not a new certification of every forensic workflow.
No existing evidence, reports, user passwords or investigation records were changed.
