# Final development Phase 1 — verification and change ledger

Verified 2026-09-14. Phase 1 complete; Phase 2 not started. This is a local synthetic-development verification, not production certification. Operational instructions and limitations are in FINAL_PHASE1.md.

## Test results

Exact command before and after application changes:

```powershell
.\.venv\Scripts\python.exe -B -m pytest tests self_ai/tests -q -p no:cacheprovider --tb=short
```

| Run | Total | Passed | Failed | Skipped | Errors | Warnings | Duration |
|---|---:|---:|---:|---:|---:|---:|---|
| Baseline | 1927 | 1926 | 0 | 1 | 0 | 1 | 722.29 seconds |
| Final | 1986 | 1985 | 0 | 1 | 0 | 1 | 738.28 seconds |

59 additional passing tests. The intentional preflight skip remains because the one-time evaluation is already complete. The unchanged SQLAlchemy identity-map warning occurs in the evidence-number non-reuse test at app/evidence/services.py:125. No new failures were skipped. During development a new workflow test's import was corrected for pytest importlib mode, and a new review test was corrected to use the existing valid status `Under Review`, not `Reviewed`. An intermediate full run was stopped for that test correction; the final full run above completed successfully.

No model training or locked-test evaluation was run. Existing tests inspect frozen inference and persisted evaluation metadata; protected dataset contents were not opened for development or used to tune detection. Labels/features/weights remain unchanged.

## Preservation and restore point

No usable Git repository existed: branch, commit and status could not be recorded as Git values. PHASE1_BASELINE_COMMIT = unavailable; PHASE1_WORKING_TREE_STATUS = local source tree, no usable Git metadata. No user changes were discarded.

Checkpoint: sibling directory `phase1-checkpoint-20260914-113311`, containing source-checkpoint.zip, read-only-source SQLite online backup, protected-file inventory and CHECKPOINT.md. Source ZIP SHA-256: B5DCCA4F0CBC8FA8382ACA28E02AC0A4FDA560C99F8ABC61693F116077BC5F4C. Database backup SHA-256: 6175B75BAF017DFAE1B3DF6FAFC7424FF91F30401AA2F9334B7F35203925B7E9. The private checkpoint is not a sanitized distribution package; see its scope/exclusions before restoring.

Final comparison: **170 protected files checked; zero changed or missing**, covering the recorded model/config, upload and generated-report inventory. Existing report context construction was restored byte-for-byte to the checkpoint; presentation changes do not rewrite saved report snapshots. No actual .env or account password was changed.

Live database read-only checks before and after: quick_check = ok; foreign_key_check = zero rows; Alembic revision = g20a20260906. No schema migration was needed. Existing databases were not reset, moved or copied to a new active location. Meridian's new default requires the explicit documented legacy-copy or fresh-bootstrap choice.

## Synthetic end-to-end results

| Control | Evidence files | Events | Timeline entries | Findings | Custody records | Report |
|---|---:|---:|---:|---|---:|---|
| Normal Meridian | 6 | 45 | 45 | 0 | 30 | PDF generated and hash verified |
| Ransomware-like Meridian | 6 | 58 | 58 | AUTH-001, RANSOM-001 | 30 | PDF generated and hash verified |

Tests exercise authenticated case creation, generated package import, original-byte download/hash checks, parsing, normalization, timelines, deterministic findings, source provenance, custody and reports. No expected scenario label is consumed by the detector. Additional controls reject uncorroborated bulk activity, ordinary writes, wrong sequence, excessive time gap and mismatched case/source/identity. This demonstrates the tested synthetic controls, not a population-wide false-positive rate.

Backup creation, manifest/hash verification and restoration to a NEW temporary SQLite copy passed, with readable database and no FK violations. No restore was attempted against user data. Operational disaster recovery remains unproven.

## Security and configuration validation

Owner/member/admin and inaccessible investigator tests passed, including direct AI run references and status metadata. Existing case/evidence/report/finding/download permission, CSRF, hash/tampering/missing-file and custody tests pass in the full suite. Simulated required-audit failures cover evidence, finding review, administrative changes and report completion; rollback/503 and newly generated output cleanup are verified. Optional logging failures explicitly degrade, and never swallow mandatory persistence exceptions.

Production configuration rejects insecure flags and memory-only rate limiting; HTTP is rejected in production while localhost development HTTP works. Trusted-proxy address handling is tested. This is configuration/request testing, not deployment through a real TLS proxy or Redis cluster. Base and production dependency clean-resolution dry runs succeeded without installing packages; pip check passed. Runtime constraints target the verified Windows Python 3.14 environment, not every platform.

## UI regression

Disposable synthetic app only, loopback 5099 with its own temporary database. Login and all 19 authenticated destinations were inspected: Command Center, Cases, Evidence, Analysis, Timelines, AI Insights, Readiness, Audit, Research & Evaluation, Edge Lab, Search, Users, Demo Center, Reports, Threat Detection, System Health, Project Administrator, About and Settings. Authorized page requests returned 200. Shared shell/sidebar remained present; desktop and narrow viewports showed no page-level horizontal overflow. Existing internally scrollable tables and some mixed-contrast legacy cards remain later polish work.

Browser login/logout, mobile sidebar, theme toggle/reload/navigation and a disposable benign research run worked. Dark preference also persisted onto login. Native research bars rendered 50% and 100% correctly, without inline widths; browser error log was empty. Numeric values were retained. Approved assets and geometry were not redesigned. This was smoke coverage, not exhaustive interactive testing of every form or accessibility certification. The QA server was stopped after verification.

## Modified files — purpose of each

Paths in this ledger are relative to the project root.

| File | Change |
|---|---|
| app.py | Refuse ambiguous legacy debug startup with supported-entrypoint message. |
| app/commands.py | Limit Meridian command registration to identity/bootstrap commands. |
| app/config.py | Production HTTPS, cookie and shared-limiter validation. |
| app/models.py | Computed AI provenance label; no database column. |
| app/ai_assistant/routes.py | Scope AI status through centralized case authorization. |
| app/detection/routes.py | Explicit successful/rejected/failed audit outcomes. |
| app/detection/rules/ransomware.py | Evidence-correlated ordered activity rule, v1.1. |
| app/evidence/validators.py | Full-stream incremental strict UTF-8 validation and rewind. |
| app/investigation/workflow.py | Honest checked/configured/unverified engine statuses. |
| app/reports/section_builders.py | Presentation-only synthetic AI provenance. |
| app/reports/services.py | Clean newly promoted output if completion fails. |
| app/security/audit.py | Atomic references, explicit degradation and mandatory-failure propagation. |
| app/security/hooks.py | Register critical audit policy, HTTPS request guard and truthful audit defaults. |
| app/security/routes.py | Extend readiness with real/configuration checks. |
| app/static/css/style.css | External native progress-element styling. |
| app/static/js/dashboard.js | Restore/persist theme instead of forcing light. |
| app/templates/ai_assistant/run_detail.html | Show run provenance. |
| app/templates/ai_assistant/runs.html | Show history provenance. |
| app/templates/ai_assistant/status.html | Show latest-result provenance. |
| app/templates/auth/login_shell.html | Early theme initialization and preference stylesheet. |
| app/templates/dashboard/_rail.html | Stored-findings wording rather than live-monitor implication. |
| app/templates/layout/shell.html | Early theme initialization, stylesheet and script cache version. |
| app/templates/research/dashboard.html | Native progress values instead of CSP-blocked inline widths. |
| meridian_app/__init__.py | Separate default DB and explicit bootstrap command registration. |
| tests/test_phase7_detection.py | Expect RANSOM-001's documented semantic version only; other versions unchanged. |
| docs/DEPLOYMENT.md | Current configuration/production dependencies reference. |
| .env.example | Safe defaults and production/backend guidance, no real secrets. |
| README.md | Current startup and Phase 1 documentation links. |
| requirements.txt | Explicit NumPy runtime requirement. |

## Created files — purpose of each

| File | Purpose |
|---|---|
| app/security/transactions.py | Same-transaction mandatory audit receipt policy and safe failure handler. |
| app/security/readiness.py | Migration, bundle, separation and security/dependency readiness checks. |
| app/static/js/theme-init.js | Pre-stylesheet saved/system theme restoration. |
| app/static/css/theme-preference.css | Dark-preference colors without layout redesign. |
| requirements-production.txt | Shared limiter Redis extra for production. |
| requirements-runtime-lock.txt | Verified installed runtime version constraints. |
| tools/runtime_dependencies.py | Read-only runtime dependency closure inspection. |
| tools/separate_meridian_database.py | Explicit non-overwriting SQLite copy/verification helper. |
| tools/phase1_ui_smoke.py | Isolated temporary synthetic browser QA app. |
| tests/test_final_phase1_stabilization.py | Authorization, audit failures/outcomes, UTF-8 and detection regressions. |
| tests/test_final_phase1_configuration.py | Production/defaults, readiness, dependencies, CSP, themes and safe-copy tests. |
| tests/test_final_phase1_workflow.py | Synthetic normal/incident E2E, report failure and backup/restore tests. |
| docs/FINAL_PHASE1_BASELINE.md | Actual pre-change baseline and checkpoint evidence. |
| docs/FINAL_PHASE1.md | Supported operation, policy boundaries and limitations. |
| docs/FINAL_PHASE1_RESULTS.md | This verification and per-file handoff ledger. |

Checkpoint artifacts outside the project are listed above and in CHECKPOINT.md. No migration files were created. No integrations, collectors, training or Phase 2 feature work was started.

## Remaining boundaries

Critical receipts cover protected ORM transactions, not privileged offline SQL or filesystem administrators. Multiple pipeline transactions are not one distributed atomic operation. Local storage is not an immutable vault. Real TLS/Redis deployment, capacity, crash recovery, broader real-world rule validation and independent tamper evidence remain later work. Synthetic AI is not live provider output; stored findings are not real-time hospital monitoring. Existing frozen MFAI stays opt-in. Keep real patient data out of this development environment.

**Final verdict: PHASE 1 COMPLETE.**
