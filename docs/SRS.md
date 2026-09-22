# Software Requirements Specification

## Phase 16 Integration Requirements Status

- The authenticated Command Center shall aggregate only records authorized for the current user and shall label engine state from configuration or stored state.
- Case workflow, readiness, health, and alerts shall be deterministic projections of actual case records and shall not be user-set or AI-derived.
- Lineage and traceability shall resolve actual same-case Evidence, Event, Timeline, Finding, Claim, Verification, AI, Report, Digital Twin, Edge, and Telemetry relationships; missing or cross-case links shall be warned/rejected and never fabricated.
- Bulk parsing and every other state change shall retain authentication, case authorization, POST/CSRF, validation, and audit requirements and shall preserve original evidence bytes.
- The Demonstration Center and preparation/reset commands shall be restricted to their documented roles/environments, operate only on clearly identified synthetic state, and shall not run or fake investigation conclusions.
- Investigation Packages shall contain only explicitly selected generated metadata/results, use atomic references, exclude original evidence by default, prevent unsafe ZIP names/content, and retain artifact/source/final-package hashes.
- Archived cases shall remain readable and preserved but reject normal mutations until an audited authorized restore.
- Global search shall match controlled record references only within the current user's case scope and shall not expose raw evidence content.
- Release diagnostics shall disclose safe status only and shall not expose secrets, credentials, tokens, or full internal storage paths.
- Phase 16 shall preserve the established synthetic-only, single-instance, human-reviewed, no-clinical/no-legal-decision constraints.

**Status:** Implemented for release candidate `1.1.0-rc1`; see `PHASE16_INTEGRATION.md`, `FINAL_ARCHITECTURE.md`, and `PHASE16_FINAL_REPORT.md`.

## Phase 15 Edge-Lab Requirements Status

- The system shall remain fully usable with no physical edge hardware.
- Only Administrators shall provision, rotate, revoke, enable, or disable synthetic edge identities; high-entropy tokens shall be shown once and stored only as digests.
- The machine endpoint shall accept only loopback JSON by default, require a valid enabled-device bearer token, enforce bounded payload/schema/rate limits, and derive case/device/session/time provenance server-side.
- Edge telemetry shall use `MF-EDGE/1.0`, allow only cybersecurity/operational event types, and reject prohibited patient/clinical keys without recording their values.
- Duplicate and backward sequence values shall be rejected; gaps shall be retained with warnings; device uptime shall remain distinguishable from trusted Gateway UTC.
- Accepted telemetry shall reuse the Phase 14 telemetry and evidence-batch layer and the existing evidence, SHA-256, parser, normalized-event, timeline, detection, audit, RBAC, and report engines.
- The local Edge Agent shall support deterministic virtual input and an explicitly selected optional USB serial port; it shall not scan ports or send commands to a device.
- Edge monitoring shall provide no configuration write, reboot, firmware upload, code execution, network scanning, URL fetch, clinical action, or remote-control facility.
- Reports and UI shall label synthetic edge evidence and distinguish `Virtual Edge Validation: PASSED` from `Physical Hardware Validation: PENDING`.

## Phase 13 Research Requirements

- The system shall generate deterministic fictional evidence for seven registered scenarios and store independent ground truth before predictions.
- The system shall isolate research cases from ordinary case dashboards by default.
- The system shall calculate only metrics backed by executed runs and represent zero-denominator metrics as undefined.
- The system shall retain failed runs, source-level errors, raw metrics, versions, seeds, and research-artifact SHA-256 hashes.
- The system shall support simulated-time replay without wall-clock delays or external-system interaction.
- Only Administrators shall execute or mutate experiments; Reviewers and Auditors may read research results; ordinary Investigators are denied unless a future explicit permission is designed.
- Automated research shall not require internet access or a real/paid AI provider.
- The research framework shall not claim clinical, regulatory, or real-hospital validation.

> **v1.0 status (2026-08-12):** The complete case, evidence, parsing, timeline, explainable detection, optional grounded AI, deterministic claim-verification, versioned reporting, authentication/authorization, audit, backup, dashboard, and readiness workflow is implemented for the controlled synthetic-data single-instance scope. Older per-phase wording below is retained as requirements history; `LIMITATIONS.md` and `FINAL_VALIDATION_REPORT.md` define the final boundary.

## 1. Purpose and Scope

This document defines the requirements baseline for MedForensics AI, an AI-assisted healthcare digital forensic investigation platform. It states what the planned system must support without prescribing implementation details.

## 2. Functional Requirements

### FR-01: User Access

The system shall permit only authorized users to access functions and investigation data appropriate to their assigned role.

**Phase 11 implementation status:** Implemented with administrator-issued accounts, secure password hashes, lockout and throttling, idle-session expiration, Administrator/Investigator/Reviewer/Auditor roles, Owner/Contributor/Reviewer/Viewer case assignments, query scoping, and indirect-object authorization. No public registration route exists.

### FR-02: Case Management

The system shall allow authorized users to create, view, update, organize, and track investigation cases.

**Phase 3/11 implementation status:** Case management retains the Phase 3 lifecycle and is now protected by Phase 11 authentication, application roles, case assignments, query scoping, backend write checks, and safe cross-case denial.

### FR-03: Evidence Intake

The system shall allow authorized users to submit supported evidence files to a selected case and record source and descriptive metadata.

**Phase 4 implementation status:** Implemented for controlled local development with synthetic `.csv`, `.json`, `.txt`, and `.log` files up to 10 MB. Files receive case-scoped UUID storage names, database metadata, automatic evidence numbers, SHA-256 hashes, and upload audit entries. Server-side validation rejects unsupported, empty, oversized, binary, non-UTF-8, MIME-incompatible, and path-bearing submissions.

### FR-04: Evidence Integrity and Traceability

The system shall preserve a traceable relationship between submitted evidence, parsed records, analysis results, claims, timelines, and reports. It shall record integrity information required to identify later changes to evidence.

**Phase 4 implementation status:** Evidence-to-case traceability, original hash retention, unchanged/mismatch/missing verification, safe downloads, metadata audit actions, and retained deletion records are implemented. Traceability to parsed records, AI results, claims, timelines, and reports remains deferred.

### FR-05: Evidence Parsing

The system shall parse supported evidence formats and produce structured records while retaining references to their source evidence.

**Phase 5 implementation status:** Implemented for synthetic UTF-8 CSV, JSON, TXT, and LOG evidence. Each successful run produces searchable normalized events with an evidence and case link, source-record reference, parser identity/version, timestamp, category, severity, and confidence. Parsing verifies the stored file hash first, records warnings and errors, retains run history, and preserves the last successful event set if re-parsing fails.

### FR-06: Evidence Search and Review

The system shall allow authorized users to search, filter, and review evidence records within an investigation.

**Phase 4 implementation status:** Implemented for evidence number, filename, source-system search and evidence-type/integrity filtering. Raw file contents are deliberately not displayed or parsed.

**Phase 5 implementation status:** Normalized events can be browsed per evidence or case and searched by description, actor, username, IP address, hostname, device, source system, or event number. Category, severity, source, evidence, and timestamp-order filters are available. Raw evidence content remains protected from direct rendering.

### FR-07: AI-Assisted Analysis

The system shall assist investigators in identifying potentially relevant events, patterns, and relationships. AI-produced results shall be presented as reviewable assistance rather than final determinations.

**Phase 7 implementation status:** A non-AI deterministic precursor is implemented: seven versioned rules create explainable forensic findings linked to supporting normalized events and evidence, with explicit thresholds, confidence basis, run history, investigator decisions, and CSV export. Findings are investigative leads, not proof or attribution. Generative AI remains unimplemented.

### FR-08: Timeline Construction

The system shall construct a chronological view from timestamped evidence and retain links from timeline entries to source records.

**Phase 6 implementation status:** Implemented for stored normalized events in the controlled synthetic-data prototype. Each reconstruction creates a durable run and one source-linked entry per event, orders valid timestamps deterministically with event-ID tie-breaking, separates missing timestamps without invention, retains history, exposes warnings, supports transparent grouping and related-event reasons, and permits manual bookmarks, importance, notes, filtering, and case-scoped CSV export. Timeline organization does not claim intent, responsibility, or attack detection.

### FR-09: Claim Management and Verification

The system shall allow investigators to record investigative claims and assess each claim against available supporting, conflicting, or insufficient evidence.

**Phase 9 implementation status:** Implemented for synthetic local development. Investigators can create and edit atomic claims, run deterministic same-case verification, inspect extracted elements and exact record links, review published score components and thresholds, add validated manual links, retain run history, detect stale results, record separate human decisions, and export case-scoped CSV. Missing evidence is not contradiction, and verification does not modify forensic source records.

### FR-10: Human Review

The system shall allow authorized investigators or reviewers to accept, reject, annotate, and approve relevant analysis and claim-verification results.

**Phase 9 implementation status:** Claim-verification review stores reviewer, decision, note, time, and human conclusion separately. It never overwrites the deterministic system result or scores. Authenticated authorization remains future work.

### FR-11: Report Generation

The system shall generate a professional investigation report from approved case information, findings, timelines, claims, and evidence references.

### FR-12: Dashboard

The system shall present authorized users with case-level summaries of evidence processing, analysis, timeline, claim-verification, and report status.

### FR-13: Auditability

The system shall record security- and investigation-relevant user actions needed to review how case information and findings were produced or changed.

**Phase 11 implementation status:** Security events receive durable references and bounded actor, outcome, case, target, request, and safe-detail context. Authentication, authorization denials, administration, assignments, forensic mutations/downloads, backups, CSRF failures, and throttling are recorded. Audit pages are read-only and CSV output neutralizes formula prefixes.

## 3. Non-Functional Requirements

### NFR-01: Security

The system shall protect investigation data from unauthorized access, alteration, and disclosure through appropriate access controls and secure handling practices.

### NFR-02: Privacy

The system shall support privacy-conscious handling of healthcare-related evidence and minimize unnecessary exposure of sensitive information.

### NFR-03: Evidence Integrity

The system shall preserve the integrity and provenance of ingested evidence and derived records throughout the investigation workflow.

### NFR-04: Reliability

The system shall handle supported workflows consistently and shall report processing failures without silently discarding evidence or results.

### NFR-05: Performance

The system shall provide responsive case navigation and evidence review under the data-volume targets established during technical design and testing.

### NFR-06: Scalability

The architecture shall allow capacity to be increased as case counts and evidence volumes grow, subject to deployment constraints.

### NFR-07: Usability

The system shall present investigation workflows, evidence references, AI assistance, and review states clearly to professional users.

### NFR-08: Explainability and Traceability

AI-assisted observations and claim-verification results shall identify the evidence used and communicate uncertainty or insufficient support where applicable.

### NFR-09: Maintainability

The system shall be organized so that components, requirements, tests, and documentation can be maintained throughout the project lifecycle.

### NFR-10: Compatibility

The system shall define and validate supported evidence formats and deployment environments before production release.

### NFR-11: Compliance Readiness

The system shall support the documentation, access control, audit, retention, and review capabilities needed for the applicable organizational and legal requirements identified before deployment.

## 4. User Roles

| Role | Primary Responsibilities |
|---|---|
| Investigator | Manages assigned cases, submits and reviews evidence, develops timelines and claims, and reviews AI-assisted results. |
| Reviewer | Reviews assigned case work and approved finding/claim review actions without general mutation authority. |
| Administrator | Manages authorized users, roles, system configuration, and operational controls without changing investigative conclusions. |
| Auditor | Reviews security audit history and assigned case records without investigative write authority. |

## 5. Inputs

- Authorized user and role information
- Case identifiers, descriptions, status, and investigation metadata
- Supported digital evidence files
- Evidence-source and collection metadata
- Investigator search terms, filters, annotations, and claims
- Reviewer decisions and approvals
- Report scope and approved case content

Exact evidence formats and required metadata will be established during evidence-ingestion design and acceptance planning.

## 6. Outputs

- Case and workflow status records
- Evidence inventories and processing status
- Structured, searchable evidence records
- AI-assisted observations linked to relevant evidence
- Timestamp-ordered investigation timelines
- Claim-verification results and evidence links
- Review decisions, annotations, and audit records
- Approved professional investigation reports

## 7. Constraints

- The platform shall be used only for authorized investigations.
- AI assistance shall not replace investigator judgment or required review and approval.
- Findings shall remain traceable to available evidence; unsupported conclusions shall not be represented as verified facts.
- Healthcare-related evidence may contain sensitive information and must be handled according to applicable organizational, legal, privacy, and retention requirements.
- The quality of parsing, analysis, timelines, and verification depends on evidence completeness, accuracy, timestamp quality, and supported formats.
- Phase 6 timeline labels, groups, and related-event links are deterministic organizational aids. They are not attack conclusions, and ambiguous or missing time information is never silently promoted to confirmed time.
- Production deployment shall not proceed until security, privacy, performance, evidence-handling, and acceptance requirements are validated.
- MedForensics AI is a forensic investigation platform, not a clinical diagnosis or patient-care decision system.
- Phase 11 provides tested application authentication and role/case authorization but is not an organizational compliance certification or identity-governance substitute.
- Case deletion is permanent in the current prototype and requires a CSRF-protected confirmation POST; retention and legal-hold controls must be defined before production use.
- Phase 5 parsing is limited to synthetic UTF-8 `.csv`, `.json`, `.txt`, and `.log` evidence. Generic field inference can be incomplete when source schemas are undocumented; confidence communicates mapping completeness, not factual truth.
- Evidence deletion removes the stored file and metadata after confirmation while retaining a limited deletion audit row; production retention, chain-of-custody approval, legal hold, and full database/evidence/report recovery policy remain organizational requirements.
## Phase 8 Requirements Status

The system supports optional case briefs, timeline narratives, evidence-gap reviews, suggested investigation questions, bounded case questions, and finding explanations. It must redact common sensitive values, limit transmitted records, require structured output, validate every cited reference against the same case, preserve run history and provider metadata, flag stale results, and remain fully usable when AI is disabled or unavailable. AI output is assistance, not original evidence or verified fact.

## Phase 10 Requirements Status

The system supports six configurable report types and thirteen optional sections, with at least one section required. A successful generation creates case-scoped HTML, PDF, JSON, and evidence-manifest artifacts; stores output hashes and counts; preserves each version; and records included sections and source references. PDF integrity can be rechecked without replacing its original hash. Deterministic source snapshots make reports visibly stale after relevant records or configuration change. The report context excludes raw evidence bytes, storage paths, environment secrets, incomplete runs, ungrounded AI output, and unrelated cases. AI statements and investigator decisions remain labelled separately from deterministic findings and system claim results.

## Phase 11 Requirements Status

Authentication shall use no public registration, store no plaintext credentials, reject unsafe passwords, lock repeated failures, throttle login, and invalidate sessions after security-relevant account changes. Authorization shall combine application role and active case assignment, scope list queries, and apply to indirect object identifiers and file downloads. The final active Administrator and final active case Owner shall be preserved. All state-changing web requests shall be CSRF protected.

Production configuration shall fail closed on missing or weak secrets, debug use, disabled CSRF, inconsistent HTTPS/HSTS settings, and incomplete enabled-AI configuration. Security responses shall include CSP, MIME, frame, referrer, permissions, and cache controls. Security audit details shall exclude credentials, session data, unrestricted form bodies, raw evidence, and physical paths.

SQLite backups shall use a consistent online backup operation, durable `BK-YYYY-NNNN` references, SHA-256 manifests, bounded paths, and independent verification. Restore shall remain an offline authorized procedure. This backup does not replace the required evidence/report filesystem and off-host retention plan.
