# Phase 16 Final System Integration

## Scope

Phase 16 integrates the completed forensic, security, simulation, edge, and research modules into a coherent local release candidate. It does not introduce real hospital connectivity, patient data, clinical-device control, public hosting, or offensive capability.

The canonical application version is `1.1.0-rc1`.

## Investigation Command Center

`/investigation` is the authenticated home for authorized work. Aggregate cards, recent cases, findings, activity, and engine status are calculated from records the current user can access. The page limits recent-result queries and does not load complete event collections.

The Command Center also links to the existing Digital Twin, Edge Lab, and Research & Evaluation modules. Values are either measured from stored state or labelled disabled, pending, optional, or not yet measured.

## Case Workflow and Readiness

Each case displays ten record-derived stages:

1. Case created
2. Evidence collected
3. Integrity verified
4. Evidence parsed
5. Events extracted
6. Timeline built
7. Detection completed
8. Findings reviewed
9. Claims verified
10. Report generated

States are `Not Started`, `Ready`, `In Progress`, `Completed`, `Needs Attention`, or `Stale`. New events can make the current timeline stale; a changed source snapshot can make detection or a report stale. Users cannot set these states manually.

Investigation Readiness is a deterministic completeness score over eight disclosed checks: evidence, integrity, parsing, timeline, detection, finding review, claim review, and report availability. It is not AI-derived and is not a probability of attack, guilt, truth, or accuracy.

## Investigation Health and Alerts

The case page summarizes evidence-integrity counts, parsing, timeline, detection, claim, report, and AI states. Alerts are generated only from current records, including integrity mismatch, unparsed evidence, stale timeline/report, critical findings, unresolved claims, and inactive Edge sources. No email, SMS, or external notification service is used.

## Evidence Lineage and Traceability

`/cases/<case_id>/lineage` builds a graph from same-case database relationships. Supported nodes include Case, Evidence, Event, Timeline Entry, Finding, Claim, Verification, AI Insight, Report, Digital Twin Session, Telemetry, Edge Device, and Edge Session. Filters trace identifiers, node types, and source types without inventing absent links. Authorized nodes link to their existing detail pages.

`flask --app run.py verify-traceability` validates Event-to-Evidence, Timeline-to-Event, Finding-to-Event, verification, AI, report, Digital Twin, and Edge references. It reports broken and cross-case links but never repairs them automatically.

## Quick Actions and Safe Bulk Parsing

Context-aware links reuse the existing timeline, detection, claim, and report routes. `Parse Pending Evidence` is a case-authorized, CSRF-protected POST. It skips invalid-integrity items, continues after a nonfatal parser error, audits the batch outcome, and never modifies stored source bytes. There is intentionally no `Run Everything` action.

## Demonstration Center

`/demo` is Administrator-only. It presents actual readiness checks and a navigation guide for uploaded evidence, the Synthetic Hospital Digital Twin, and a Virtual Edge source. Physical ESP32 validation remains `PENDING` and hardware is not required.

`prepare-final-demo` is restricted to development/testing, is idempotent, and prepares only the reserved, clearly marked Meridian synthetic case, seven raw evidence inputs, synthetic hospital topology, research scenarios, and virtual Edge identity. It does not run parsing, timeline, detection, AI, claim verification, or report generation.

`demo-readiness` reports prerequisites without executing an investigation. Presentation Mode is a session UI preference only; it does not alter authentication, authorization, CSRF, or service behavior.

`reset-final-demo --confirm RESET-SYNTHETIC-DEMO` is also restricted to development/testing. It resets only disposable Phase 16 virtual-Edge preparation. An unused reserved virtual source is removed; a used source is revoked and retained. The reserved Meridian case, source evidence, derived history, Digital Twin/research definitions, users, and all normal cases are deliberately preserved.

## Investigation Package

Authorized case users can create metadata/results-only ZIP packages. Selectable generated artifacts are:

- `case_summary.json`
- `evidence_manifest.json`
- `timeline.csv`
- `findings.csv`
- `claims.csv`
- `report.pdf`
- `report.json`
- `audit_summary.csv`
- `lineage.json`
- `package_manifest.json`

Original evidence is excluded. Packages use atomic `PKG-YYYY-NNNN` references, a deterministic source-snapshot hash, per-artifact SHA-256 values, and a stored SHA-256 for the final ZIP. Verification returns `Verified`, `Mismatch`, or `Missing` without replacing the original hash. ZIP entries are generated in a temporary directory from an explicit filename allow-list; internal paths, credentials, `.env`, backups, unrelated cases, and database files are excluded.

## Archive Lifecycle

Archival uses `Case.is_archived` rather than changing the established status enum. The review page warns about integrity mismatch, incomplete parsing, unreviewed findings, pending claims, and missing reports. An authorized user may acknowledge warnings and archive the case. Archived cases remain readable, evidence/reports/audit remain available, and state-changing case actions are denied by the central authorization hook. Restore is an audited POST action. Archive is not deletion.

## Search and Diagnostics

`/search` matches case, evidence, event, finding, claim, and report references only inside the current user's authorized case IDs. It does not search raw evidence content.

`final-system-check` reports version, database, migration metadata, Administrator availability, storage readiness, demo data, optional modules, AI mode, and environment warnings using `PASS`, `WARNING`, `FAIL`, and `OPTIONAL`. It does not print secrets or full storage paths.

## Security Boundary

All Phase 16 browser routes pass through the existing central authentication and authorization hook. Case and package identifiers resolve back to their owning case. State changes are POST/CSRF protected, downloads use controlled stored paths, new forensic actions are audited, inaccessible records return safe errors, and redirects use the existing local-path validator.

## Remaining Limitations

This is a local, single-instance, SQLite-backed release candidate validated with synthetic data. Generic parsers and deterministic rules can miss or misclassify activity. AI can hallucinate and remains optional, bounded, referenced, and subordinate to human review. The Digital Twin and Virtual Edge are simulations. No physical ESP32, hospital, clinical device, patient data, legal process, or regulatory environment has been validated.
