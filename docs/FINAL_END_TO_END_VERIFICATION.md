# MedForensics AI — Final End-to-End Application Verification

## Verification scope and outcome

- Test date: 2026-10-13 (Asia/Calcutta).
- Verification case activity occurred on 2026-10-12 UTC.
- Safety checkpoint commit: `1064e10192f195ace3b2a2ca0c549c91d1047223` (`research: freeze final MFAI verification state`).
- Database backup: `BK-2026-0013`, `backups/BK-2026-0013.sqlite3`, 7,467,008 bytes.
- Database backup SHA-256: `60d78e836c76cf6640eb3b930731735bab0459b4ffe30e59562dcff715ecf68d` (verified).
- Final verdict: **NOT YET READY — FIX REQUIRED**. The evidence, analysis, tools, acquisition, review, and PDF workflow completes, but the workspace violates the dashboard-only search requirement and the Start Investigation connector-status JavaScript is blocked by the current CSP.

## Frozen MFAI state

- Final model SHA-256: `efd44b2beef7f0cb525a33f3d4e556d136e9fdccc03aec79ce5c3e8038a88b62`.
- Final correlation-logic SHA-256: `8a55a7a8214ae42f3dacac89a8a5208d631c665ea02ffc21b30122ced0d535d9`.
- Every file hash and runtime-source hash in `self_ai/final_mfai/release_candidate/FREEZE_MANIFEST.json` was recomputed and matched.
- Rebuilding the canonical identity material reproduced the final model hash exactly.
- No training, threshold changes, correlation-logic changes, or new MFAI version were performed.

## Application startup and persistence

- MedForensics AI: `http://127.0.0.1:5077`, started successfully by `scripts/windows/start_medforensics_demo.cmd`; `/health` returned HTTP 200.
- Meridian Digital Hospital: `http://127.0.0.1:5088`, started successfully by the same normal launcher; `/health` returned HTTP 200.
- Both applications were stopped by `scripts/windows/stop_medforensics_demo.cmd` and restarted by the normal launcher.
- Persistent connector configuration survived in `instance/local_connector.json`, including Meridian base URL `http://127.0.0.1:5088` and a configured monitoring token. No temporary command-window configuration was required.
- Schema migration `m29a20261010` was applied cleanly and is the current migration head.

## Fresh connected investigation

| Field | Persisted value |
| --- | --- |
| Investigation | `INV-2026-0007` (database ID 7) |
| Case | `MF-2026-0032` (database ID 32) |
| Title | Final E2E Meridian Investigation 2026-10-12 |
| Target | Meridian Digital Hospital |
| Target URL | `http://127.0.0.1:5088` |
| Connection type | `CONNECTED_APPLICATION` |
| Connector provider/status | `meridian` / `CONNECTED` |
| Authorization | Confirmed by `admin` at 2026-10-12 17:45:25.839066 UTC |
| Created | 2026-10-12 17:45:25.849767 UTC |
| Connector checked | 2026-10-12 17:46:23.718579 UTC |
| Source simulation | `SIM-2026-0016` |
| Analysis status | `COMPLETED_WITH_WARNINGS` (one source record lacked a timestamp) |

The connected collector authenticated, collected the fresh Meridian simulation, persisted its package, and completed the pipeline without a connector error.

## Evidence, integrity, normalization, and timeline

- Evidence: 11 persisted items, `EV-2026-0134` through `EV-2026-0144`; all 11 are `Verified`.
- Evidence records include source, collection time, SHA-256, byte size, evidence type, collection method, provenance, and custody events.
- Independent sample verification: persisted `EV-2026-0134` SHA-256 `a57f4b4a767be7d8eb2a3b47857f9bfffde6ca3f444319f125dfdaa8a76db97b`; recomputed value identical; result `MATCH`.
- Normalized events: 57 total; 56 timestamped and one untimestamped manifest record.
- Timestamped range: 2026-10-12 17:46:00 through 2026-10-12 18:05:38 UTC.
- Event categories: Authentication 26, Medical Device 10, System 7, Network 6, EHR Access 4, Other 3, File Activity 1.
- Timeline: `TL-2026-0033`, 57 events, status `Completed With Warnings`, zero errors. Events retain evidence links. The warning truthfully records `EN-2026-001146: Missing timestamp`; timestamped events are chronologically ordered.

## Deterministic analysis

- Finding: `FD-2026-000101`.
- Rule: `AUTH-001` — Repeated Failed Logins.
- Severity: Medium; nine events from 2026-10-12 17:57:55 through 17:59:23 UTC.
- Trigger/support events: `EN-2026-001099`, `EN-2026-001100`, `EN-2026-001101`, `EN-2026-001102`, `EN-2026-001103`, `EN-2026-001104`, `EN-2026-001105`, `EN-2026-001107`, and `EN-2026-001109`.
- Source evidence for every linked event: `EV-2026-0134`.

## MFAI event and sequence analysis

- Event-level runs: 56, range `MFAI-2026-000642` through `MFAI-2026-000697`.
- Event predictions, seven governed class scores, model identity, evidence/event references, confidence, and explanations are persisted. No retraining occurred.
- Final sequence runs: 14, range `MFAIS-2026-000001` through `MFAIS-2026-000014`.
- Every sequence run uses the exact frozen final model hash, the 39-feature contract, maximum 32 events, and the final 10-minute relationship policy. A connected component may span more than ten minutes through a chain of individually time-valid relationships; the strongest group spans 17:47:10–18:00:03 UTC.
- Strongest persisted group/run: `MFAIS-2026-000006` (the correlation-group identifier for this verification).
- Correlated-attack incident ID: none, truthfully, because the frozen model persisted `NO_CORRELATED_ATTACK` rather than asserting an attack incident.
- Group members: 17 source-linked events, four source evidence records (`EV-2026-0134`, `EV-2026-0136`, `EV-2026-0137`, `EV-2026-0138`), actor `USER-DOC-001`, and source `WS-DOC-001`.
- Frozen result: predicted class `NORMAL`, attack-chain probability 0.535999, correlation state `NO_CORRELATED_ATTACK`, human review required.
- Seven class scores are persisted. The dominant score is `NORMAL` 0.956177; `AUTHENTICATION_ANOMALY` is 0.039456; all other classes are persisted in the run record.
- Explanation evidence is persisted rather than invented: identity overlap, source overlap, temporal proximity, causal order, compatible event categories, link scores, connected-component sizes, member event IDs, evidence IDs, and important transitions. No bridge events were detected for this group.
- Attack-chain correlation pipeline verification: PASS. This means ordering, grouping, scoring, persistence, explanation, and review requirements functioned; it does **not** mean the frozen model classified the sequence as an attack.

## Benign control

- Separate benign investigation/case: `INV-2026-0008` / `MF-2026-0033`.
- Source simulation: `SIM-2026-0017`.
- Fourteen sequence runs: `MFAIS-2026-000015` through `MFAIS-2026-000028`.
- Every run persisted `NORMAL` / `NO_CORRELATED_ATTACK`; the maximum attack-chain probability was 0.058808. The benign multi-event sequence was not promoted into an attack.

## Forensic tools and routing

| Tool | Version | Integration/readiness | Fresh run/result |
| --- | --- | --- | --- |
| Autopsy | 4.23.1 | Detected; Desktop Bridge | `FTR-2026-000030`; verified handoff for `EV-2026-0143`; Awaiting External Analysis |
| Volatility 3 | 2.28.0 | Detected; CLI | No compatible memory image, so correctly not executed |
| TShark | 4.6.4 | Detected; CLI | `FTR-2026-000031`; Completed; one packet decoded from `EV-2026-0140` |
| Wireshark | 4.6.4 | Detected; Desktop Companion | Compatible PCAP available (`EV-2026-0140`); optional interactive review; no automated result claimed |
| YARA | 4.5.5 | Detected; CLI | `FTR-2026-000032`; Completed; zero managed-rule matches for `EV-2026-0134` |
| ExifTool | 13.59 | Detected; CLI | `FTR-2026-000033`; Completed; 23 metadata fields from `EV-2026-0141` |

Routing was compatibility-based: logical/disk evidence to Autopsy, packet capture to TShark/Wireshark, suspicious-file evidence to YARA, and metadata-bearing evidence to ExifTool. Volatility was withheld because no compatible memory image existed. Fresh tool-detail pages and sampled historical run/acquisition detail pages loaded without HTTP 500.

## RAW/DD acquisition and metadata

- Acquisition: `ACQ-2026-000001`.
- Authorized read-only logical source: `yara_marker.txt`, 54 bytes.
- Output: `yara_marker-forensic.dd`, RAW/DD, 54 bytes; output evidence `EV-2026-0144`.
- Source and image SHA-256: `6e823d193ca72fa7a56ed158539045281123dabbf78b27c205cabc13ab04ff82`.
- Result: `COMPLETE`; integrity `Verified`; byte-for-byte size and hash match; authorization, operator, method, timestamps, and provenance persisted.
- This test does not claim physical-disk acquisition.
- ExifTool persisted its raw/important metadata, source evidence, version 13.59, timestamp, result record, and provenance.

## Workspace and human review

- Overview, Evidence & Timeline, AI Analysis, Forensic Analysis, and Final Report all loaded without HTTP 500.
- The five-tab requirement is nevertheless marked FAIL because the shared search control appears outside Dashboard, contrary to the explicit dashboard-only requirement.
- Human review: `SUPPORTED`, by `admin`, persisted at 2026-10-12 18:14:13.213135 UTC.
- Review note: “Persisted synthetic Meridian evidence, deterministic findings, source-linked event analysis, and frozen MFAI outputs support this bounded investigator assessment; AI remains advisory.”
- The same reviewer, timestamp, state, and note were propagated to all 56 event runs and all 14 sequence runs. The AI did not choose the human conclusion.

## Final report and integrity

- Report: `RP-2026-0040`, database ID 37, version 3.
- Persisted PDF: `generated_reports/cases/32/RP-2026-0040/report.pdf`.
- Download filename: `MF-2026-0032_RP-2026-0040_report.pdf`.
- Generated: 2026-10-13 06:15:07.537529 UTC; verified: 2026-10-13 06:15:07.783711 UTC.
- Size: 46,946 bytes; 15 A4 pages; valid `%PDF-1.4` signature; MIME type `application/pdf`; not encrypted; no embedded JavaScript.
- Stored SHA-256: `091730a4d66c69140e7d3295542015b5c7c7d0a788a86b78ac4c78720d063d91`.
- Recomputed persisted-file SHA-256: identical.
- Authenticated Download PDF response: HTTP 200, `application/pdf`, 46,946 bytes, identical SHA-256 and signature. The download is the same persisted artifact and did not regenerate it.
- All 15 rendered pages were visually inspected. They are legible and contain the required investigation, evidence, acquisition/integrity, metadata, timeline, deterministic, event MFAI, sequence MFAI, attack-chain, tool, human-review, custody/provenance, conclusion, and report-integrity sections.
- Graphs and counts use persisted investigation data; no synthetic presentation-only values were introduced.

## Error sweep and automated tests

- Current verification run HTTP 500 count: 0.
- Current request logs contain no traceback, unhandled exception, missing template, database error, connector error, MFAI load error, report-generation error, or broken detail/download route. Older logs contain historical 2026-10-07 errors and were not misreported as part of this run.
- Focused connected-workflow/regression suite: 26 passed in 43.20 seconds.
- Canonical full-suite command: `.\.venv\Scripts\python.exe -B -m pytest tests self_ai\tests -q -p no:cacheprovider --tb=short`.
- Canonical full-suite result: **2,156 passed, 1 intentionally skipped, 0 failures, 0 errors, 1 pre-existing SQLAlchemy warning in 40,962.24 seconds (11:22:42)**.
- A bare repository-root collection is intentionally non-canonical because retained `release_staging` and `release_validation` trees contain duplicate test-module copies; the repository README explicitly documents the canonical test roots above.

## UI freeze verification and remaining limitations

- `git diff -- app/templates app/static` is empty. No CSS, HTML, image, color, layout, sidebar, topbar, dashboard, spacing, or other approved UI asset was changed.
- Remaining functional bug 1: the shared search bar renders in investigation workspace tabs instead of Dashboard only.
- Remaining functional bug 2: the Start Investigation connector-status panel remains `CHECKING` because its inline JavaScript is blocked by the current `script-src 'self'` Content Security Policy; the backend connector and connected collection itself succeed.
- E01 is unavailable because no E01 acquisition tool is installed.
- Physical-device acquisition is unverified and is not claimed.
- Volatility requires compatible memory-image evidence.
- Autopsy and Wireshark retain human desktop steps; automated completion is not claimed.
- The frozen fresh-scenario result is `NO_CORRELATED_ATTACK`; this verification did not alter thresholds or correlation logic to force a positive result.
- External MFAI benchmark sizes are finite.
- MFAI is an investigator aid. Human review remains authoritative.
