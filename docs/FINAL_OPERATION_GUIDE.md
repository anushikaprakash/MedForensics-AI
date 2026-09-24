# Final Operation Guide

Run commands from `C:\Users\Anushika Prakash\OneDrive\Documents\med forensic\MedForensics-AI` in PowerShell.

## Start services

```powershell
.\.venv\Scripts\python.exe run.py
# MedForensics: http://127.0.0.1:5077/login
```

In a second window:

```powershell
.\.venv\Scripts\python.exe run_meridian.py
# Meridian: http://127.0.0.1:5088/
```

`.env` should contain `MFAI_ENABLED=true` and `MFAI_MODEL_VERSION=v3`. The default bundle is `self_ai/release/mfai_core_v3`; do not point it at a candidate directory.

## Verify model and database

```powershell
.\.venv\Scripts\python.exe -m self_ai.v3.release verify
$env:FLASK_APP='run.py'
.\.venv\Scripts\python.exe -m flask db current
.\.venv\Scripts\python.exe -m flask db check
```

The frozen model identity must be `e331531e9a9660491ef5fa28acfd1e90f5f2d64e00d5b13e571796d601d237d7`. The current migration head is `k24a20260923`.

## Start authenticated continuous monitoring

Set the same strong collector token (at least 24 characters) for both processes without committing it. Start Meridian with `MERIDIAN_MONITORING_TOKEN` and `FINAL_DEMO_ENABLED=true`. Start MedForensics with the same token and `MERIDIAN_BASE_URL=http://127.0.0.1:5088`.

Run one bounded worker cycle:

```powershell
.\.venv\Scripts\python.exe -m flask --app run.py monitoring-worker --once
```

Run the normal control before an incident flow:

```powershell
.\.venv\Scripts\python.exe -m flask --app run.py monitoring-demo --mode normal
.\.venv\Scripts\python.exe -m flask --app run.py monitoring-demo --mode incident
```

Case creation remains a human action in **Incident Inbox**. The `--confirm-case` option exists only for bounded local acceptance automation and is refused for normal mode.

## Test

```powershell
.\.venv\Scripts\python.exe -B -m pytest tests self_ai\tests -q -p no:cacheprovider
```

Focused v3 tests:

```powershell
.\.venv\Scripts\python.exe -B -m pytest tests\test_phase5_mfai_v3.py -q -p no:cacheprovider
```

## Backup

```powershell
$env:FLASK_APP='run.py'
.\.venv\Scripts\python.exe -m flask create-backup
.\.venv\Scripts\python.exe -m flask list-backups
.\.venv\Scripts\python.exe -m flask verify-backup <backup-reference>
```

This uses SQLite’s online backup API and creates a SHA-256 manifest. Do not copy a live database file manually.

The final pre-cleanup backup is `BK-2026-0009` and has been verified. A new backup must receive a new reference; do not overwrite this one.

## Reports and tool readiness

Use the case’s Reports page to create and verify a report. Enable the MFAI section only after event analyses exist. Open Forensic Tools/System Health to see actual detected tools and compatibility; an unavailable tool remains unavailable rather than being simulated.

## Future retraining only

`python -m self_ai.v3.phase5_pipeline` is development code for a future, separately versioned experiment. It must not be run as ordinary application operation and it must never reopen the completed LOCKED_TEST. A future retraining project requires a new dataset/version, new untouched holdout and new governance ledger. Normal users must not access protected labels or locked partitions.

`python -m self_ai.v3.release verify` is read-only. `python -m self_ai.v3.release build` is a pre-test construction command and is programmatically refused because the immutable locked-test report exists.
