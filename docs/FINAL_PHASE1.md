# Final development Phase 1: stabilization and security

This document supersedes older startup/configuration advice for this phase. It does not authorize Phase 2, production deployment, real hospital data, model retraining, or external forensic tools. Final test results are recorded separately in FINAL_PHASE1_RESULTS.md after completion.

## Supported startup

From PowerShell, use the actual project directory, not Windows/System32:

```powershell
Set-Location -LiteralPath 'C:\Users\Anushika Prakash\OneDrive\Documents\med forensic\MedForensics-AI'
.\.venv\Scripts\python.exe run.py
```

MedForensics: http://127.0.0.1:5077/ (login required). In another terminal in the same directory:

```powershell
.\.venv\Scripts\python.exe run_meridian.py
```

Meridian: http://127.0.0.1:5088/. The legacy root app.py exits with an explicit instruction instead of launching the old unauthenticated debug app. The legacy medforensics package remains for its existing tests. Deployment entrypoints remain serve.py / wsgi.py and serve_meridian.py / wsgi_meridian.py; these are not substitutes for deployment security review.

## Dependencies and configuration hierarchy

Python 3.14 on Windows is the verified environment. requirements.txt is the shared application/Meridian/frozen-inference runtime. NumPy is explicit and matches the existing numerical version. self_ai/requirements.txt adds research/plotting dependencies, not prerequisites for localhost startup. requirements-runtime-lock.txt records the verified installed runtime closure; it is a platform-specific version constraint snapshot, not a signed cross-platform wheel lock. Tests additionally require the existing test dependencies and Node.js for the theme JavaScript regression.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt -c requirements-runtime-lock.txt
.\.venv\Scripts\python.exe -m pip check
```

No installation was performed as part of stabilization. Both base and production clean resolution were checked using pip --dry-run --ignore-installed, and pip check verified the current environment. The user's virtual environment was not recreated.

Entrypoints load .env before importing configuration; process environment takes precedence over .env. APP_ENV selects development, testing, lan or production. Base defaults are overridden by the selected class, then explicit factory test configuration; Meridian supplies its own database/storage overrides. Blank supported storage variables use anchored defaults. Avoid mixing independent Python processes with conflicting APP_ENV values. Restart after changing environment variables; class defaults are loaded at import time.

Development defaults: HTTP loopback, no debugger, in-memory limiter, secure-cookie flag off for local HTTP, CSRF enabled. Testing uses explicit temporary databases. The main factory disables the former embedded Digital Twin routes regardless of stale flags. MFAI_ENABLED and AI_ENABLED are independent and default off. No actual .env secret or user password was changed or committed.

## Safely separating existing Meridian data

Defaults now differ: instance/medforensics.db and instance/meridian.db, with independent uploads and meridian_data storage. Package export/import is the supported integration boundary, not shared tables. MERIDIAN_DATABASE_URL remains an explicit operator override; readiness identifies a shared database override rather than silently rewriting it.

Existing databases were NOT moved, reset or migrated by this phase. If Meridian formerly used the main database, its old data is still there. Before starting with the new default, stop both processes and choose one of these deliberate setup paths.

To retain legacy accounts and records in a new independent copy:

```powershell
.\.venv\Scripts\python.exe -B -m tools.separate_meridian_database --source instance/medforensics.db --destination instance/meridian.db
```

This explicit helper uses a read-only source and SQLite online backup, validates quick_check/FKs, writes a hash manifest, and refuses existing destinations. It copies the WHOLE legacy database (including old forensic rows), not a selective migration. Keep the copy private. Existing Meridian artifact storage stays in place. It was tested only on temporary databases; it was not run against the user's database. Do not delete the source or use the copy as a synchronization mechanism. If a deliberately migrated Meridian DB already exists, set MERIDIAN_DATABASE_URL to that file instead.

For a fresh, empty synthetic Meridian installation, with no legacy records to reuse:

```powershell
.\.venv\Scripts\python.exe -m flask --app run_meridian.py init-db
.\.venv\Scripts\python.exe -m flask --app run_meridian.py create-admin
```

The initializer creates missing tables and does not reset data. It is a development bootstrap, not a production schema migration procedure. create-admin prompts for a new account; there is no shared default password. No initial-account command was executed on an existing user database in this phase.

## Production boundary

Production validation requires a strong secret, debugger off, CSRF on, positive upload limit, HTTPS_ENABLED, Secure/HttpOnly session cookies, SameSite Lax/Strict, preferred HTTPS URLs, and enabled shared Redis-backed rate limiting. Production HTTP requests are rejected, including health requests; check health through the HTTPS endpoint. Local development HTTP remains supported.

Use requirements-production.txt with the same constraints to add Flask-Limiter's Redis extra. The development limiter remains memory:// and needs no Redis service. Shared backend configuration is not proof of connectivity or capacity; Redis service availability, credentials, TLS and deployment failover must be verified independently. No Redis service was installed or contacted during local validation.

Waitress should be reachable only by the trusted TLS proxy. TRUST_PROXY_HEADERS is false by default. Enable it only behind exactly one trusted, header-overwriting proxy with direct backend access blocked. ProxyFix selects one trusted hop; request_ip no longer trusts an arbitrary leftmost forwarded value. HSTS is opt-in only after TLS is verified. Changing these flags does not install TLS or secure the network on its own.

## Audit policy and transaction boundaries

There are two distinct records, with deliberately different meanings:

- Mandatory Transaction Receipt / Recorded: registered centrally by both factories. Protected ORM flushes insert a secret-safe receipt using the same database transaction. Failure raises AuditPersistenceError and prevents that write from committing. The HTTP handler rolls back and returns 503; services that handle failure preserve their explicit failed state. Receipt fields are structural table/case identifiers and record counts, not passwords, field values, evidence bytes or physical paths. Existing detailed custody logs remain linked to evidence and actor.
- Operation-level events: explicit outcomes such as Success, Failed, Rejected and Denied. Detection sets its actual outcome. A redirect alone is not evidence of success; legacy routes without an explicit completion signal are recorded as Not Verified, not falsely Success. Read/download auditing may degrade with an explicit server error log; it does not block an otherwise authorized read. Optional audit handling never swallows AuditPersistenceError.

Protected tables include accounts/assignments/cases, evidence/custody, parsing/normalized events/timelines, detection/findings/reviews, claims/verifications, reports and portable/investigation-package records. The allowlist is in app/security/transactions.py. SQLAlchemy before_flush is intentional and documented so services with existing commit boundaries share one policy. There are no audit-table writes to a separate database or external service.

The unit of atomicity is a database transaction, NOT an entire multi-stage investigation. Earlier successfully audited stages may remain after a later stage fails. Durable Running/Failed run history is not a successful completed report. Original evidence cleanup/quarantine restoration remains in the existing services. A report promoted to its newly allocated output directory is removed if its completion transaction fails; prior reports are untouched.

This policy protects application ORM operations, not malicious filesystem/database administrators, arbitrary offline SQL, or unaudited future bulk-SQL services. New services must use the protected path and add tests. Independent append-only/tamper-evident custody storage, distributed transactions and crash-recovery reconciliation are later work. Do not describe current local storage as immutable.

## Evidence and detection semantics

Supported input types remain CSV, JSON, TXT and LOG, with existing MIME/path/size restrictions (10 MB by default). UTF-8 is validated incrementally across the entire bounded file; malformed encoding and null bytes remain rejected. The stream is rewound and the exact original bytes are saved and hashed—no text normalization before preservation.

RANSOM-001 v1.1 retains the explicit encryption/ransom-note branch and adds a corroborated sequence: file enumeration, at least two aggregate mass-modification indicators, security-service disruption, then availability degradation, within five minutes for the same case/source/identity. Ordinary writes or bulk operations alone do not qualify. These are aggregate indicators, not a lowered count threshold for ordinary file writes. Scenario IDs, expected labels and protected evaluation manifests are not used by the detector.

The new result is a POSSIBLE ransomware-related investigative lead, not proof of encryption, malware execution, intent, identity or clinical impact. Its supporting normalized-event IDs trace back to original evidence. The existing rule-version assertion was updated specifically for this semantic revision; other rules remain v1.0. Historical findings and reports were not regenerated.

Observed synthetic end-to-end controls: normal package 6 files / 45 events / 45 timeline entries / 0 findings; ransomware-like package 6 files / 58 events / 58 timeline entries / AUTH-001 and RANSOM-001. Both generated verified PDFs. The separate benign-operation/unit controls reject different actor, source, case, wrong order, excessive time window, ordinary writes and uncorroborated bulk activity.

## AI and honest presentation

MFAI frozen inference remains opt-in. For controlled synthetic testing, set MFAI_ENABLED=true before launch, retain the existing verified bundle and three MFAI configuration paths, then use an authorized event's MFAI analysis action. Readiness verifies the bundle when enabled. Disable afterward if it is not part of the demonstration. No weights, features, labels or frozen evaluation artifacts were changed. No model training job or locked-test evaluation was run.

FakeAIProvider/test-model histories remain intact and are explicitly labelled synthetic/test in AI run/history/status views and newly generated report sections. Stored provider output is not live monitoring. Presentation-only provenance is added after report snapshot construction so historical source snapshot semantics are preserved.

Threat Monitor now visibly says Stored findings. System Health distinguishes real database/storage/migration/bundle checks from code availability and configured-but-unverified provider/backends. There is no uptime percentage or external hospital monitoring claim. Missing migration metadata in db.create_all test fixtures is reported honestly, not passed.

The approved light layout/assets remain. Saved light/dark/system preferences initialize before stylesheets, and dark colors no longer get reset on page load. Research percentages use native progress elements with external CSS; CSP retains style-src 'self', without unsafe-inline. No frontend redesign or new navigation feature was introduced.

## Validation and limitations

```powershell
.\.venv\Scripts\python.exe -B -m pytest tests self_ai/tests -q -p no:cacheprovider --tb=short
```

Read FINAL_PHASE1_BASELINE.md for the pre-change result and FINAL_PHASE1_RESULTS.md for the final outcome. Full tests include frozen inference smoke, case authorization, evidence tampering/missing files, report hashes, custody, package import/export and backup verification. A restore was exercised to a NEW temporary database only; this is not an operational disaster-recovery certification.

Visual testing uses tools/phase1_ui_smoke.py, which creates a NEW temporary synthetic database and runs only on loopback port 5099; it never opens the user's DB. Its printed credentials are disposable QA-only. Stop it after testing. It is not a supported product entrypoint.

Later phases: independently tamper-evident storage, deployment/Redis/TLS/capacity review, crash recovery, wider parser vocabulary/real-world validation, UI accessibility/contrast refinement, hospital connectors and separately approved model evaluation. Autopsy, Volatility, YARA, TShark, ExifTool and real packet/hospital monitoring are not implemented in this phase. Do not claim production readiness.
