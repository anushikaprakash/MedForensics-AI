# HOD Technical Question Notes

## Product and Motivation

**What exactly is MedForensics AI?**  
A local, case-scoped platform for investigating synthetic healthcare-security incidents. It preserves evidence, derives normalized events, reconstructs timelines, runs explainable rules, verifies claims, supports optional grounded AI, and produces traceable reports and packages.

**Why healthcare?**  
Healthcare environments combine identity, EHR, server, network, and connected-device logs, making them a useful domain for studying cross-source forensic reconstruction. The current project uses only fictional data.

**Why digital forensics?**  
Incident response needs reproducible evidence handling, chronology, provenance, and defensible separation between observations and conclusions. The platform makes those relationships visible.

**Why AI, and what part is actually AI?**  
AI is an optional assistant for bounded summaries or interpretations over selected structured records. Parsing, hashing, timeline ordering, detection, claim scoring, authorization, reports, and package integrity remain deterministic application logic.

**What works without AI?**  
The complete core workflow: case management, evidence integrity, parsing, search, timeline, detection, finding review, claim verification, reporting, audit, packages, Digital Twin, Edge, and research evaluation.

**Why not use existing forensic tools?**  
The project is not a replacement for mature suites. Its contribution is an integrated, explainable academic workflow tailored to synthetic healthcare-security evidence, with lineage from source through claims and reports.

**What makes this different?**  
It combines evidence preservation, deterministic analysis, optional grounded AI, claim verification, a synthetic hospital source, virtual Edge ingestion, research metrics, and release diagnostics under the same case authorization boundary.

## Evidence and Analysis

**Where does the evidence come from?**  
Manual synthetic uploads, the synthetic hospital Digital Twin, or an authenticated Virtual Edge source. An optional ESP32 sketch exists, but physical validation is pending.

**Is real hospital data used?**  
No. The provided data, users, systems, IP addresses, device identifiers, and narratives are fictional or reserved for documentation/testing.

**How do you prove evidence was not changed?**  
Stored source bytes are not edited by analysis services. SHA-256 is recorded at intake and recalculated on verification; a mismatch is reported and the original stored hash is retained.

**What is SHA-256 doing?**  
It creates a deterministic fingerprint of bytes. Matching hashes give strong evidence that the verified bytes match the bytes originally recorded, but do not prove source truth, lawful collection, or complete chain of custody outside the application.

**How is timeline reconstruction performed?**  
The engine uses normalized event timestamps, preserves timestamp-quality states, applies stable deterministic ordering, and retains run history. It does not invent missing timestamps.

**How does rule detection work?**  
Versioned deterministic rules inspect normalized fields and create findings with rule identifiers, explanations, severity, and supporting event links. Human review remains required.

**Does AI decide guilt?**  
No. It cannot determine guilt, diagnosis, legal liability, or clinical impact. AI output is labelled derived assistance and must cite accepted same-case records.

**What does confidence mean?**  
Parser confidence describes mapping quality; claim confidence describes the strength/completeness of a deterministic evidence assessment; AI grounding describes reference validity. None is a probability of guilt or attack truth.

**How are claims verified?**  
The verifier extracts atomic elements, retrieves same-case candidate records, scores support and contradiction using published deterministic factors, lists gaps, snapshots source state, and retains separate investigator review.

**How is hallucination controlled?**  
AI is disabled by default, receives bounded structured context, must return schema-valid references, rejects missing or cross-case references, and cannot alter deterministic findings or claim results. Risk is reduced, not eliminated.

**What happens if evidence conflicts?**  
Direct reliable conflicts contribute to contradiction scoring and are shown separately. The system preserves both sides and does not silently resolve them.

**What happens if evidence is missing?**  
The result can be Partially Supported, Insufficient Evidence, or Unable to Determine. Absence alone is not automatically treated as contradiction.

## Security, Simulation, and Readiness

**How is the application secured?**  
Administrator-issued accounts, scrypt password hashes, lockout/rate limits, expiring versioned sessions, role and case authorization, CSRF, secure headers, controlled downloads, append-only audit records, and verified backups. Deployment controls such as TLS and host hardening remain organization responsibilities.

**What does the Digital Twin do?**  
It creates a fictional hospital topology and deterministic cybersecurity telemetry, then feeds the normal evidence pipeline. It does not simulate care, patients, physiology, or device control.

**Is the ESP32 a real medical device?**  
No. It is an optional synthetic telemetry emitter concept. It has no clinical sensing, therapy, or control capability.

**Is hardware required?**  
No. The validated Virtual Edge path exercises the protocol and ingestion pipeline without a COM port. Physical ESP32 validation remains `PENDING`.

**What are the limitations?**  
Synthetic-only validation, generic parsers, deterministic rule false positives/negatives, optional-AI hallucination risk, SQLite/single-instance scalability, unvalidated physical hardware, and no clinical, legal, hospital, privacy-regulatory, or evidentiary certification.

**What is future scope?**  
Only proposals after comprehensive validation: independent datasets and reviewers, external security/privacy assessment, capacity testing, stronger deployment infrastructure, and formally approved adapters. None is currently authorized.

**Is this ready for a real hospital?**  
No. That would require institutional ownership, privacy and threat assessment, clinical/legal review, approved data governance, identity/TLS/monitoring infrastructure, capacity and recovery validation, formal UAT, and accountable authorization.

**What research can be done with this platform?**  
Controlled experiments on parser accuracy, timeline reconstruction, detection precision/recall/F1, claim outcomes, AI grounding, traceability, reproducibility, and local processing time using synthetic ground truth. Results do not establish external clinical or forensic validity.
