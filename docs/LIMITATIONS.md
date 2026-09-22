# Known Limitations

## Intended Use and Validation Boundary

MedForensics AI `1.1.0-rc1` is intended for university demonstration, portfolio presentation, reproducible research experimentation, and controlled synthetic-data investigations. Validation to date uses fictional cases, identities, networks, healthcare systems, device identifiers, and evidence.

- No real hospital has been connected.
- No real patient, employee, credential, PHI, or clinical record has been used.
- No clinical workflow, diagnosis, treatment, patient-safety outcome, or medical-device control has been validated.
- No court, legal-hold process, law-enforcement process, or evidentiary admissibility regime has been validated.
- No HIPAA, GDPR, ISO, NIST, medical-device, healthcare, privacy, security, accessibility, or regulatory certification is claimed.
- The application must not make legal, guilt, attribution, clinical, diagnostic, or treatment decisions.

## Evidence and Parser Limitations

- SHA-256 can detect that verified bytes differ from the originally recorded bytes. It cannot establish source truth, lawful collection, ownership, completeness, authenticity before intake, or an external chain of custody.
- Supported inputs are controlled CSV, JSON, TXT, and LOG files with bounded size and UTF-8-oriented validation. Proprietary/binary formats, disk images, memory images, packet captures, compressed archives, vendor databases, and many real healthcare log variants are unsupported.
- Generic field mapping can omit, misinterpret, or reduce unfamiliar records. Parser confidence is mapping confidence, not evidence reliability or incident probability.
- Incomplete, duplicated, clock-skewed, timezone-free, malformed, or missing logs limit every downstream result.
- The application preserves its stored source bytes, but it is not WORM storage, a trusted timestamp authority, a digital-signature system, or a formal evidence locker.

## Timeline and Detection Limitations

- Timeline reconstruction does not invent missing timestamps. Estimated, timezone-free, and missing-time records remain explicitly uncertain.
- Stable ordering is reproducible within the available records but does not prove real-world causation.
- Deterministic rules cover a small documented healthcare-security taxonomy. They can produce false positives and false negatives, and cannot identify novel techniques reliably.
- Severity is workflow guidance based on configured rules, not verified clinical impact, legal impact, or incident truth.
- Findings require investigator review and corroboration with appropriate external evidence.

## AI and Claim-Verification Limitations

- AI is optional and disabled by default. External models can hallucinate, omit facts, follow malicious content, change behavior between versions, or disclose data if configured without appropriate governance.
- Bounded context, schema validation, and reference grounding reduce hallucination risk but cannot eliminate it.
- AI output is derived assistance, never original evidence, and cannot decide guilt, attribution, diagnosis, treatment, or legal outcome.
- FakeAIProvider validates deterministic grounding behavior only; it does not predict the quality or safety of a live model.
- Claim support/contradiction/completeness/confidence scores are deterministic heuristics over available records. They are not probabilities of truth, guilt, or attack occurrence.
- Missing evidence can produce uncertainty; it must not be interpreted automatically as contradiction or innocence.

## Reporting, Package, and Archive Limitations

- Reports and packages are reproducible snapshots of the records available at generation time. They are not signed legal reports, approvals, trusted timestamps, compliance submissions, or complete external case files.
- PDF hash verification detects byte changes but is not a digital signature.
- Investigation Packages exclude original evidence by default and therefore cannot replace authorized evidence transfer procedures.
- Archive is an application read-only lifecycle flag, not legal hold, retention enforcement, offline archival, immutable cold storage, or deletion.
- Stored files, database, reports, packages, and backups require coordinated organization-approved backup/recovery and access controls.

## Security and Deployment Limitations

- The supported architecture is one local application instance with SQLite and local filesystem storage. SQLite has concurrency, throughput, failover, replication, and large-scale analytics limits.
- Long parsing, simulation, report, research, and package operations run synchronously and are not a distributed job system.
- In-memory rate limiting is per-process and unsuitable for multi-instance enforcement.
- No MFA, SSO, enterprise identity lifecycle, SIEM integration, remote immutable audit store, HSM/KMS, object storage, DLP, antivirus sandbox, or centralized monitoring is included.
- Waitress provides a production-like local server, not a complete secure production deployment. Any approved deployment needs TLS termination, hardened host/service identity, restricted filesystem permissions, secrets management, monitoring, patching, retention/legal-hold policy, recovery drills, incident response, and accountable release approval.
- Current automated and local validation cannot replace penetration testing, privacy assessment, accessibility audit, independent code review, stakeholder UAT, or capacity testing.

## Digital Twin and Research Limitations

- The Digital Twin is a deterministic synthetic cybersecurity telemetry generator. It does not emulate clinical care, patient physiology, safety interlocks, vendor firmware, real networks, or real medical-device behavior.
- Scenario structure and ground truth may align with known parser/rule behavior; internal accuracy metrics therefore cannot establish external validity.
- Research timing is machine- and workload-specific. Small deterministic datasets do not establish production performance or scalability.
- Reproducibility metadata supports repeatability inside the documented environment but cannot guarantee identical behavior across all operating systems, dependency versions, or hardware.
- No external hospital, patient, clinical, legal, or regulatory dataset has been evaluated.

## Edge and Physical Hardware Limitations

- The completed software-validation path is the Virtual Edge source and authenticated loopback gateway.
- The ESP32 design is a synthetic telemetry emitter, not a medical device. It has no clinical sensor, therapy, firmware-management, scanning, exploitation, or device-control capability.
- No physical ESP32 board, cable, driver, COM port, power behavior, reconnect behavior, or long-duration hardware run was validated. **Physical Hardware Validation: PENDING.**
- USB serial is not mutually authenticated or encrypted. The bearer token is protected only after the local agent forwards to the loopback HTTP gateway and should still be handled as a secret.
- No Wi-Fi ingestion, public/remote ingestion, Bluetooth, medical-device protocol, hospital VLAN, or vendor equipment is supported or authorized.

## Real Deployment Preconditions

A real healthcare deployment would require new requirements and explicit institutional authorization, including data classification, privacy impact and threat assessments, legal/clinical review, approved identity and TLS architecture, vendor-supported log contracts, independent security testing, external validation datasets, stakeholder UAT, accessibility and capacity testing, monitored backup/recovery, retention/legal-hold controls, operational ownership, training, and release/rollback approval.

Until those conditions are completed, no real-world effectiveness, safety, compliance, or readiness claim is permitted.
