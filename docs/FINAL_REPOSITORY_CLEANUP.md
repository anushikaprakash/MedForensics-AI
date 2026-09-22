# Final repository cleanup

Date: 2026-09-22

## What was removed and why

| Category | Removed | Verification |
|---|---|---|
| Abandoned scaffolding | Empty `assets/`, `backend/`, `frontend/`, `prototype/` | Recursive inventory showed zero files; no runtime, test, documentation, or deployment dependency referenced their paths. |
| Empty temporary roots | `tmp-m/`, `tmp-u/`, `tmp-test-upload/`, empty `packages/`, empty `meridian_data/` | Direct inventory confirmed no retained content; applications recreate required runtime directories. |
| Test/build debris | `tmp/`, `.pytest_cache/`, `.pytest_temp/`, all non-environment `__pycache__/` | Names and contents were generated test databases, screenshots, logs, Python bytecode, and per-test workspaces. The full suite recreates what it needs in isolated temporary directories. |
| Logs | Root Waitress/server/persistent stdout and stderr logs, plus temporary phase logs inside `tmp/` | No configuration, test, or documentation imports logs. Logs contained runtime diagnostics only. |
| Generated packages | Three older ZIP deliverables under `outputs/` | A newer, hashed pre-cleanup source archive exists in `backups/`; no source or documentation referenced the obsolete ZIP filenames. |
| Installer downloads | `tools/forensic_runtime/downloads/` | Installed YARA/ExifTool runtimes remain available locally; downloaded ZIP installers are not runtime inputs. |
| Exact duplicate | `outputs/dashboard-reconstruction/desktop-authenticated.png` | SHA-256 matched retained `desktop-final.png`; no document referenced the removed filename. |

## What was retained

- All active `app/`, `meridian_app/`, tests, tools, documentation, startup scripts, templates, styles, and JavaScript.
- All Alembic migrations, including `j23a20260922` for secure forensic workers.
- Original evidence/upload files, evidence hashes, generated reports, investigation packages, forensic artifacts, database files, and verified backups.
- The legacy `medforensics/`, root `templates/`, and root `static/` lineage because regression and migration compatibility still depend on it.
- MFAI v1/v2/v3 releases, Dataset v3, Phase 4/5 training and evaluation records, model cards, locked-test evidence, release hashes, and governance/research records.
- UI validation outputs referenced by the reconstruction, sidebar, unified UI, and final UI reports.
- Installed local forensic runtimes required for workstation adapter tests; these are ignored for cloud deployment and not assumed to exist on the web host.

## Usage graph checks

The review covered Python imports, application factories, blueprint registration, Jinja `extends`/`include`, CSS/JavaScript references, startup scripts, tests, migration metadata, environment configuration, MFAI releases, Dataset v3, forensic adapters, Meridian, deployment commands, and documentation references. A file was not removed simply because tests did not call it.

## Recovery

The cleanup is recoverable from the pre-cleanup archive and inventory listed in `FINAL_DUPLICATE_FILE_AUDIT.md`. The active local database also has verified online backup `BK-2026-0008` created before schema upgrade/cleanup. No original evidence was deleted.

## Post-cleanup verification

- Full suite: **2,065 passed, 1 expected skip, 0 failures, 0 errors, 1 existing SQLAlchemy warning** in 1,309.51 seconds.
- Affected Meridian/worker regression subset after the storage-boundary correction: 49 passed.
- Alembic: `j23a20260922 (head)` and `flask db check` reported no new upgrade operations.
- MedForensics Waitress probe: `/health` 200 and `/login` 200 on local port 5077.
- Separate Meridian Waitress probe: `/health` 200 and `/login` 200 on local port 5088.
- MFAI-Core v3 release verification: 14/14 files, zero failures; model identity `e331531e9a9660491ef5fa28acfd1e90f5f2d64e00d5b13e571796d601d237d7`.
- Locked report SHA-256: `79104ea93c02e9a5f41ad3e288c330c3611bdeb4aa88d94e9b9f3975ecfd8539`.
- Final release manifest SHA-256: `37da0500c13fbeeb02d2430731ba63633d0b45ab04d9f18c3e3504b1a8f2ca51`.
- Dataset v3 manifest file SHA-256: `151ab9d8102286c2bbc00acb7dea28e7c23c88105720add5d2fca314dc9361a3`; the manifest records 38,600 synthetic samples and passing duplicate, leakage, split/entity-isolation, parser-compatibility, and quality checks.

Removing test caches after this successful run was the only post-test deletion; it does not alter source or runtime behavior.
