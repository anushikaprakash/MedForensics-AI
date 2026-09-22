# Project Specification

## Phase 16 Final Integrated Release-Candidate Scope

MedForensics AI `1.1.0-rc1` unifies the completed case, evidence, parsing, timeline, detection, optional grounded AI, claim-verification, reporting, security, synthetic research, Digital Twin, and Edge modules. The final integration adds an authorization-scoped Investigation Command Center; record-derived case workflow/readiness/health; evidence lineage and traceability checks; controlled demo preparation; metadata/results-only investigation packages; read-only case archival; safe reference search; in-application state alerts; release diagnostics; and final presentation/architecture documentation.

The expected output is a reproducible, source-linked synthetic investigation from evidence to report/package, with explicit warnings for missing, stale, inconsistent, or unmeasured state. Phase 16 does not authorize real hospital data, patient data, clinical-device control, public deployment, offensive capability, or claims of legal, clinical, privacy-regulatory, or real-world validation. All sixteen planned development phases and the local Administrator/readiness gate are complete. The next activity is comprehensive final validation and defect remediation, not Phase 17.

## Phase 15 Optional Edge-Lab Scope

MedForensics AI now supports an optional local, synthetic IoMT-security telemetry source. A deterministic virtual device is the complete software-validation path. An optional ESP32 sketch can later emit the same `MF-EDGE/1.0` NDJSON over USB serial, but no physical board was connected during implementation. The local gateway maps each administrator-provisioned source to a synthetic case and reuses the Phase 14 telemetry, evidence, SHA-256, parser, normalized-event, timeline, detection, audit, RBAC, and report chain. This is monitoring/forensics only: no real medical-device protocol, patient/clinical data, hospital connection, attack, scanning, command, firmware, or control feature is included.

## Phase 13 Evaluation Scope

MedForensics AI v1.0 now includes a controlled synthetic forensic research laboratory. Its objective is to measure the existing platform against deterministic, independently declared ground truth and to expose raw results, failures, provenance, timing, and reproducibility metadata. The target users are administrators conducting academic evaluation and reviewers/auditors reading results. This is synthetic software evaluation only; it does not add or imply real-hospital, patient, medical-device, clinical, legal, or regulatory validation.

> **Release status:** MedForensics AI v1.0.0 is complete for controlled synthetic-data academic demonstration and research experimentation as of 2026-08-12. It is not a clinical/legal decision system or a formal compliance certification.

## Project Title

**MedForensics AI — AI-Assisted Healthcare Digital Forensic Investigation Platform**

## Problem Statement

Healthcare digital forensic investigations may require investigators to examine evidence distributed across different systems, formats, and time periods. Manually organizing this evidence, correlating related events, reconstructing timelines, checking whether investigative claims are supported, and preparing consistent reports can be slow and error-prone. Investigators need a professional workspace that supports these activities while preserving evidence traceability and human oversight.

## Project Objective

The objective of MedForensics AI is to provide an integrated platform for authorized healthcare digital forensic investigations. The platform will help investigators create cases, ingest and organize evidence, analyze relevant activity with AI assistance, reconstruct event timelines, verify claims against source evidence, and generate reviewable professional reports.

## Target Users

- Healthcare digital forensic investigators
- Healthcare cybersecurity incident-response analysts
- Authorized compliance and audit personnel supporting investigations
- Case reviewers and investigation supervisors
- Authorized report recipients who require approved investigation findings

## Features

- Investigation case creation, organization, and status tracking
- Evidence upload, cataloguing, and source identification
- Parsing and normalization of supported evidence formats
- Searchable evidence records with source traceability
- AI-assisted analysis of evidence and event relationships
- Chronological timeline construction from parsed events
- Investigative claim recording and evidence-based verification
- Review and approval of findings by authorized users
- Professional report generation based on approved case content
- Dashboard summaries for investigation progress and findings
- Administrator-managed authentication and role-based access control
- Case ownership, contribution, review, and view-only assignments
- Security audit review, verified database backup, and deployment preflight controls

## Expected Output

- Structured case records
- Evidence inventories and parsed evidence records
- Traceable AI-assisted observations for investigator review
- Chronological investigation timelines
- Claim-verification results linked to supporting or conflicting evidence
- Professional investigation reports containing approved findings and evidence references

## Current Synthetic Evidence Formats

The current prototype accepts and deterministically parses non-empty UTF-8 synthetic `.csv`, `.json`, `.txt`, and `.log` evidence up to 10 MB. CSV expects a header row; JSON may be an array, a single object, or an object containing an `events` array; TXT and LOG are parsed line by line, with LOG also recognizing generic key-value and pipe-delimited fields. Every normalized event retains its case, evidence, source-record reference, and parser identity. These generic parsers do not perform clinical interpretation, cross-source correlation, timeline reconstruction, or AI analysis.

## Deterministic Timeline Reconstruction

Phase 6 reconstructs case timelines exclusively from stored normalized events. Timestamped events are ordered earliest-first with stable event-ID tie-breaking; missing timestamps remain in an Unresolved Time section. Explicit no-timezone and estimated states remain visibly qualified. Every entry links to its normalized event and evidence, while reconstruction runs preserve history. Transparent category grouping, five-minute related-event comparisons, manual investigator notes, bookmarks, importance, and CSV export support review without making attack, intent, or responsibility claims.

## Future Scope

Phase 7 forensic findings are deterministic investigative leads derived from recorded normalized events. They do not independently prove intent, identity, responsibility, attribution, patient impact, or that an attack occurred. Every finding preserves supporting-event and evidence traceability and remains subject to investigator review.

Potential future scope will be evaluated after the planned core application is complete and validated. Candidates include additional evidence-source connectors, expanded healthcare-system format support, advanced correlation models, configurable reporting templates, interoperability with approved investigation tools, and deployment options for different healthcare environments. Each addition will require separate requirements, privacy, security, and governance review.
## Phase 8 Delivered Scope

MedForensics AI now includes an optional grounded investigation assistant for six approved analytical tasks. Results are reviewable, source-linked, privacy-redacted, schema-validated, historically retained, and visibly separated from original evidence. The feature does not perform claim verification, attribution, clinical diagnosis, or autonomous investigative decisions.
## Phase 9 Delivered Scope

Phase 9 verifies atomic investigative claims only against existing same-case forensic records. The result is an evidence-grounded investigative assessment with transparent scores, record links, gaps, limitations, history, snapshots, manual investigator context, and separate human review. `Supported` means the available records meet the published deterministic threshold; it does not mean legal proof, medical proof, identity confirmation, guilt, intent, causation, or final attribution.

## Phase 10 Delivered Scope

Phase 10 generates professional, versioned report packages from existing same-case records without changing those records. Six report types may include a configurable executive summary, case overview, evidence inventory, chain of custody, event summary, timeline, findings, claim verification, investigator notes, separately labelled AI assistance, evidence gaps, recommendations, methodology, limitations, and appendices. Every run retains its configuration, source snapshot, section inventory, record references, artifact hashes, integrity result, and history. Reports remain derived investigative work products requiring qualified review.

## Phase 11 Delivered Scope

Phase 11 protects the complete implemented workflow with administrator-issued accounts, application roles, case assignments, centralized direct/indirect record authorization, session/CSRF/browser safeguards, append-only security audit records, controlled file downloads, verified SQLite backups, production configuration validation, and deployment/incident runbooks. These controls do not modify original evidence or prior derived forensic records and do not constitute compliance certification, legal hold, report signature, or high-availability infrastructure.
