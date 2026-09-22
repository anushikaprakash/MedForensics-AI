# Phase 12 Baseline Validation

## Baseline Identity

- **Recorded:** 2026-08-12
- **Current completed phase before changes:** Phase 11
- **Phase being started:** Phase 12 — Final Integration, Quality Assurance, Demo Readiness, and v1.0 Release
- **Application version before Phase 12:** No single machine-readable application version source exists. The interface still identifies the build as Phase 11.
- **Python:** 3.14.4
- **Flask:** 3.1.3
- **SQLAlchemy:** 2.0.51
- **Database:** SQLite through Flask-SQLAlchemy
- **Migration:** `c11a20260802 (head)`

## Untouched Baseline Test Result

Command:

```powershell
.venv\Scripts\python.exe -m pytest -ra
```

Result:

- **Collected:** 160
- **Passed:** 160
- **Failed:** 0
- **Skipped:** 0
- **Pytest warnings:** 0
- **Runtime:** 107.69 seconds
- **Baseline status:** Passed

This test run was completed before any Phase 12 implementation change.

## Working Modules at Baseline

- Application factory, configuration, error handling, and health route
- Case creation, search, update, workflow status, and case audit
- Evidence intake, metadata, controlled storage/download, SHA-256 integrity, and evidence audit
- CSV, JSON, TXT, and LOG parsing into provenance-linked normalized events
- Searchable and filterable normalized-event views
- Deterministic incident timeline reconstruction and export
- Seven explainable rule-based detection rules and investigator review
- Optional grounded AI assistance with disabled and deterministic fake-provider modes
- Deterministic claim verification, history, source links, stale-state detection, and human review
- Versioned HTML, PDF, JSON, and evidence-manifest report generation with integrity verification
- Administrator-issued authentication, role-based access control, case assignments, and session safeguards
- Security audit views/export and verified SQLite backup commands
- Production configuration validation and Waitress entry point

## Existing Known Issues and Release Gaps

- The project has no single `1.0.0` version source and does not include version metadata in all required outputs.
- The authenticated home page and visible header still use phase-development language rather than a final v1.0 product identity.
- The current development database contains no default administrator; this is intentional, but the first account must be created interactively before a real browser workflow can be demonstrated.
- Existing demo commands cover portions of the Meridian scenario but there is no single final, guarded `setup-demo` workflow.
- Phase 12 end-to-end release, dashboard authorization, progress-indicator, pagination, recovery-drill, accessibility, and final documentation tests do not yet exist.
- Several authentication/administration templates use compact form markup that is inconsistent with the established `.form-field` and `.input` styles; the login page was corrected immediately before this baseline, but a repository-wide UI consistency audit remains pending.
- No coverage report is recorded and `pytest` is currently included in the runtime requirements rather than a separate development requirements file.
- The project directory is not currently a Git worktree, so local `git status` cannot provide repository hygiene evidence. Filesystem and pattern scans are still possible.
- The development startup warns when `SECRET_KEY` is absent because it uses an ephemeral key; production configuration remains designed to fail closed.
- Querying Flask's version via its deprecated `__version__` attribute emits a deprecation warning; this was an environment-inspection command, not an application/test warning.

## Baseline Warnings

- The complete pytest run emitted no warnings.
- Default development startup warns that sessions reset after process restart when `SECRET_KEY` is not configured.
- SQLite migrations report the expected non-transactional DDL mode.

## Baseline Decision

The Phase 11 baseline is functionally stable and suitable for Phase 12 release work. Phase 12 must preserve the 160-test baseline while adding versioning, full-workflow validation, demo readiness, professional dashboard and case-status presentation, release documentation, recovery evidence, and final production-like checks. This baseline does not authorize public deployment or use of real healthcare data.
