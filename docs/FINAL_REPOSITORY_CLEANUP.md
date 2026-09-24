# Final repository cleanup

Cleanup date: 24 September 2026. A verified database backup and source archive were created **before** deletion.

## Recovery artifacts

- SQLite online backup: `BK-2026-0009` — manifest, SHA-256, file size and SQLite integrity verified.
- Source archive: `backups/MedForensics-AI-pre-final-cleanup-source-2026-09-24-102117.zip`.
- Source archive SHA-256: `9c52b90a825e9bd1c935c7f37fdfa57b0c732118472397cf6f8ed9d723eae27a`.
- Pre-cleanup inventory: `backups/PRE_FINAL_CLEANUP_INVENTORY_2026-09-24-102117.json`.
- Post-cleanup inventory: `backups/POST_FINAL_CLEANUP_INVENTORY_2026-09-24.json`.

## Measured result

The reproducible repository inventory excludes `.git`, `.venv`, backups and log files so backup creation does not distort the comparison.

| Measure | Before | After | Change |
|---|---:|---:|---:|
| Inventoried files | 2,864 | 2,613 | −251 |
| Inventoried bytes | 1,553,307,524 | 1,547,786,978 | −5,520,546 bytes |
| Exact duplicate hash groups | 87 | 87 | 0 deleted |
| Cache directories | 496 targeted | 0 remaining | 496 removed |

A broad walk including `.venv`, `.git`, backups and runtime evidence measured 17,220 files before and 13,161 after. That broad size increased because the required 67,343,105-byte recovery archive and new verified database backup were added before cleanup; it is not the authoritative cleanup-size comparison.

## Removed

- Python `__pycache__` directories and compiled bytecode beneath them.
- `.pytest_cache` and `.pytest_temp` directories.
- The incomplete `outputs/final-acceptance` directory from an interrupted test run; final acceptance regenerates it from zero.

These are reproducible temporary artifacts and do not hold evidence lineage, scientific records or source.

## Duplicate analysis

SHA-256 found 87 exact-duplicate groups. **No duplicate was deleted merely because its bytes matched.** The largest pair is the authorized Volatility test image and its separately preserved case-evidence copy; the second copy has independent chain-of-custody meaning. Other groups are required release/candidate/history copies, model governance records, fixtures, generated synthetic runs or preserved forensic results. They are classified as REQUIRED VERSIONED COPY or GENERATED/PRESERVED COPY, not junk.

Near-duplicate source was not deleted automatically because semantic equivalence cannot be proven by SHA-256. No locked-test row, dataset, v1/v2/v3 release, model card, migration, fixture, scientific manifest or forensic verification artifact was removed.

## Legacy directory audit

- `backend/`, `frontend/` and `prototype/`: absent from the final repository.
- Root `medforensics/`, `templates/`, `static/`, `app.py` and `config.py`: retained as a small tracked legacy prototype/versioned reference. The supported app uses `app/`, `run.py` and `serve.py`; README clearly marks the root prototype inactive. Deleting tracked historical project work was not necessary for runtime correctness and would reduce reproducibility.
- `tools/forensic_runtime/`: retained. It contains the verified YARA/ExifTool workstation tools and the Volatility acceptance image used by real adapter tests; it is ignored from Git and excluded from cloud deployment.
- `uploads/`, `forensic_workspaces/`, reports and databases: retained because they contain preserved synthetic evidence, custody-linked outputs or acceptance records. They are ignored from Git.

## Dependencies

No dependency was removed. The production and development requirement files are intentionally separate, and deleting the local virtual environment would prevent the required final suite. Workstation forensic binaries are not Python dependencies and remain outside deployment inputs.

## Outcome

Verified junk was removed without altering current evidence, model governance, migration history, scientific reproducibility or tool acceptance inputs.
