# High-Level System Architecture

## Phase 16 Unified Integration Layer

Phase 16 adds `app/investigation` as an orchestration and read-model layer over existing engines. It does not duplicate evidence, parser, timeline, detection, AI, claim, report, Digital Twin, Edge, research, authentication, authorization, audit, or backup services.

```text
Command Center / Case Workflow / Health / Search
                         |
                         v
Existing case-scoped service and persistence layer
                         |
     +-------------------+-------------------+
     |                                       |
Lineage + Traceability             Report + Package Projection
     |                                       |
Actual foreign-key/reference links     Explicit generated artifacts + hashes

Security hooks surround all routes: authentication, role/case authorization,
CSRF for mutations, archived-case read-only enforcement, audit, safe downloads.
```

Investigation Packages add only atomic sequence/history metadata; original evidence is excluded. Archive uses a separate lifecycle flag so existing case-status logic remains stable. The complete architecture and trust boundary are in `FINAL_ARCHITECTURE.md`.

## Phase 13 Research Boundary

The optional `app/research` module wraps, but does not replace, the v1 pipeline. Deterministic synthetic scenarios produce separate evidence and ground-truth artifacts. Marked research cases call the existing evidence, parser, timeline, detection, AI, claim, and report services. A benchmark layer compares predictions, stores run-level metrics/errors, and produces research-only exports/reports. Normal case scopes exclude `is_research_case` records by default. Research execution is Administrator-only; Reviewer/Auditor access is read-only. This framework has not been validated with a real hospital or clinical dataset.

> **v1.0 note:** This architecture is implemented as a single Flask/Waitress instance with SQLite and controlled local evidence/report/backup storage. See `ARCHITECTURE_SUMMARY.md` for the final concise component and trust-boundary view.

## 1. Architecture Overview

MedForensics AI is organized as a sequence of investigation capabilities. Evidence enters through controlled evidence sources, is parsed into structured and traceable records, and is stored for analysis and review. The AI Analysis Engine and Timeline Engine produce investigator-facing assistance from those records. Claim Verification evaluates recorded claims against available evidence. The Report Generator prepares approved information for reporting, while the Dashboard provides a unified view of the case workflow.

```text
Evidence Sources
       |
       v
Evidence Parser ---------> Evidence Database
                                 |
                 +---------------+---------------+
                 |                               |
                 v                               v
        AI Analysis Engine               Timeline Engine
                 |                               |
                 +---------------+---------------+
                                 |
                                 v
                       Claim Verification
                                 |
                                 v
                        Report Generator

Dashboard: authorized presentation and review across the case workflow
```

All derived records and outputs should retain references to their originating evidence. Human review and authorization apply across analysis, verification, and reporting.

## 2. Case Management and Application Database

Phase 3 introduces the operational case-management layer that precedes evidence intake. A Flask cases blueprint handles the case lifecycle, while server-validated forms and CSRF protection guard state-changing requests. Flask-SQLAlchemy maps case records to SQLite, and Flask-Migrate manages reviewed Alembic schema revisions.

Each case stores its generated case number, title, synthetic healthcare organization name, incident type, description, workflow status, priority, optional investigator name, and creation/update timestamps. A separate yearly sequence table issues case numbers atomically and retains its counter when a case is deleted, preventing row-count-based reuse.

The default development database is `instance/medforensics.db`; `DATABASE_URL` can override the connection for controlled environments and isolated tests. Database access uses SQLAlchemy expressions rather than concatenated SQL, except for the parameterized atomic SQLite sequence statement. Test runs use temporary databases and do not modify development records.

## 3. Evidence Sources

Evidence Sources represent the healthcare-related digital artifacts submitted to an investigation. The source layer captures the submitted artifact together with collection context, ownership, case association, descriptive metadata, timestamps when available, and integrity information. Only explicitly supported and authorized sources enter the investigation workflow.

### Phase 4 Evidence Storage and Integrity Flow

Phase 4 accepts only validated UTF-8 `.csv`, `.json`, `.txt`, and `.log` files up to 10 MB. Validation checks the submitted path shape, sanitized name, extension, compatible MIME type, size, non-empty content, and absence of binary null bytes. The application never executes or renders uploaded content.

```text
Case-scoped upload
       |
       v
Server-side validation ---- rejected input ----> no file or database record
       |
       v
UUID filename in uploads/cases/<case_id>/
       |
       +----> SHA-256 from stored bytes
       |
       v
Evidence metadata + upload audit record
       |
       +----> attachment download + audit
       +----> hash verification + audit
       +----> metadata-only update + audit
       `----> controlled deletion + retained deletion audit
```

The evidence record retains the original display filename, secure storage name, size, MIME type, recorded SHA-256, investigator metadata, and integrity state. Verification never overwrites the recorded hash. Evidence audit logs use `ON DELETE SET NULL`, allowing a safe deletion record to remain after the evidence row and stored file are removed. SQLite foreign-key enforcement is enabled on every connection. Case deletion is blocked while related evidence exists.

## 4. Evidence Parser

The Evidence Parser identifies supported formats, validates inputs, extracts relevant records, normalizes common fields, and records parsing outcomes. It preserves source references so investigators can move from a structured record back to the evidence from which it was derived. Unsupported or failed inputs are reported for review rather than silently ignored.

### Phase 5 Parsing and Normalization Flow

```text
Stored Evidence -> Existence + SHA-256 verification -> Format Parser
                                                     |
                                                     v
                                         Deterministic normalization
                                                     |
                         +---------------------------+------------------+
                         |                                              |
                         v                                              v
              NormalizedEvent records                         ParsingRun history
              (case/evidence/source ref)                 (counts/warnings/errors)
```

CSV, JSON, TXT, and LOG parsers share one parser contract and normalization layer. Timestamp conversion accepts ISO-8601 values and Unix timestamps; offset-aware values are stored in UTC, clearly supported naive values are retained with a warning, and ambiguous dates remain unset. Severity and category mappings are rule-based. Confidence reflects how completely known fields were mapped, not whether the underlying statement is true.

Before every run, the service verifies the stored bytes against the immutable upload hash. A successful re-run atomically replaces that evidence's normalized events. A failed re-run records the failure while retaining the last successful event set. Parsing actions are appended to the evidence audit trail.

## 5. Evidence Database

The Evidence Database stores cases, case assignments, evidence inventories and integrity metadata, normalized events, provenance links, run histories, timelines, findings, AI-assistance records, claims, review decisions, report metadata, security audit events, and numbering sequences. It acts as the traceable system of record for the investigation workflow.

## 6. AI Analysis Engine

The AI Analysis Engine examines authorized structured evidence to assist with identifying potentially relevant events, patterns, and relationships. Its output includes evidence references and appropriate expressions of uncertainty. Results remain suggestions until reviewed by an authorized investigator and are not treated as autonomous conclusions.

## 7. Timeline Engine

The Timeline Engine orders and correlates timestamped records into a case timeline. It preserves the originating time values and source references, accounts for known timestamp context, and exposes uncertainty or conflicts for investigator review.

### Phase 6 Reconstruction Flow

```text
Case NormalizedEvents
        |
        v
Timestamp classification -> deterministic ordering -> transparent grouping
        |                            |                         |
        +----------------------------+-------------------------+
                                     v
                              TimelineRun (history)
                                     |
                                     v
                     TimelineEntry -> NormalizedEvent -> Evidence
```

Each build creates a new numbered `TimelineRun`; the newest successful run becomes current while earlier runs remain reviewable. A failed build records a safe failure summary and leaves the preceding current run unchanged. `TimelineEntry` stores only reconstruction metadata—sequence, display-time status, short label, organizational group, related-event explanation, and manual investigator annotations—while source event data remains linked rather than duplicated.

Valid timestamps sort ascending with normalized-event ID as a stable tie-breaker. Missing timestamps have no substituted value and appear separately. Explicit no-timezone and estimated statuses remain qualified. Related-event explanations use matching username, IP address, hostname, device ID, or source system within a five-minute window where timestamps permit; this is organization, not attack detection.

## 8. Claim Verification

Claim Verification compares investigator-recorded or reviewed claims with available evidence. It classifies the relationship as supported, conflicting, or insufficient according to defined verification rules and records the evidence used. Verification results remain reviewable and do not substitute for professional judgment.

## 9. Report Generator

The Report Generator composes approved case information, evidence summaries, timelines, findings, claims, verification results, limitations, and references into a professional investigation report. Draft and approved states remain distinguishable, and generated content is limited to authorized, reviewed case material.

## 10. Dashboard

The Dashboard provides authorized users with role-appropriate views of cases, evidence-processing status, analysis results, timelines, claims, review status, and reports. It is a presentation and workflow layer; it does not replace the underlying evidence, provenance, or approval records.

## 11. Cross-Cutting Architecture Principles

- Authorization and case isolation across all components
- Evidence integrity and end-to-end provenance
- Human review of AI-assisted results
- Auditability of investigation-relevant actions
- Clear handling of uncertainty, parsing failures, and unsupported claims
- Privacy-conscious processing of healthcare-related information

This document intentionally defines only the high-level architecture. Technology choices, deployment topology, interfaces, database schemas, and implementation code will be specified in later phases.

## Phase 7 Deterministic Detection Layer

`NormalizedEvents -> Versioned Rule Registry -> DetectionRun -> ForensicFinding -> FindingEventLink -> NormalizedEvent -> Evidence`

Seven rules execute without AI and without database writes from rule code. The service validates supporting events, prevents duplicate rule/event fingerprints within a run, stores thresholds and confidence basis, and retains previous successful runs after failure. Investigator decisions remain separate from evidence and rule results.
## Phase 8 Grounded AI Assistance Layer

`Case records + Evidence metadata + Normalized events + Timeline entries + Findings -> Bounded context builder -> Privacy redaction -> Versioned task prompt -> AIProvider -> Structured schema validation -> Case-scoped reference grounding -> Immutable AI run, insight, and reference records`

The production adapter uses the OpenAI Responses API only when explicitly enabled with an API key and model. An offline fake adapter supports deterministic tests. Context excludes stored file paths and raw evidence bytes; output is rejected when it cites a source outside the transmitted case context. Snapshot hashes identify stale results after relevant source records change.
## Phase 9 Evidence-Grounded Claim Verification

```text
Atomic Claim -> Deterministic Element Extraction -> Same-Case Candidate Retrieval
      -> Deterministic Matching -> Score Components -> System Classification
      -> VerificationRun + Source Links + Snapshot Hash
      -> Separate Investigator Review / Optional Grounded AI Explanation
```

Extraction uses regular expressions, controlled dictionaries, and exact identifiers from the selected case. Matching reads but never changes evidence, normalized events, timeline entries, or findings. The scorer publishes support, contradiction, completeness, temporal, identity, and distinct-source components separately from overall verification confidence. Missing records form evidence gaps rather than contradictions.

Each run retains its original system result and linked records. A deterministic SHA-256 snapshot covers the claim, extracted elements, evidence integrity metadata, normalized events, timeline entries, findings, and manual links. A comparison with current records marks historical runs stale without replacing them. Manual links are type-checked and same-case validated. Human review and optional Phase 8 AI explanations remain separate derived content.

## Phase 10 Evidence-Traceable Report Generation

```text
Case-scoped records -> Safe context builder -> Deterministic source snapshot
       -> Section builders -> HTML / ReportLab PDF / report JSON / evidence manifest
       -> Artifact hashes + section inventory + record reference links
       -> Immutable report version -> integrity verification / stale comparison
```

The reporting layer reads only existing same-case records and never writes to evidence, normalized events, timeline entries, findings, claim-verification runs, investigator reviews, or AI-analysis runs. Its context builder selects the latest successful derived records, excludes file-system paths and raw bytes, and admits only validated grounded AI content. A report configuration controls metadata and section inclusion. Generation occurs in a temporary case directory; complete artifacts are atomically promoted to `generated_reports/cases/<case-id>/<report-reference>/`, while failures remove temporary files and preserve earlier versions.

The HTML and PDF renderers consume the same structured report object. JSON retains complete machine-readable content; the PDF may summarize very large nested values while pointing reviewers to the JSON artifact. The evidence manifest records evidence identifiers, immutable evidence hashes, integrity state, and the PDF hash. SHA-256 verification never silently replaces the stored PDF hash. A deterministic snapshot comparison marks reports stale without deleting or rewriting them.

## Phase 11 Security and Operations Boundary

```text
Browser -> Login / Session / CSRF -> Central Role + Case Authorization
                                      |             |
                                      |             +-> Indirect record-to-case resolver
                                      v
                         Existing case-scoped blueprints
                                      |
                         Security audit event pipeline

Administrator CLI -> Migration / Account Bootstrap / Security Check
                  -> SQLite Online Backup -> SHA-256 Manifest -> Verification
```

`User` stores account state and one application role. `CaseAssignment` independently stores one active Owner, Contributor, Reviewer, or Viewer access level per user/case. Administrator access is global; other roles require an active assignment unless global Auditor access is explicitly enabled. Investigative writes require an Investigator with Owner/Contributor access, while Reviewer and Auditor behavior remains bounded. Query scoping and an indirect resolver map evidence, events, timeline records, findings, claims, verification/AI runs, and report runs to the owning case before the route executes.

Security hooks enforce idle timeout, session-version invalidation, required password changes, authorization, and response headers. Global CSRF protection covers state-changing forms. The audit pipeline stores bounded structured metadata and redacts sensitive key classes. Authentication, administration, denials, forensic mutations/downloads, and backup operations generate security events without serializing credentials, raw evidence, or physical paths.

Development, testing, and production configuration classes have different defaults. Production refuses unsafe secrets, debug mode, disabled CSRF, inconsistent HTTPS/HSTS configuration, and incomplete enabled-AI settings. Waitress is the supported production-like process entry point. SQLite backup uses the online backup API and validates a separately stored manifest, digest, size, and database integrity; restore is intentionally outside the web application.
# Phase 14 extension: Synthetic Hospital Digital Twin

The optional local Digital Twin module is an upstream synthetic evidence source. It maintains a fictional hospital/system/device registry, deterministic scenario engine, simulated clock, telemetry records, and bounded internal batch bridge. Batches enter the unchanged evidence ingestion boundary, then use the established parser, database, timeline, detection, claim/AI (only when explicitly invoked), and report components. It performs no network or device activity and is disabled by default in production. See `DIGITAL_TWIN.md` and `INGESTION_ARCHITECTURE.md`.

## Phase 15 extension: Optional local synthetic edge gateway

The optional `app/edge` module adds administrator-provisioned synthetic edge sources. A virtual generator or explicitly selected USB serial ESP32 source produces `MF-EDGE/1.0` NDJSON. The local agent forwards one JSON event to a loopback-only bearer-authenticated gateway. Edge provenance minimally extends the Phase 14 `TelemetryRecord` and `IngestionBatch` models, so evidence storage, SHA-256, parsing, normalized events, timeline, detection, claims, AI, reports, audit, and case RBAC remain single-sourced.

```text
Virtual source OR ESP32 USB serial
        -> Local Edge Agent
        -> Token + loopback + rate/size/schema gates
        -> EdgeDevice / EdgeSession
        -> Phase 14 TelemetryRecord / IngestionBatch
        -> Existing Evidence / SHA-256 / Parser / NormalizedEvent
        -> Existing Timeline / Detection / Investigation / Report
```

The gateway trusts server receive time, never device uptime as absolute time, and never client case selection. Browser provisioning is Administrator-only and CSRF protected. Only the machine endpoint is CSRF exempt. Production remains disabled by default. There are no device-control, configuration-write, firmware, clinical, malware, scanning, or external URL capabilities. Physical-board validation is pending.
