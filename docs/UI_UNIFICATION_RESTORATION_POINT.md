# UI Unification Restoration Point

Recorded before the non-destructive normal-navigation unification on 2026-09-27.

## Recoverable database state

- MedForensics online backup: `BK-2026-0010`
- Backup file: `backups/BK-2026-0010.sqlite3`
- Size: `6,144,000` bytes
- SHA-256: `17742CD8EC03610D826266E8DB68755C0EC8AA68C873D220A665866F982663DB`
- Backup verification: manifest, file size, SHA-256, and SQLite integrity verified
- Meridian online backup: `backups/meridian-before-ui-unification-20260927.db`
- Meridian backup size: `2,199,552` bytes
- Meridian backup SHA-256: `A7EB02161F2B0DF5969E38F4A2ED6E7B972A96866599897EA2F1AA4F6320A186`

Database backup files are intentionally excluded from Git and remain local recovery artifacts.

## Prepared connected investigation

- Workspace ID: `1`
- Investigation: `INV-2026-0001`
- Case: `MF-2026-0026`
- Meridian run: `SIM-2026-0012`
- Connection: `CONNECTED`
- Analysis: `COMPLETED_WITH_WARNINGS`
- Human review: `SUPPORTED`
- Evidence: `10`
- Normalized events: `57`
- Timeline runs: `1`
- Detection runs: `1`
- MFAI-Core v3 runs: `56`
- Persisted forensic-tool runs: `4`
- Final reports: `1`

## Compatibility route inventory

| Capability | Preserved routes |
|---|---|
| Manual cases | `/cases`, `/cases/new`, `/cases/<case_id>` |
| Connected investigations | `/investigations/start`, `/investigations/current`, `/investigations/<investigation_id>` |
| Evidence | `/cases/<case_id>/evidence`, `/cases/<case_id>/evidence/upload`, `/evidence/<evidence_id>` |
| Timeline | `/cases/<case_id>/timeline`, `/cases/<case_id>/timeline/build`, `/timeline/runs/<run_id>` |
| Deterministic rules | `/detection/rules`, `/cases/<case_id>/detection/run`, `/cases/<case_id>/findings` |
| MFAI-Core v3 | `/cases/<case_id>/mfai`, `/mfai/runs/<mfai_run_id>` |
| Forensic tools | `/forensic-tools`, `/cases/<case_id>/tools`, `/tool-runs/<run_id>` |
| Reports | `/cases/<case_id>/reports`, `/reports/<run_id>`, `/investigations/<investigation_id>/report` |
| Meridian connector | `http://127.0.0.1:5088/api/medforensics/health`, `/security-events`, `/evidence-package` |

The connector uses authenticated HTTP. No direct database sharing or HTML scraping is used.
