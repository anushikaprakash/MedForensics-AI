# MedForensics AI v1.0 Release Notes

**Release date:** 2026-08-12  
**Version:** 1.0.0  
**Scope:** Controlled synthetic-data academic/research demonstration

## Highlights

- Complete authorized workflow from login/evidence intake through event, timeline, detection, AI, claim, report, audit, and backup review
- Single version source propagated to UI, health, reports, JSON/manifest exports, and backup manifests
- Authorization-scoped dashboard plus database-derived case progress and summary
- Seven-source Meridian Care Hospital synthetic dataset and guarded idempotent `setup-demo` command
- One demonstration claim in each of the five verification outcome classes
- Seven explainable rules triggered from normalized events rather than hard-coded findings
- Corrected report form and consistent forms/tables, focus/skip navigation, responsive layouts, empty states, and pagination
- Filter/order indexes, separated runtime/development requirements, and measured coverage support
- Backup recovery, PDF rendering, migration, dependency, secret/static, and production-like release validation

## Database

Migration `d12a20260812` adds non-unique indexes only. It does not rewrite evidence, events, findings, verification runs, AI runs, or report source records.

## Upgrade

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m flask --app run.py db upgrade
.\.venv\Scripts\python.exe -m flask --app run.py security-check
```

Create and verify a controlled backup before migration according to `DEPLOYMENT.md`.

## Known Limitations

See `LIMITATIONS.md`. v1.0 makes no compliance, clinical, legal, medical-device, privacy, or evidentiary certification claim and was not publicly deployed. External-provider use and real healthcare data require separate approval.
