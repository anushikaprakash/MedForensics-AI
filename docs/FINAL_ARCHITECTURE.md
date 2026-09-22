# MedForensics AI Final Architecture

## Release Boundary

MedForensics AI `1.1.0-rc1` is a local, single-instance Flask/Waitress application with SQLite and controlled filesystem storage. It is designed for synthetic academic demonstration and research. No public, hospital, patient, or clinical-device integration is included.

## Complete Data Flow

```text
MEDFORENSICS AI

Evidence Sources
|-- Manual Synthetic Upload
|-- Synthetic Hospital Digital Twin
|-- Virtual Edge Device
`-- Optional ESP32 Synthetic Device (physical validation pending)
              |
              v
       Evidence Ingestion
              |
              v
       Immutable Source Bytes
              |
              v
        SHA-256 Integrity
              |
              v
         Evidence Parser
              |
              v
       Normalized Events
              |
              v
     Timeline Reconstruction
              |
              v
 Explainable Rule Detection
              |
              v
       Forensic Findings
              |
              +----------------------+
              |                      |
              v                      v
   Grounded AI Assistant       Claim Verification
       (optional)                    |
              +----------+-----------+
                         v
                  Report Generation
                         |
                         v
                Investigation Package
```

## Security Around the Entire Platform

```text
Authentication
  + Application Role (Administrator / Investigator / Reviewer / Auditor)
  + Active Case Assignment (Owner / Contributor / Reviewer / Viewer)
  + CSRF and POST-only mutations
  + Session timeout and session-version invalidation
  + Safe local redirects and security response headers
  + Case-scoped queries and indirect identifier resolution
  + Controlled downloads and path containment
  + Append-only audit events
  + Verified SQLite backups
```

The central request hook authenticates every non-public browser route, resolves evidence/event/run/package identifiers to the owning case, and evaluates role plus assignment before the route executes. Archived cases add a read-only mutation guard.

## Core Components

### Evidence Sources and Ingestion

Manual uploads accept controlled CSV, JSON, TXT, and LOG inputs. Digital Twin and Edge records use the shared synthetic telemetry and evidence-batch layer. Validation rejects traversal, oversized/binary/unsupported content, and clinical/patient-like fields in Edge payloads.

### Evidence Database and Filesystem

SQLite stores metadata, references, state, hashes, and derived records. Original evidence and generated artifacts use configured, contained filesystem roots. Source bytes are not rewritten by parsing or analysis.

### Parser and Event Model

Format-specific parsers generate normalized same-case events with source record references, timestamp state, mapped actor/network/device fields, confidence, and warnings. Parsing runs retain success/failure history.

### Timeline and Detection

Timeline runs deterministically order available event time while exposing missing/uncertain timestamps. Versioned detection rules generate explainable findings and explicit Event links. Source changes can make outputs stale.

### Grounded AI and Claim Verification

AI is optional, bounded, schema-validated, and reference-grounded. Deterministic claim verification independently assesses support, contradiction, completeness, confidence, and evidence gaps. Investigator review never replaces the original system result.

### Reporting and Packages

Reports are versioned projections of selected same-case records with HTML/PDF/JSON/manifest output, source-reference rows, source snapshot hashes, stale detection, and PDF SHA-256 verification. Investigation packages bundle selected generated metadata/results only, hash every included artifact, then hash and persist the final ZIP.

### Command Center, Workflow, and Lineage

The Command Center uses authorization-scoped aggregates and bounded recent records. Case workflow/readiness and health are computed from stored state. Lineage resolves actual source relationships and exposes broken/cross-case references as warnings; it never fabricates repairs.

## Synthetic Source Layer

Digital Twin scenarios generate deterministic cybersecurity telemetry against a fictional hospital topology and simulated clock. Virtual Edge uses the same `MF-EDGE/1.0` contract and authenticated loopback gateway as the optional ESP32 path. Gateway UTC, sequence checks, batching, and provenance remain explicit. Neither module connects to clinical networks or controls devices.

## Research Layer

```text
Synthetic Scenarios
      |
Independent Ground Truth
      |
Parser / Timeline / Detection / Claim / AI / Traceability Evaluation
      |
Stored Raw Results + Version + Seed + Environment Metadata
      |
Reproducible Export and Review
```

Only actually measured metrics are displayed. Internal synthetic benchmarks do not establish external validity.

## Deployment Topology

The supported topology is one local Waitress process, one SQLite database, and local protected storage roots behind organization-controlled host and TLS infrastructure if deployment is ever approved. Multi-instance concurrency, cloud object storage, SSO/MFA, SIEM forwarding, formal legal hold, and disaster-recovery automation are not implemented.
