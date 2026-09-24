# MedForensics AI

> Production deployment: Render Blueprint (`render.yaml`) with Waitress, managed PostgreSQL, shared Redis-compatible rate limiting, private persistent storage, HTTPS health checks, and an optional authenticated forensic workstation worker. See [Production deployment](docs/PRODUCTION_DEPLOYMENT.md) and [Secure forensic worker](docs/FORENSIC_WORKER.md). Local SQLite development remains supported.

**AI-Assisted Healthcare Digital Forensic Investigation Platform**  
Release candidate: `1.1.0-rc1`

Final-development Phase 5 is complete. MFAI-Core v3 was trained from scratch on synthetic, group-isolated Dataset v3.0.0; C32_WEIGHTED was selected and calibrated using VALIDATION, frozen, and evaluated exactly once on LOCKED_TEST. The permanent ledger is 1 access / 1 evaluation with post-test tuning **NONE**. The verified release is integrated with persistent, reviewable, case-scoped predictions and report provenance. Final automated verification: 2,054 passed, 1 expected skip, 0 failures/errors, and 1 warning. See the [Phase 5 results](docs/FINAL_PHASE5_RESULTS.md), [final model card](self_ai/release/mfai_core_v3/FINAL_MODEL_CARD.md), and [operation guide](docs/FINAL_OPERATION_GUIDE.md).

Final-development Phase 3 external-tool integration remains complete. Real execution is verified for Volatility 3, TShark, YARA, ExifTool, and the Wireshark desktop companion. A genuine Autopsy 4.23.1 case analysis and HTML export completed the human-in-the-loop desktop round trip into MedForensics run `FTR-2026-000002`. See the [final results](docs/FINAL_PHASE3_RESULTS.md), [architecture](docs/PHASE3_FORENSIC_TOOL_ARCHITECTURE.md), [tool matrix](docs/PHASE3_TOOL_MATRIX.md), and [demo guide](docs/PHASE3_FORENSIC_TOOLS_DEMO.md). This is an academic, synthetic-data integration result—not production or clinical validation.

Final development Phase 2: [investigator user guide](docs/FINAL_PHASE2_USER_GUIDE.md), [40-feature matrix](docs/FINAL_PHASE2_FEATURE_MATRIX.md), and [verification / change ledger](docs/FINAL_PHASE2_RESULTS.md). These describe the current local-MFAI workspace, scoped search/threat/audit views, evidence workflow and limitations. The matrix is a web-functionality checklist, not an accuracy or production-readiness score.

Current stabilization guidance: [Final development Phase 1](docs/FINAL_PHASE1.md), [baseline](docs/FINAL_PHASE1_BASELINE.md), and [verification results](docs/FINAL_PHASE1_RESULTS.md). These supersede historical startup/configuration advice below. Main development: `python run.py` on 5077; independent Meridian: `python run_meridian.py` on 5088. Existing shared Meridian data requires the documented deliberate setup/copy step; no database is automatically moved.

MedForensics AI is a local, case-scoped platform for controlled synthetic healthcare-security investigations. It preserves source evidence, verifies byte integrity, normalizes security events, reconstructs timelines, creates explainable rule findings, verifies investigator claims, offers optional grounded AI assistance, and produces traceable forensic reports and investigation packages.

> Synthetic data only. This is an investigator-assistance and academic research system—not a clinical system, medical device, legal decision maker, compliance certification, or substitute for qualified human review.

## Problem

Healthcare-security investigations often require analysts to correlate identity, firewall, network, EHR, server, file-activity, and connected-device records. The evidence may be incomplete or inconsistent, while conclusions must remain traceable to source records. AI summaries add value only when they are bounded, referenced, and kept separate from original evidence and deterministic analysis.

## Solution

MedForensics AI brings the workflow into one secured application. Every derived event, timeline entry, finding, verification link, AI citation, report reference, and package artifact remains connected to an authorized case record. Missing links and stale outputs are surfaced rather than silently repaired.

## Key Features

- Authorization-scoped Investigation Command Center with real aggregates, recent activity, alerts, and engine status
- Administrator-issued accounts; Administrator, Investigator, Reviewer, and Auditor roles; case-level assignments
- Controlled CSV, JSON, TXT, and LOG evidence intake up to 10 MB
- Preserved stored bytes, atomic evidence references, SHA-256 hashing, re-verification, and activity history
- Deterministic parsers producing source-linked normalized events, warnings, confidence, search, and pagination
- Stable timeline reconstruction without invented timestamps, plus history, annotations, stale detection, and CSV export
- Seven explainable healthcare-security detection rules with event-linked findings and investigator review
- Optional grounded AI that is disabled safely by default and rejects missing or cross-case references
- Deterministic claim verification with five outcomes, published score factors, evidence gaps, snapshots, stale state, and separate human review
- Versioned HTML/PDF/JSON forensic reports with manifests, source links, stale warnings, and PDF integrity checks
- Record-derived ten-stage case workflow, explainable readiness score, health panel, and context-aware quick actions
- Evidence-lineage graph and CLI traceability validation across the complete provenance chain
- Metadata/results-only Investigation Package ZIP with per-artifact and final-package SHA-256 verification
- Read-only case archival and audited restore without deleting evidence or reports
- Synthetic Hospital Digital Twin, Virtual Edge gateway, and optional unvalidated ESP32 telemetry source
- Synthetic research framework with ground truth, reproducibility metadata, and measured parser/timeline/detection/claim/AI/traceability metrics
- Append-only security audit views, verified SQLite backups, release diagnostics, and deterministic demo preparation

## Complete Investigation Workflow

```text
Sign in
  -> Create or open an authorized case
  -> Collect synthetic evidence
  -> Verify SHA-256 integrity
  -> Parse into normalized events
  -> Search and review events
  -> Build a deterministic timeline
  -> Run explainable detection
  -> Review findings
  -> Use grounded AI when approved (optional)
  -> Create and verify claims
  -> Record investigator review
  -> Generate and verify a forensic report
  -> Inspect evidence lineage and audit history
  -> Create and verify an Investigation Package
  -> Archive the case read-only when appropriate
```

## Architecture

```text
Manual Synthetic Upload | Digital Twin | Virtual Edge | Optional ESP32
                              |
                              v
Evidence Ingestion -> Preserved Bytes -> SHA-256 -> Parser -> Normalized Events
                              |
                              v
Timeline -> Rule Detection -> Findings -> Optional Grounded AI
                              |
                              v
Claim Verification -> Human Review -> Report -> Investigation Package

Authentication + RBAC + Case Authorization + CSRF + Audit + Backups
surround the complete workflow.
```

See [Final Architecture](docs/FINAL_ARCHITECTURE.md) for component and trust-boundary details.

## Evidence Integrity

The application calculates SHA-256 when evidence is stored and preserves the exact bytes used by downstream analysis. Verification recalculates the hash and reports `Verified`, `Mismatch`, or `Missing` without replacing the original recorded value. Hashes detect byte changes; they do not prove that a source was truthful, collection was lawful, or external chain-of-custody requirements were met.

## Explainable Detection

Detection is deterministic and versioned. A finding identifies the triggering rule, severity, description, and supporting normalized events. Source changes can make an older run stale. Rules may produce false positives or false negatives and always require qualified review.

## Grounded AI

AI is optional and off by default. When explicitly configured, the assistant receives bounded structured case context and must return references that resolve to allowed records in the same case. Invalid output fails safely. AI content is labelled derived assistance, never becomes original evidence, and cannot change deterministic claim results.

## Local MFAI-Core Parallel Assistance

Phase 14 adds a backend-only, local MFAI-Core adapter behind the independent `MFAI_ENABLED=false` feature flag. It reuses the verified Phase 13 inference engine and returns deterministic findings, MFAI prediction/explanation/provenance, comparison state, and safety metadata in separately identifiable sections. Missing or corrupt AI artifacts never interrupt deterministic analysis, and MFAI cannot modify evidence, findings, timeline entries, claims, or forensic conclusions. No Phase 14 UI, route, database persistence, training, preprocessing refit, external AI call, or locked-test evaluation is present.

## Claim Verification

The verifier extracts atomic claim elements and evaluates same-case records for support, contradiction, completeness, diversity, time proximity, integrity, and parser quality. Results are `Supported`, `Partially Supported`, `Contradicted`, `Insufficient Evidence`, or `Unable to Determine`. Investigator review is retained separately from the system result.

## Forensic Reporting and Packages

Reports are immutable versioned projections in HTML, PDF, JSON, and evidence-manifest form. Stored source snapshots support stale detection, and final PDF bytes have a retained verification hash. Investigation Packages combine selected generated artifacts into a path-safe ZIP; original evidence is excluded by default and the package itself receives a retained SHA-256.

## Security

The application uses scrypt password hashes, generic login failures, configurable lockout/rate limits, idle timeout, session-version invalidation, CSRF, role plus case authorization, indirect-record case resolution, safe local redirects, security headers, controlled downloads, secret-redacted audit events, and verified SQLite backups. There is no public registration. Production use would additionally require organization-managed TLS, host hardening, filesystem permissions, monitoring, identity lifecycle, retention/legal hold, recovery, privacy assessment, and approval.

## Synthetic Hospital Digital Twin

The Meridian Care Hospital Digital Twin is a completely fictional, synthetic-only cybersecurity environment. Its deterministic foundation defines five logical private network segments, fictional IT/security systems, five simulated medical-device telemetry sources, five workstation roles, six clearly fictional identities, and validated user → workstation → network → system relationships. Stable definition IDs are reused across restarts; persisted assets retain database references and explicit synthetic metadata.

The topology is contextual metadata only: it performs no packet routing, discovery, scanning, authentication, medical treatment simulation, physiology, or device control. It contains no real patient, employee, credential, or medical-record data and connects to no real hospital, device, or external service. Existing deterministic scenarios and telemetry ingestion remain available for later roadmap phases, but this foundation does not add new activity or attack generation.

### Relationship-aware Meridian domain

The deterministic Phase 2 domain catalog gives future simulators a read-only query layer over eight logical departments, six workstations, six synthetic identities, one scheduled backup service, ten systems, five devices, five network segments, system dependencies, expected access and expected communication paths. Simulation identities are plain synthetic domain records—not authenticated MedForensics `User` accounts—and contain no passwords or secrets.

Stable relationships include:

```text
USER-DOC-001 → WS-DOC-001 → NET-CLIN-001
              → SYS-AUTH-001 → SYS-EHR-001 → SYS-DB-001

USER-SVC-001 → SVC-BACKUP-001 → SYS-FILE-001 → SYS-BACKUP-001

DEV-ECG-001 → NET-MED-001 → SYS-SEC-001 (synthetic telemetry context only)
```

`MeridianDomain` supports user/workstation lookup, role and department queries, assigned workstation lookup, normal-system lookup, dependency lookup, and network asset/device lookup. The definition validator rejects duplicate IDs or relationships and every unknown department, workstation, network, system, service, dependency, monitoring target or communication endpoint. These relationships create no sockets or authorization rights and do not alter original forensic evidence.

### Normal Hospital Behaviour Engine

`app.digital_twin.normal_behavior` generates genuine in-memory normal cybersecurity activity from the relationship-aware Meridian domain. It supports doctor, nurse, administrative, IT administrator, security analyst, backup service-account and synthetic medical-device profiles. Normal actions include authentication/session lifecycle, synthetic EHR search/view, logical file reads, administrative application access, infrastructure status review, security monitoring review, scheduled backup workflow, device online/heartbeat telemetry, allowed logical communications and benign system status.

Generation accepts a fixed timezone-aware start, 15-minute to 24-hour duration, integer seed, bounded `LOW`/`MEDIUM`/`HIGH` volume, and optional department/user/system/device selectors. It uses one local `random.Random(seed)` and a simulated clock—never wall-clock sleeps. Identical domain version and configuration produce byte-stable serialized output. Events use synthetic IDs, RFC1918 context and fictional record IDs such as `PAT-SYN-0001`; they contain no clinical data, credentials, attack labels, ground truth or expected predictions.

Conceptual normal sequence:

```text
USER-DOC-001 → WS-DOC-001 login → SYS-AUTH-001 authentication
→ SYS-EHR-001 record search/view → SYS-FILE-001 logical read → logout
```

The engine returns event dictionaries only. It does not persist a run, create evidence, cases, findings, claims or reports, invoke detection/AI, touch host files, or open network connections. A development-only JSON preview is available with:

```powershell
.\.venv\Scripts\python.exe -m flask --app run.py preview-normal-behaviour --seed 42 --start 2026-08-01T08:00:00+00:00 --duration-minutes 60 --volume LOW
```

### Simulation Run Management

Phase 4 wraps the normal engine with the existing durable `SimulationSession` model. A normal run follows `Created → Running → Completed` or `Created → Running → Failed`, has a unique `SIM-YYYY-NNNN` reference, and retains an immutable normalized configuration snapshot, application creator, hospital, seed, simulated start/duration, volume, generator/domain versions, event count and safe failure summary.

Three SHA-256 values support reproducible experiments:

- The **domain fingerprint** covers the complete stable Meridian domain manifest.
- The **reproducibility fingerprint** covers the normalized run configuration, generator version, domain version and domain fingerprint; it deliberately excludes row IDs and wall-clock execution times.
- The **event-stream digest** covers stable serialized Phase 3 event content and excludes the run reference so equivalent independently created runs compare equally.

These are simulation reproducibility checksums, not forensic evidence-integrity hashes. Current scenario events are also published to Meridian's own telemetry table so its token-protected monitoring API can expose observable synthetic events; protected ground truth remains separate. MedForensics never reads the Meridian database. Current-version completed runs can be reproduced and compared by count and digest. A generator or domain version mismatch is rejected honestly rather than claiming historical reproducibility.

Development commands:

```powershell
.\.venv\Scripts\python.exe -m flask --app run.py run-normal-behaviour --seed 42 --start 2026-08-01T08:00:00+00:00 --duration-minutes 60 --volume LOW
.\.venv\Scripts\python.exe -m flask --app run.py show-normal-run SIM-YYYY-NNNN
.\.venv\Scripts\python.exe -m flask --app run.py reproduce-normal-run SIM-YYYY-NNNN
```

Run creation, start, completion, failure and reproduction are recorded through the existing compact security-audit service. Event payloads and synthetic record IDs are not copied into audit records.

### Scenario Engine

Phase 5 composes the Phase 3 normal baseline with deterministic, telemetry-only scenario injectors. Scenario controls and resolved targets remain in the Phase 4 run configuration; generated event dictionaries never contain scenario IDs, names, attack types, truth labels, malicious flags or expected predictions. Scenario randomness uses a SHA-256-derived seed from the run seed, scenario ID and scenario version. Events retain valid Phase 2 users, workstations, systems, devices, departments and networks.

### Ground Truth and Experiment Manifests

Phase 6 attaches one protected `GroundTruthManifest` to each Phase 4/5 run. A draft is created with the validated run controls, then finalized only after successful event generation; failed runs discard their draft. The manifest stores schema, scenario, generator and domain versions, a neutral expected-anomaly vocabulary, affected fictional entities, semantic event milestones, expected source categories, a time window derived from generated scenario events, ambiguity/conflict semantics, limitations and a canonical SHA-256 experiment-integrity digest. This digest protects the truth definition; it is not a future evidence-file hash.

```text
Simulation Scenario
├── Evidence-Like Events → Forensic Pipeline
└── Protected Ground Truth → Evaluation Only
```

These branches remain separate until evaluation. The event generator recursively rejects answer-bearing keys, and the local ML adapter already accepts only a fixed allowlist of normalized observable fields, rejecting arbitrary manifest/truth metadata. Investigators cannot retrieve truth during blinded analysis. Authenticated Administrator, Reviewer and Auditor roles may use the narrowly scoped protected detail/verification routes; access and verification are audited without copying truth payloads into the audit trail. Finalized truth is ORM-protected against casual content mutation.

The expected-anomaly names are scenario-level neutral concepts, not asserted mappings to existing deterministic rules or the separate 40-feature MFAI label schema. Phase 6 generates no evidence files, cases, predictions or scores.

Development inspection commands:

```powershell
.\.venv\Scripts\python.exe -m flask --app run.py show-ground-truth SIM-YYYY-NNNN
.\.venv\Scripts\python.exe -m flask --app run.py verify-ground-truth SIM-YYYY-NNNN
.\.venv\Scripts\python.exe -m flask --app run.py check-scenario-leakage SIM-YYYY-NNNN
```

### Synthetic Forensic Evidence Generation

Phase 7 converts the reproducible Phase 3/5 event stream into deterministic files accepted by the existing generic parser registry:

```text
Simulation Events → Evidence Generators → Evidence Artifacts → Existing Parsers
```

Events are assigned exactly once to authentication JSON, firewall/network CSV, EHR-audit CSV, file-activity LOG, system/application LOG or device-telemetry JSON artifacts. The serializers use UTF-8, LF newlines, stable record order, sorted compact JSON and fixed CSV headers. Timestamps remain simulated ISO-8601 values. Fictional EHR records use `PAT-SYN-*`; file paths remain below `/synthetic/meridian/`; network values come from the private Meridian domain.

Completed-run artifacts are atomically finalized under the configured upload root at `generated/digital-twin/SIM-YYYY-NNNN/`. A label-free `artifact_manifest.json` records source category, safe filename, format, real parser name, record/byte counts, generation version and SHA-256 for each file. It contains no scenario ID, attack label, expected anomaly or ground truth. This SHA-256 protects pre-ingestion generated bytes; official evidence integrity and chain-of-custody begin only when Phase 8 submits those exact bytes through the existing evidence service.

Regeneration never silently overwrites a finalized directory. Identical content is verified and reused; any difference fails. Recursive Phase 6 leakage checks cover event inputs and the operational manifest, while tests inspect filenames, headers and file content. No case, `Evidence`, normalized event, finding, claim, timeline, report or AI output is created in this phase.

Development commands:

```powershell
.\.venv\Scripts\python.exe -m flask --app run.py generate-synthetic-evidence SIM-YYYY-NNNN
.\.venv\Scripts\python.exe -m flask --app run.py show-artifact-manifest SIM-YYYY-NNNN
.\.venv\Scripts\python.exe -m flask --app run.py verify-synthetic-evidence SIM-YYYY-NNNN
.\.venv\Scripts\python.exe -m flask --app run.py parse-synthetic-artifact SIM-YYYY-NNNN authentication_SIM-YYYY-NNNN.json
```

### Digital Twin → Investigation Workflow

Phase 8 connects a completed, generated run to the real case and evidence boundary:

```text
Run Simulation → Generate Evidence → Create/Select Case → Verify Artifact
→ Existing Evidence Ingestion → Official SHA-256 → Preserved Original → Custody
```

An Administrator or Investigator opens a completed run and selects **Create / attach investigation**. A new case receives the existing `MF-YYYY-NNNN` sequence and an Owner assignment, or the user may select only an active case they can modify. Before any import, every generated file is path-checked and rehashed against the label-free Phase 7 manifest. The existing evidence service then preserves the exact bytes, computes the official evidence SHA-256, creates the evidence record, and writes its initial custody entry. The two hashes must match.

Safe evidence metadata retains the Meridian Digital Twin name, `SIM-YYYY-NNNN` run reference, artifact ID, generated filename, source category, and synthetic status. Protected scenario truth and expected results are never copied into the case, evidence, custody, or operational import audit. A minimal association row links each evidence item back to its simulation and prevents the same artifact ID/hash being imported twice into the same case; importing the same artifact into a different authorized case is allowed. Multi-file imports are atomic: any storage, database, or hash failure rolls back every row and removes newly preserved copies. A hash mismatch stops before ingestion and is audited. Parsing and all downstream events, timelines, findings, claims, reports, and AI remain out of Phase 8 scope. See [Phase 8 Digital Twin Integration](docs/PHASE8_DIGITAL_TWIN_INTEGRATION.md).

### Full Forensic Pipeline

Phase 9 sends preserved Digital Twin evidence through the same deterministic services as an ordinary investigation:

```text
Evidence → Integrity → Parsing → Normalization → Timeline
→ Deterministic Rules → Findings → Human Claim Review
```

The case page's **Run Deterministic Pipeline** action re-verifies every preserved file, parses only evidence without a prior successful parsing run, reconstructs a new current timeline, and executes the seven-rule detection registry. Each stage reports its own status and a failure prevents later stages from being described as complete. Existing successful normalized events are reused on a rerun; timelines and findings use the existing versioned-run history, with only the newest successful run current. Claims are never generated automatically.

Every derived event retains its `Evidence` foreign key, raw record reference, parser name/version and case. Evidence retains its Phase 8 artifact/run association, enabling `Finding → NormalizedEvent → Evidence → Simulation Run` traceability without querying protected ground truth. Original evidence bytes are read-only during parsing. No Phase 9 component calls AI or consumes scenario identity/expected labels. See [Phase 9 Full Forensic Pipeline](docs/PHASE9_FULL_FORENSIC_PIPELINE.md).

Operational version-1.0 scenarios:

- `SCN-NORMAL-001` — unchanged normal hospital day control.
- `SCN-RANSOMWARE-001` — authentication anomalies, unusual logical connection, file enumeration/modification indicators, security-state and availability indicators. No malware, encryption, file changes or service termination.
- `SCN-EHR-ACCESS-001` — context mismatch, dense reads of `PAT-SYN-*` records and access-window anomaly. No patient or clinical content.
- `SCN-CREDENTIAL-001` — failures, suspicious success, workstation mismatch and out-of-profile access. No password or credential theft.
- `SCN-INSIDER-001` — valid identity, initially normal access, unusual volume and cross-department context without inferring guilt or intent.
- `SCN-NETWORK-001` — scan-like connection records, policy blocks, later allowance and unexpected segment context. No sockets, packets, probes or scanning.
- `SCN-DEVICE-001` — simulated management, configuration/checksum, reconnect and monitoring indicators. No device command or control.
- `SCN-EXFILTRATION-001` — high-volume logical reads, archive and outbound-transfer indicators, and a monitoring alert. No archive or transfer occurs.
- `SCN-AMBIGUOUS-001` — one failure, later success, mild anomaly and collection gap; deliberately insufficient for a conclusion.
- `SCN-CONFLICT-001` — simultaneous login/offline accounts and allowed-session/missing-application accounts; both sources remain unresolved.

Controls are limited to `LOW`/`MEDIUM`/`HIGH` intensity, an incident offset that leaves baseline activity before and time after the incident, and compatible explicit synthetic targets. Even high intensity is capped at 600 in-memory events.

Development commands:

```powershell
.\.venv\Scripts\python.exe -m flask --app run.py list-scenarios
.\.venv\Scripts\python.exe -m flask --app run.py run-scenario --scenario SCN-RANSOMWARE-001 --seed 42 --start 2026-08-01T08:00:00+00:00 --duration-minutes 60 --volume LOW --intensity MEDIUM --show-events
.\.venv\Scripts\python.exe -m flask --app run.py show-scenario-run SIM-YYYY-NNNN
.\.venv\Scripts\python.exe -m flask --app run.py reproduce-scenario-run SIM-YYYY-NNNN
```

This phase creates no formal protected ground truth, evidence files, cases, forensic findings, conclusions or AI predictions.

## Virtual and Optional Edge Hardware

The validated local Edge path uses a virtual generator and authenticated loopback `MF-EDGE/1.0` gateway. An ESP32 sketch can emit the same synthetic cybersecurity-event protocol over USB serial, but no physical board was validated. **Physical Hardware Validation: PENDING.** Hardware is not required, and neither path controls a medical device.

## Continuous synthetic monitoring

The final research build adds authenticated polling from the independent Meridian application, a bounded queue and retention buffer, automatic evidence preservation/normalization, deterministic rules, frozen MFAI-Core v3 inference, transparent incident correlation, an Incident Inbox, and human-confirmed case creation. Real EHR, SIEM, Active Directory, and medical-device gateway connectors remain **NOT CONFIGURED**. See [Continuous Monitoring](docs/CONTINUOUS_MONITORING.md) and the [Final Research Scope Matrix](docs/FINAL_100_PERCENT_RESEARCH_SCOPE_MATRIX.md).

## Research Framework

Administrator/research-authorized users can run deterministic synthetic experiments against independently stored ground truth and inspect raw results for parser accuracy, timeline accuracy, detection precision/recall/F1, claim accuracy, AI grounding, traceability, reproducibility, and local timing. Missing metrics are shown as `Not Yet Measured`; internal results do not establish external validity.

## MFAI-Core v1 Final Research Release

MFAI-Core v1 completed its 16-phase research protocol. Candidate A4 is a locally trained, from-scratch NumPy 40-24-12-7 classifier with 1,375 parameters and no pretrained model, hosted inference API, or external dataset dependency. After the model and evaluation protocol were frozen, the 2,060-record synthetic locked test was evaluated exactly once: accuracy and macro-F1 were `1.0`, and cross-entropy was `0.000074632826`. These are in-distribution synthetic results and do not establish clinical, legal, forensic-proof, or real-hospital validity.

The frozen release is in `self_ai/release/mfai_core_v1/`; final reports are `self_ai/docs/MFAI_FINAL_RESEARCH_EVALUATION_REPORT.md` and `self_ai/docs/MFAI_LOCKED_TEST_EVALUATION_REPORT_V1.md`. The final evaluator must not be rerun and MFAI-Core v1 model development is closed. The current verification record is `1,386 passed, 1 intentional post-access skip` for MFAI-Core and `302 passed` for the MedForensics application.

## Installation on Windows

Run commands from the `MedForensics-AI` directory:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
$medForensicsSecret = & .\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(48))"
(Get-Content .env) -replace '^SECRET_KEY=.*$', "SECRET_KEY=$medForensicsSecret" | Set-Content .env
Remove-Variable medForensicsSecret
.\.venv\Scripts\python.exe -m flask --app run.py db upgrade
.\.venv\Scripts\python.exe -m flask --app run.py create-admin
```

If the development Administrator already exists but its password is unavailable,
reset it through the masked local prompt. This command is intentionally blocked
outside the development environment:

```powershell
.\.venv\Scripts\python.exe -m flask --app run.py reset-admin-password --username admin
```

The supported application entry points are `run.py` for local development and
`serve.py` for a production-like local Waitress process. The root `app.py` and
root `templates/` tree are a preserved legacy prototype and are not the current
authenticated application.

Do not commit `.env`, generated credentials, evidence, reports, backups, packages, or the development database.

## Demo Setup and Startup

Prepare only the synthetic inputs:

```powershell
.\.venv\Scripts\python.exe -m flask --app run.py prepare-final-demo
.\.venv\Scripts\python.exe -m flask --app run.py final-system-check
.\.venv\Scripts\python.exe -m flask --app run.py demo-readiness
```

An explicit development/testing-only reset is available for disposable final-demo Edge preparation. It preserves the Meridian case, evidence/history, users, and every normal case:

```powershell
.\.venv\Scripts\python.exe -m flask --app run.py reset-final-demo --confirm RESET-SYNTHETIC-DEMO
```

Development server:

```powershell
.\.venv\Scripts\python.exe run.py
```

Local production-like Waitress server:

```powershell
.\.venv\Scripts\python.exe serve.py
```

Open [http://127.0.0.1:5077](http://127.0.0.1:5077). Useful routes after sign-in include `/investigation`, `/cases`, `/search`, `/demo` (Administrator), `/research`, `/digital-twin`, `/edge`, `/about`, and `/system-architecture`.

## Running Tests

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
```

Automated tests use isolated temporary databases and storage directories. They require neither external network access nor physical hardware, and AI integration tests use a deterministic fake provider.

## Project Layout

```text
MedForensics-AI/
|-- app/
|   |-- investigation/            Phase 16 workflow, lineage, packages, demo, diagnostics
|   |-- cases/ evidence/ events/ timeline/ detection/ claims/ reports/
|   |-- ai_assistant/ auth/ admin/ security/ backup/
|   |-- digital_twin/ edge/ research/
|   |-- templates/ static/
|   `-- models.py config.py version.py
|-- migrations/versions/          Reviewed Alembic history
|-- sample_data/meridian_v1/      Seven fictional evidence sources
|-- hardware/                     Optional synthetic ESP32 sketch
|-- tools/                        Local virtual/serial Edge utilities
|-- tests/                        Isolated automated regression and integration tests
|-- docs/                         Specifications, operations, validation, and presentation guides
|-- uploads/ generated_reports/ backups/ investigation_packages/  Ignored runtime data
|-- run.py serve.py
`-- requirements.txt requirements-dev.txt
```

## Documentation

- [Phase 16 Integration](docs/PHASE16_INTEGRATION.md)
- [Final Demo Guide](docs/FINAL_DEMO_GUIDE.md)
- [HOD Technical Q&A](docs/HOD_QA.md)
- [Final Architecture](docs/FINAL_ARCHITECTURE.md)
- [Known Limitations](docs/LIMITATIONS.md)
- [Development Freeze](docs/DEVELOPMENT_FREEZE.md)
- [Security Guide](docs/SECURITY.md), [Threat Model](docs/THREAT_MODEL.md), and [Deployment Guide](docs/DEPLOYMENT.md)
- [Digital Twin Architecture](docs/DIGITAL_TWIN_ARCHITECTURE.md) and [Edge Lab Guide](docs/HARDWARE_EDGE_LAB.md)
- [Meridian Digital Twin Final Architecture](docs/MERIDIAN_DIGITAL_TWIN_FINAL_ARCHITECTURE.md)
- [Research Experiments](docs/RESEARCH_EXPERIMENTS.md) and [Research Evaluation Guide](docs/RESEARCH_EVALUATION_GUIDE.md)
- [Phase 5 Results](docs/FINAL_PHASE5_RESULTS.md), [MFAI v3 Explanation](docs/FINAL_MFAI_V3_EXPLANATION.md), [Professor Demo](docs/FINAL_PROFESSOR_DEMO.md), and [Final Operation Guide](docs/FINAL_OPERATION_GUIDE.md)

## MFAI-Core v3 final research model

The configured research/demo model is MFAI-Core v3, a local 41-input, seven-class NumPy neural network trained from scratch on synthetic Dataset v3.0.0. Set `MFAI_ENABLED=true` and `MFAI_MODEL_VERSION=v3`; the verified release is `self_ai/release/mfai_core_v3`. Historical v1 remains available for research compatibility, while v2 remains a research artifact and is never selected silently.

v3 analysis is persistent and separate from deterministic findings/external-tool results. Each run records case/event/evidence scope, frozen artifact hashes, causal context, scores, calibrated confidence, explanation, operator, review and reanalysis lineage. LOCKED_TEST was evaluated exactly once after freeze (access/evaluation 1/1; post-test tuning NONE). See the final model card for actual metrics and the material normal false-positive limitation.

## Known Limitations and Future Scope

The release candidate is synthetic-only, local, single-instance, and SQLite-backed. Generic parsers, incomplete timestamps, deterministic rules, and AI can be wrong. No physical ESP32, real hospital, patient, clinical workflow, clinical device, legal process, or regulatory environment has been validated.

After comprehensive final validation—not as Phase 17—future proposals may include independent datasets/reviewers, formal privacy/security/accessibility assessment, controlled capacity testing, stronger identity/deployment infrastructure, and organization-approved log adapters. These are not implemented or authorized.

## Disclaimer

MedForensics AI is for controlled academic demonstration and synthetic cybersecurity research. It does not provide medical diagnosis, treatment guidance, legal findings, automatic attribution, regulatory compliance, or authorization to process real healthcare data. Human investigators remain responsible for evidence handling, interpretation, and decisions.
