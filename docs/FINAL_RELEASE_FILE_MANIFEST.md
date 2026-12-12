# Final Release File Manifest

Release preparation date: 7 October 2026. This manifest defines the clean, synthetic local-demonstration release boundary. The release is assembled from the final Git commit plus explicitly selected runtime data. It does not destructively clean the working repository.

## Classification

| Path | Classification | Reason retained or excluded |
|---|---|---|
| `app/` | REQUIRED_RUNTIME | Flask application, security boundary, cases, evidence, timeline, detection, MFAI integration, reports, connected investigations, forensic adapters and templates/static assets. |
| `meridian_app/` | REQUIRED_RUNTIME | Independent Meridian application, authenticated monitoring API and evidence-package boundary. |
| `run.py`, `run_meridian.py`, `serve*.py`, `wsgi*.py` | REQUIRED_RUNTIME | Local development and production-like entry points. |
| `migrations/` | REQUIRED_RUNTIME | Alembic history through `m28a20260928`; required for schema inspection and upgrades. |
| `requirements*.txt` | REQUIRED_RUNTIME | Dependency declaration, production constraints and frozen runtime lock. |
| `.env.example`, `edge_agent.env.example` | REQUIRED_RUNTIME | Non-secret configuration templates. A real `.env` and connector token are deliberately excluded. |
| `scripts/` | REQUIRED_RUNTIME | Windows start/stop/autostart, setup and validation scripts. The local launcher enables the frozen v3 engine and generates no committed credential. |
| `tools/` source files | REQUIRED_RUNTIME | Release, dataset, validation and forensic integration helpers. Workstation-downloaded third-party binaries under `tools/forensic_runtime/` are excluded and documented as prerequisites. |
| `self_ai/release/mfai_core_v3/` | REQUIRED_MODEL | Frozen v3 weights, 41-feature contract, preprocessing, calibration, labels, confidence policy, manifests, hashes, metrics and model cards. |
| `self_ai/v3/` | REQUIRED_MODEL | v3 generation/training/evaluation source, sealed release-candidate manifests and research traceability required by verification tests. |
| `self_ai/v2/`, `self_ai/models/`, `self_ai/data/`, `self_ai/config/`, remaining tracked `self_ai/` | REQUIRED_MODEL / REQUIRED_TEST | Historical v1/v2 lineage, datasets, configs, tests and verification logic referenced by current documentation and regression tests. |
| `instance/medforensics.db` release copy | REQUIRED_DEMO | SQLite online-backup copy containing synthetic/project records, including the prepared `INV-2026-0001` and fresh acceptance `INV-2026-0005` workflows, their cases, MFAI/tool results and verified reports. |
| `instance/meridian.db` release copy | REQUIRED_DEMO | SQLite online-backup copy of the independent synthetic Meridian state. |
| `uploads/cases/26/` | REQUIRED_DEMO | Preserved synthetic source evidence used by prepared investigation `INV-2026-0001`. |
| `generated_reports/cases/26/` | REQUIRED_DEMO | Prepared report artifacts for `RP-2026-0029`. |
| `forensic_workspaces/case-26/` | REQUIRED_DEMO | Prepared Autopsy handoff and real TShark/YARA/ExifTool derived artifacts. |
| `uploads/cases/30/`, `generated_reports/cases/30/`, `forensic_workspaces/case-30/` | REQUIRED_DEMO | Fresh final-product acceptance investigation `INV-2026-0005`, case `MF-2026-0030`, and verified report `RP-2026-0033`. |
| `meridian_data/` | REQUIRED_DEMO | Current synthetic Meridian-generated packages/exports used by the local demonstration boundary. |
| `sample_data/` | REQUIRED_DEMO / REQUIRED_TEST | Small synthetic fixtures used by documented demos and forensic adapter tests. |
| `research_evidence/` | REQUIRED_MODEL / REQUIRED_TEST | Tracked synthetic research artifacts referenced by manifests and tests. |
| `tests/`, `self_ai/tests/` | REQUIRED_TEST | Complete application/model regression and final repair tests. |
| `docs/`, `README.md`, `AGENTS.md` | REQUIRED_DOCUMENTATION | Architecture, scope, safety, training/evaluation, professor demo, operations and release guidance. |
| `hardware/` | REQUIRED_DOCUMENTATION / REQUIRED_TEST | Optional synthetic edge-lab source and documentation; physical validation remains pending. |
| legacy tracked `medforensics/`, root `static/`, root `templates/` | REQUIRED_TEST / REQUIRED_RUNTIME COMPATIBILITY | Retained because imports, compatibility checks, migrations or tests reference these tracked paths. They were not guessed to be obsolete. |
| empty tracked `__init__.py`, `.gitkeep`, package/sentinel files | REQUIRED_RUNTIME / REQUIRED_TEST | Structurally required import/package/discovery markers; zero length is not a deletion criterion. |
| `.git/`, `.venv/`, `__pycache__/`, `.pytest_cache/`, `*.pyc` | EXCLUDED_JUNK | Repository metadata, local environment and generated caches. |
| `.env`, `instance/local_connector.json` | EXCLUDED_SECRET | Local configuration and generated connector credential. The release bootstraps a new ignored credential. |
| `backups/` | EXCLUDED_JUNK | Duplicate pre-change and development database copies; the release databases are independently verified copies. |
| `logs/`, old screenshots and `outputs/` | EXCLUDED_JUNK | Temporary/debug/startup logs and historical visual-validation output not required by runtime/tests. |
| old `dist/`, `build/`, release staging/validation directories and ZIPs | EXCLUDED_JUNK | Generated packaging output; never nested in the final archive. |
| unselected historical runtime evidence/reports/workspaces | EXCLUDED_JUNK | Not referenced by the prepared or fresh acceptance investigations. The database retains historical record metadata, but the clean submission includes the complete artifacts for the two validated demonstrations. |
| `uploads/cases/17/*.raw` 512 MiB synthetic test image | EXCLUDED_JUNK | Historical generated test image not used by `INV-2026-0001` or the fresh release acceptance investigation. |
| `tools/forensic_runtime/` | EXCLUDED_EXTERNAL | Locally downloaded third-party tools/test images. Integration code and exact prerequisite versions are retained; third-party installation remains external. |

## Reference audit performed

The release boundary was checked against Python imports, Jinja template/static references, Alembic revision ancestry, MFAI v1/v2/v3 manifests, dataset manifests, forensic registry/adapters/rules, Windows scripts, tests/fixtures, and the persisted evidence/report paths for the prepared and fresh acceptance investigations. No tracked source file was removed merely because it appeared old.

## Security and evidence boundary

All included case/evidence/model data is synthetic/project data. The release does not contain `.env`, the generated Meridian bearer credential, plaintext passwords, session cookies, API keys, application logs, database backups, WAL/SHM files or real patient data. Passwords remain one-way hashes in the synthetic demonstration database; no default credential is documented or introduced.

