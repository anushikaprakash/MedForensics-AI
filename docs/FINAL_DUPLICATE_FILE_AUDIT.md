# Final duplicate file audit

Date: 2026-09-22

## Method and recovery point

`tools/repository_inventory.py` traversed the repository, calculated SHA-256 for every accessible non-virtual-environment, non-backup, non-log file, grouped exact content matches, and created a source archive before deletion. The pre-cleanup evidence is:

- `backups/PRE_CLEANUP_INVENTORY_2026-09-22.json`: 3,469 files, 1,822,248,830 bytes, 92 exact-duplicate groups.
- `backups/MedForensics-AI-pre-cleanup-source-2026-09-22.zip`: 41,852,762 bytes; SHA-256 `cf3c59177453bd2955f556917828f16ac8bc6b08e3535a1bb556005ccf0acbf5`.
- `backups/BK-2026-0008.sqlite3` and its manifest: consistent pre-cleanup SQLite recovery point.

The post-cleanup inventory is `backups/POST_CLEANUP_INVENTORY_2026-09-22.json`: 2,661 files, 1,522,833,948 bytes, 87 exact-duplicate groups. Excluding `.venv`, backup files, and logs consistently from both measurements, cleanup removed 808 files and 299,414,882 bytes (about 285.5 MiB).

## Exact duplicates removed

- One exact redundant dashboard rendering, `outputs/dashboard-reconstruction/desktop-authenticated.png`, was removed after confirming `desktop-final.png` has identical SHA-256 and is the named final rendering retained by the reconstruction evidence.
- Duplicate bytecode/cache instances disappeared with all repository `__pycache__` and pytest cache removal.
- Old professor/archive ZIP copies in `outputs/` were removed as generated packages after the newer pre-cleanup source archive was created and hashed.
- Downloaded YARA and ExifTool installer ZIPs were removed after verifying the installed local runtimes remained present. The entire local runtime directory is now excluded from deployment source control.

## Exact duplicates retained intentionally

- The 512 MiB Volatility test image and its case evidence copy have the same hash, but one is an installed synthetic test fixture and the other is preserved evidence linked to database provenance. Neither was deleted.
- MFAI v1/v2/v3 candidate, selected-candidate, frozen-release, and verified-inference copies are required versioned artifacts. This includes weights, training histories, manifests, preprocessing contracts, comparison reports, locked-test reports, and release evidence.
- `self_ai/release/mfai_core_v3/LOCKED_TEST_FINAL_REPORT.json` and `self_ai/v3/phase5/LOCKED_TEST_FINAL_REPORT.json` are deliberately identical scientific records.
- Dataset manifests and feature/explanation contracts repeated inside release bundles are self-contained reproducibility dependencies.
- Route-specific UI screenshots that happen to render identically were retained because the route name is part of their validation meaning and the UI reports reference those distinct captures.
- Synthetic research run ground-truth copies and imported Digital Twin evidence copies were retained because their separate database/run associations matter even when content matches.

## Near duplicates and legacy alternatives reviewed

- Root `templates/`, `static/`, `config.py`, and `medforensics/` are a legacy application lineage, not duplicates of the active `app/` implementation. They are retained because three regression tests import legacy engines and Alembic explicitly protects legacy tables for compatibility/reproducibility.
- `app/templates/base.html`, `layout/shell.html`, `dashboard/shell.html`, `auth/login_shell.html`, and Meridian templates are inheritance/compatibility layers with active Jinja references, not abandoned UI copies.
- MedForensics and Meridian have separate factories, entry points, configuration, database defaults, and product shells. Similar authentication templates are intentional shared presentation, not application duplication.
- Migration files are ordered schema history and were never considered redundant.

## Legacy/scaffolding decision

The empty `assets/`, `backend/`, `frontend/`, and `prototype/` directories were removed after filesystem and text-reference verification found no files, imports, build commands, templates, tests, or deployment references. The legacy `medforensics/` package was retained for the reasons above.

## Dependency review

Every base requirement remains referenced by runtime, testing, report generation, local AI, hardware/edge support, Waitress, or the forensic adapters. Production adds Redis support and Psycopg 3 for the selected Render architecture. No dependency was removed without conclusive import/runtime evidence.
