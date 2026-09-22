# MedForensics AI Repository Audit and Demo Repair

Audit date: 2 September 2026  
Scope: repository inspection, Administrator recovery, database migration repair, and one complete case-management demonstration workflow

## 1. PROJECT STACK IDENTIFIED

- **Current entry points:** `run.py` starts the Flask development server; `serve.py` starts Waitress; `wsgi.py` exposes the WSGI application.
- **Legacy entry point:** root `app.py` starts the older `medforensics/` prototype. It is preserved but is not the current authenticated application.
- **Backend:** Python, Flask application factory, modular Flask blueprints, service modules, SQLAlchemy ORM, and Flask-Migrate/Alembic.
- **Frontend:** server-rendered Jinja templates in `app/templates/`, CSS in `app/static/css/style.css`, and minimal progressive JavaScript. Forms submit directly to Flask routes; this is not a separate SPA or browser-memory data store.
- **Database:** SQLite in the Flask instance directory, configured through `DATABASE_URL`; the live database is `instance/medforensics.db`.
- **Authentication:** Flask-Login sessions, Flask-WTF CSRF protection, scrypt password hashes, generic failure messages, rate limiting, idle timeout, account lockout, session-version invalidation, and a central authorization hook.
- **Authorization:** application roles (`Administrator`, `Investigator`, `Reviewer`, `Auditor`) plus case assignments (`Owner`, `Contributor`, `Reviewer`, `Viewer`). Administrators have global case access; non-administrators require server-checked assignments.
- **Architecture:** route/form -> authorization hook -> service -> SQLAlchemy transaction -> SQLite. Evidence and generated artifacts use controlled filesystem storage with database metadata and SHA-256 provenance.

## 2. WHAT ACTUALLY WORKED BEFORE THIS TASK

Before any source change, the existing authentication and case-management implementation passed 68 focused tests. The following were therefore already implemented and executable in isolated test databases:

- username/password authentication and Flask-Login sessions;
- scrypt password hashing;
- login lockout and generic failure handling;
- role and case-assignment authorization;
- case validation, stable case-number generation, database commit, list, detail, edit, status, search, filters, and deletion safeguards;
- CSRF enforcement and creator-as-owner assignment.

The live database contained one active Administrator, 15 cases, 50 evidence items, 140 normalized events, 14 timeline runs, 38 findings, 34 claims, and 15 generated-report records. This did not prove that the user's unknown Administrator password was usable.

## 3. WHAT WAS BROKEN

1. **No recoverable development login procedure:** `create-admin` correctly refused a duplicate username, while the only password-reset route required an already authenticated Administrator. There was no safe local CLI recovery command for an existing Administrator.
2. **Live schema drift:** the database was at `b16a20260816`, while source code expected `c15m20260819`.
3. **Destructive SQLite migration behavior:** the pending migration used Alembic batch mode to rebuild `report_configurations`. With SQLite foreign keys enabled, dropping the referenced table cascaded away all 15 `report_generation_runs` and their child records.
4. **Unstable development sessions:** no local `.env` exists. The development server therefore generates a new fallback `SECRET_KEY` on every process start. This does not reject a correct password, but it invalidates old browser sessions after restart.
5. **Ambiguous legacy entry point:** root `app.py` launches a different legacy prototype with different routes, database code, templates, and no current authentication/RBAC layer.

## 4. ADMIN LOGIN ROOT CAUSE

The login form expects a **username**, not an email address. It normalizes the submitted username to lowercase and queries `User.username`.

The live `admin` record existed, was active, was not locked, and used a `scrypt:32768:8:1` password hash. Audit records showed failed attempts for username `admin`, and the account had two failed-attempt counters before repair. Because the account existed, was active, and was unlocked, the generic login rejection was caused by a password mismatch. No default Administrator password is seeded or recoverable from the one-way hash.

The missing persistent `SECRET_KEY` was not the password-failure cause. It affects session continuity only after a process restart. The login template posted to the correct `/login` backend route.

## 5. ADMIN LOGIN FIX

A development-only CLI command named `reset-admin-password` was added. It:

- requires an existing active user whose role is `Administrator`;
- validates the new password with the existing password policy;
- stores only a new scrypt hash;
- clears failed attempts and lockout state;
- invalidates old sessions by incrementing `session_version`;
- avoids forcing an extra password-change screen for the local demonstration;
- creates a security audit record;
- never prints the password;
- refuses to run outside the development environment.

The existing web-admin password reset remains unchanged in behavior and still requires the user to change a temporary password at next sign-in.

## 6. DEMO ADMIN SETUP

### Command to create the first Administrator

```powershell
.\.venv\Scripts\python.exe -m flask --app run.py create-admin
```

### Command to reset the existing development Administrator

```powershell
.\.venv\Scripts\python.exe -m flask --app run.py reset-admin-password --username admin
```

The command asks for the password twice using a masked prompt.

- **LOGIN FIELD:** Username
- **PASSWORD SETTING METHOD:** masked CLI prompt; minimum 12 characters and either three character classes or a four-word passphrase; no plaintext password is committed.

## 7. FEATURE COMPLETED

The following workflow was executed against the real local HTTP server and real configured SQLite database:

`Login -> Cases -> Create Case -> Database Save -> Case List -> Case Details -> Refresh Persistence -> Application Restart -> Login -> Same Case Details`

The case created by the acceptance run is:

- Case number: `MF-2026-0016`
- Title: `Synthetic Hospital Ransomware Investigation`
- Status: `Open`
- Creator access: `admin` assigned as `Owner`

All requested runtime checks passed. Anonymous access to `/cases/new` redirected to `/login`.

## 8. FILES MODIFIED

| File | Reason |
|---|---|
| `app/admin/services.py` | Allowed the shared reset service to preserve secure web behavior while supporting an explicit demo-ready CLI reset. |
| `app/commands.py` | Added the development-only, masked `reset-admin-password` command. |
| `migrations/versions/c15m20260819_add_optional_mfai_report_section.py` | Replaced destructive SQLite batch-table rebuilding with a safe direct `ADD COLUMN`; direct drop is used for downgrade. |
| `migrations/env.py` | Replaced deprecated Flask-SQLAlchemy `get_engine()` usage with the supported `engine` property. |
| `tests/test_admin_case_demo.py` | Added focused admin recovery, unauthenticated denial, case workflow, restart persistence, invalid input, and migration data-preservation tests. |
| `README.md` | Documented the reset command and authoritative entry points. |
| `docs/REPOSITORY_AUDIT_AND_DEMO_REPAIR.md` | Persisted this evidence-based audit and beginner demonstration guide. |

## 9. DATABASE CHANGES

- Backup `BK-2026-0004` was created before the first live upgrade and verified by manifest, size, SHA-256, and SQLite integrity.
- The migration defect was reproduced: the unsafe batch operation removed 15 report runs.
- Backup `BK-2026-0005` captured the intermediate state before restoration.
- `BK-2026-0004` was restored, the corrected migration was applied, and all 15 report runs, 169 report-section records, and 411 report-reference links were preserved.
- The database now reports migration `c15m20260819 (head)` with no pending schema operations.
- The migration adds only `report_configurations.include_mfai_assistance`, a non-null Boolean defaulting to false.
- The `admin` password hash and account recovery fields were updated; plaintext was not stored.
- Case `MF-2026-0016` and its Owner assignment were committed to the live database.

No existing forensic evidence records were rewritten.

## 10. TEST RESULTS

### Pre-change focused baseline

```powershell
.\.venv\Scripts\python.exe -m pytest -q tests\test_cases.py tests\test_phase11_security.py
```

Result: `68 passed in 115.16s`

### Final focused acceptance and regression suite

```powershell
.\.venv\Scripts\python.exe -m pytest -q tests\test_admin_case_demo.py tests\test_cases.py tests\test_phase11_security.py
```

Result: `72 passed in 118.87s`

### Complete repository suite

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Result: `1688 passed, 1 skipped in 468.88s`; zero failures. The single intentional skip prevents rerunning a one-time locked synthetic MFAI evaluation that is already complete.

Additional results:

- `python -m compileall -q app tests self_ai`: PASS
- `python -m pip check`: no broken requirements
- `flask db check`: no schema drift
- `flask verify-traceability`: 1,064 valid links, zero broken links, zero cross-case violations
- real HTTP tests 1-9: all PASS, including process restart

## 11. CURRENT PROJECT STATUS

Statuses describe the documented local synthetic scope only.

| Feature | Status | Evidence | What remains |
|---|---|---|---|
| Authentication | WORKING | Real HTTP login plus security tests | Configure a persistent local `SECRET_KEY` for session continuity. |
| Administrator login | WORKING | Active/unlocked account; reset CLI; live login passed | User should choose a private demo password. |
| User roles | WORKING | Central RBAC and direct-object isolation tests | Cross-role manual UAT is still advisable. |
| Dashboard | WORKING | Authenticated command-center route and integration tests | Manual accessibility review. |
| Case creation | WORKING | Real HTTP commit created `MF-2026-0016` | Nothing for the requested demo. |
| Case listing | WORKING | New database record displayed after commit | Nothing for the requested demo. |
| Case details | WORKING | Saved fields loaded from SQLite before/after restart | Nothing for the requested demo. |
| Evidence upload | WORKING | 21 evidence tests; 50 live evidence rows | Real patient data remains prohibited. |
| Evidence hashing | WORKING | SHA-256/original-byte/integrity tests | Independent forensic-tool validation. |
| Evidence parsing | WORKING | CSV/JSON/TXT/LOG tests; 140 live events | Additional real-world formats are not validated. |
| Event viewer | WORKING | Route/filter/detail/history tests | Manual accessibility review. |
| Timeline | WORKING | Deterministic reconstruction/history tests; 14 live runs | External forensic validation. |
| Detection/findings | WORKING | Seven deterministic rules and linked-finding tests | Rules are synthetic/research scope, not clinical conclusions. |
| Claim verification | WORKING | Deterministic outcomes, scoring, links, stale-state tests | Human investigator review remains required. |
| AI assistant | PARTIALLY WORKING | Disabled-safe behavior and offline fake-provider grounding tests | Live OpenAI provider is not configured or runtime-verified. |
| MFAI-Core local model | WORKING | Frozen local synthetic model and full integration suite | Results are synthetic and do not establish external validity. |
| Reports | WORKING | 15 restored live runs; HTML/PDF/JSON/manifest tests | Independent PDF/legal-format review. |
| Digital Twin | WORKING | 23 deterministic synthetic scenario/integration tests | No real hospital or device connectivity is claimed. |
| Edge | PARTIALLY WORKING | Virtual loopback path and end-to-end tests pass | Physical ESP32 validation remains pending. |
| Research module | WORKING | 18 experiment/metric/replay/export tests and 7 live experiments | External datasets and external validity remain out of scope. |
| Audit logs | WORKING | Append-only/redaction/export tests; 49 live records | Independent security review. |
| Investigation packages | WORKING | ZIP/hash/exclusion/authorization tests | No package has yet been generated in the live database. |
| Archival | WORKING | Read-only archive, mutation denial, restore, and audit tests | Manual role-based UAT. |
| Search | WORKING | Cross-case-safe global identifier search tests | Manual usability review. |

## 12. PROFESSOR DEMO STEPS

### Step 1: Open PowerShell

Open a normal PowerShell window.

### Step 2: Enter the project folder

```powershell
cd "C:\Users\Anushika Prakash\OneDrive\Documents\med forensic\MedForensics-AI"
```

### Step 3: Create a stable local environment file if `.env` is missing

```powershell
Copy-Item .env.example .env
$medForensicsSecret = & .\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(48))"
(Get-Content .env) -replace '^SECRET_KEY=.*$', "SECRET_KEY=$medForensicsSecret" | Set-Content .env
Remove-Variable medForensicsSecret
```

Do not share or commit `.env`.

### Step 4: Confirm the database is current

```powershell
.\.venv\Scripts\python.exe -m flask --app run.py db upgrade
```

### Step 5: Set a private Administrator password

```powershell
.\.venv\Scripts\python.exe -m flask --app run.py reset-admin-password --username admin
```

Type a strong password at the two masked prompts. Remember it for the demonstration.

### Step 6: Start MedForensics AI

```powershell
.\.venv\Scripts\python.exe run.py
```

Keep this PowerShell window open.

### Step 7: Open the login page

Open `http://127.0.0.1:5077/login`.

### Step 8: Sign in

- Username: `admin`
- Password: the private password set in Step 5

### Step 9: Open Cases

Click **Cases**, then **Create New Case**.

### Step 10: Enter the demonstration case

- Title: `Synthetic Hospital Ransomware Investigation`
- Hospital: `Meridian Care Hospital (Synthetic)`
- Incident type: `Ransomware`
- Description: `Academic synthetic investigation of suspicious activity within the fictional Meridian Care Hospital environment.`
- Status: `Open`
- Priority: `High`
- Investigator: `Project Administrator`

Click **Save case**. The system generates the case number only after validation and a successful database transaction.

### Step 11: Demonstrate persistence

Return to **Cases**, open the new record, and refresh the page. To demonstrate restart persistence, stop the server with `Ctrl+C`, run `run.py` again, sign in, and open the same case.

## 13. WHAT I CAN TRUTHFULLY SAY TO MY PROFESSOR

MedForensics AI is a local, AI-assisted healthcare digital-forensic investigation platform built for synthetic academic scenarios. It uses Flask, server-rendered Jinja pages, SQLAlchemy, SQLite, Alembic migrations, Flask-Login authentication, role-based authorization, and controlled artifact storage.

The fully verified demonstration feature is Administrator login followed by case creation, database persistence, case listing, and case-detail retrieval. Case data is validated on the server and committed to `instance/medforensics.db`; it is not stored in JavaScript or browser memory. A stable yearly case number is reserved in the database, and the creator receives an Owner assignment.

The repository also contains tested local synthetic evidence, parsing, timeline, deterministic detection, claim-verification, reporting, Digital Twin, virtual Edge, research, audit, package, archive, search, and local MFAI paths. Live OpenAI operation, physical ESP32 hardware, real hospitals, real medical devices, patient data, and clinical/legal validity remain unverified or out of scope.

Passwords are stored as one-way scrypt hashes. The login route uses the username field, enforces account state and lockout, establishes a Flask-Login session, and applies server-side authorization on later requests.

## 14. FINAL VERDICT

**DEMO FEATURE READY**

This verdict applies to the executed workflow: Administrator login -> Cases -> Create Case -> SQLite save -> Case list -> Case details -> refresh persistence -> application restart persistence.
