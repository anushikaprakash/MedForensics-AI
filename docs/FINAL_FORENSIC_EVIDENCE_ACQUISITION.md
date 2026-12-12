# Final Forensic Evidence and Acquisition Completion

## Scope

This completion preserves the existing MedForensics application, Meridian connector, investigation records, report records, external-tool history, and frozen MFAI-Core v3 bundle. It adds truthful evidence classification, per-item tool routing, local authorized RAW/DD acquisition, metadata presentation, result interpretation, correlation, and report provenance.

## Evidence categories

The case evidence model supports structured log/audit evidence, network captures, memory evidence, disk/logical images, suspicious files, metadata-bearing evidence, and general files. Each record retains its original filename, type, detected format, source, collection details, size, SHA-256, integrity status, acquisition information, provenance, and derived compatibility list.

Compatibility is evaluated per evidence item. Autopsy receives disk/logical sources; Volatility receives memory images; TShark and Wireshark receive captures; YARA receives appropriate preserved files; and ExifTool receives metadata-bearing formats. An unavailable or incompatible route remains explicitly unavailable and is never converted into a result.

## Authorized RAW/DD acquisition

The local acquisition workflow requires a case, source description, source type, operator identity, and explicit authorization confirmation. The application stages the uploaded source, hashes it, creates a byte-for-byte `.dd` destination, hashes the destination independently, re-hashes the source, compares both size and digest, records real lifecycle events, and creates an evidence record only after verification succeeds. It does not mount, format, overwrite, or delete the supplied external source.

This release does not claim physical-device access. Physical acquisition remains disabled because no verified raw-device workflow and permission model is configured. E01 creation remains disabled and is shown as `E01 ACQUISITION TOOL NOT INSTALLED` when `ewfacquire` is absent; an `.e01` extension is never fabricated.

## Metadata, interpretation, and correlation

ExifTool output is stored as the real raw JSON returned for a safe workspace copy. The UI shows raw metadata first, then a bounded important-field projection and a separate human-review interpretation. Evidence guidance uses stored metadata, evidence type, compatible routes, and stored MFAI context. MFAI remains an event classifier and does not control forensic tools.

Correlation includes only accepted, actually executed, completed results. Pending desktop handoffs, missing evidence, incompatible tools, and failed executions are listed separately and never represented as affirmative findings.

## Reports and preservation

Generated reports now include evidence collection/provenance fields, RAW/DD acquisition logs and hashes, metadata evidence, accepted external-tool results, and the forensic correlation summary. The evidence manifest also retains acquisition details.

Migrations `m26a20260928` through `m28a20260928` are additive/structural and preserve records. Before applying them to the local professor-demo database, a safety copy was created in `backups/`. Post-migration verification confirmed that `INV-2026-0001`, `MF-2026-0026`, its 57 normalized events, 56 MFAI results, and `RP-2026-0029` remain present.

## Validation

Focused tests cover all seven evidence categories, per-item routing, actual RAW/DD byte creation, source/image hashing, size and digest verification, source-byte preservation, real ExifTool metadata, non-fabricated guidance, correlation exclusion, acquisition pages, report content, and fresh migration. The complete regression suite is the release gate; completion requires zero failures and zero errors.

## Change inventory

- `.env.example` and `app/config.py`: define and validate protected acquisition storage.
- `app/models.py`: extend evidence provenance/result fields and add acquisition records/events.
- `app/evidence/forms.py`, `app/evidence/routes.py`, `app/evidence/services.py`, and `app/evidence/validators.py`: collect, retain, validate, and recompute evidence metadata and compatibility.
- `app/evidence/meridian_import.py`: classify imported bundle artifacts into truthful evidence categories.
- `app/forensic_tools/compatibility.py`: central per-item evidence/tool routing rules and missing-evidence reasons.
- `app/forensic_tools/acquisition.py`: authorized RAW/DD copy, hashes, verification, events, provenance, and evidence creation.
- `app/forensic_tools/intelligence.py`: grounded guidance, metadata views, result interpretation, and accepted-result correlation.
- `app/forensic_tools/constants.py`: align adapter extension declarations with truthful routes.
- `app/forensic_tools/forms.py` and `app/forensic_tools/routes.py`: expose acquisition and enriched tool workspaces.
- `app/forensic_tools/services.py` and `app/forensic_worker/services.py`: enforce compatibility before local or worker execution and classify metadata results.
- `app/forensic_tools/adapters/exiftool.py`: execute against a safe workspace copy while preserving real raw output and hiding protected paths.
- `app/guidance/services.py`: surface evidence-specific applicability, requirements, and formats.
- `app/investigation/connected.py`: route each bundle item independently and expose correlation data.
- `app/security/permissions.py`: apply existing case authorization to acquisition detail records.
- `app/reports/context_builder.py`, `app/reports/section_builders.py`, `app/reports/services.py`, and `app/reports/manifest.py`: include acquisition, metadata, tool, correlation, hash, and provenance records in reports/manifests.
- `app/templates/dashboard/_sidebar.html`: expose the standalone Forensic Tools workspace.
- `app/templates/evidence/_metadata_form.html`, `app/templates/evidence/upload.html`, and `app/templates/evidence/detail.html`: collect and show provenance, detected format, grounded guidance, metadata, and evidence-selection actions.
- `app/templates/forensic_tools/hub.html`, `app/templates/forensic_tools/case_tools.html`, and `app/templates/forensic_tools/run_detail.html`: show the seven capabilities, per-item routing, raw results first, interpretation, and correlation.
- `app/templates/forensic_tools/acquisition.html` and `app/templates/forensic_tools/acquisition_detail.html`: provide authorized acquisition input, capability limitations, hashes, real stage log, and analyze links.
- `app/templates/investigation/connected_workspace.html`: add truthful bundle routing, missing-evidence actions, and accepted-result correlation.
- `migrations/versions/m26a20260928_add_forensic_acquisition_and_evidence_provenance.py`: add the new evidence/acquisition schema.
- `migrations/versions/m27a20260928_align_acquisition_unique_indexes.py` and `migrations/versions/m28a20260928_align_connected_unique_indexes.py`: remove redundant indexes while retaining unique constraints.
- `sample_data/phase3_forensic_tools/synthetic_disk.img`: safe test-only logical-image handoff fixture; it is not represented as a real incident result.
- `tests/test_final_forensic_completion.py`: focused acceptance tests for the completed workflow.
- `tests/test_phase3_forensic_tools.py`, `tests/test_evidence_management.py`, `tests/test_final_phase1_configuration.py`, `tests/test_phase8_case_integration.py`, and `tests/test_sidebar_migration.py`: update existing contracts for the expanded evidence model and new migration head.
