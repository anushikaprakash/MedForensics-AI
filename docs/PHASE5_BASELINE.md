# Phase 5 Baseline

Recorded before any Phase 5 source change on 2026-09-21.

## Test baseline

- Command: `.venv\\Scripts\\python.exe -B -m pytest tests self_ai/tests -q -p no:cacheprovider --tb=short --junitxml=reports\\phase5-baseline-tests.xml`
- Result: **2,040 passed, 1 skipped, 1 warning**
- Duration: 1,379.86 seconds
- Exit status: 0
- JUnit evidence: `reports/phase5-baseline-tests.xml`
- Warning: the existing SQLAlchemy identity-map warning in `tests/test_evidence_management.py`; no test failed.

## Recovery checkpoint

- Source checkpoint: `phase5-checkpoint-20260921/medforensics-source-pre-phase5.zip`
- Source checkpoint SHA-256: `1452202c0a3eab30f1dc07ff8ca7beeaf63d687e5a35302d9401a743709d2155`
- Database backup: `phase5-checkpoint-20260921/online-backup/BK-2026-0006.sqlite3`
- Database manifest: `phase5-checkpoint-20260921/online-backup/BK-2026-0006.manifest.json`
- Database verification: SHA-256, byte size, manifest, and SQLite integrity verified through the application backup verifier.

## Frozen inputs

- Dataset: MFAI Dataset v3.0.0
- TRAIN: 24,200
- VALIDATION: 6,400
- ROBUSTNESS: 3,200 (diagnostic only)
- LOCKED_TEST: 4,800 (unopened at baseline)
- Locked-test access count: 0
- Locked-test evaluation count: 0

Phase 5 changes must preserve the Phase 1–4 evidence and treat this document and JUnit output as the pre-change comparison point.
