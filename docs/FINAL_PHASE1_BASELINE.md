# Final development Phase 1 — baseline before changes

Recorded 2026-09-14. Command: `.\.venv\Scripts\python.exe -B -m pytest tests self_ai/tests -q -p no:cacheprovider --tb=short`.

Total 1927; passed 1926; failed 0; skipped 1; errors 0; warnings 1; duration 722.29 seconds. Counts match the prior audit, duration differs. Existing warning: SQLAlchemy Evidence identity-map replacement in test_evidence_number_generation_and_non_reuse_after_delete. Existing intentional one-time locked-evaluation preflight skip remains; no evaluation command was run.

PHASE1_BASELINE_COMMIT: UNAVAILABLE (project and parent are not usable Git repositories).

PHASE1_WORKING_TREE_STATUS: UNAVAILABLE; existing user work preserved in ../phase1-checkpoint-20260914-113311/source-checkpoint.zip. That directory also contains a SQLite online backup, checkpoint details and protected-file hashes. No application edits preceded the baseline.

Entrypoints before changes: run.py/serve.py/wsgi.py use app.create_app, MedForensics development port 5077. run_meridian.py/serve_meridian.py/wsgi_meridian.py use create_meridian_app, development port 5088. Root app.py uses legacy medforensics.create_app and debug=True: unsafe ambiguous entrypoint. Meridian defaults to the same database as MedForensics.

Read-only live SQLite checks: quick_check ok; foreign_key_check zero violations; alembic revision g20a20260906. No schema changes or data resets performed.
