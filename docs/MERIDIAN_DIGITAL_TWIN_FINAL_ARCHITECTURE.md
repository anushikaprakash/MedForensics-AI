# Meridian Care Hospital Digital Twin — Final Architecture

## Pass C offline forensic boundary

The validated producer/consumer path is:

`Meridian scenario → simulation run → truth-free ZIP → OFFLINE BOUNDARY → MedForensics Evidence → parser → NormalizedEvent → timeline → deterministic analysis`

The Pass C integration harness uses the real `SCN-NORMAL-001` and
`SCN-RANSOMWARE-001` generators with seed 42. Meridian runs in an isolated
producer process. Only ZIP bytes cross the boundary; protected truth remains in
a separate evaluation-side file that is opened only after MedForensics analysis.
The consumer uses all six generated source categories (authentication,
firewall/network, EHR audit, file activity, system/application, and device
telemetry) through the registered JSON, CSV, and synthetic-log parsers. Exact
counts are emitted by `tests/test_pass_c_offline_bridge.py` because run and case
identifiers are database-sequence values.

Current limitations: the portable schema supports JSON, CSV, and LOG only;
deterministic findings depend solely on observable rule conditions and are not
guaranteed for every synthetic scenario; reruns reuse successful parsing while
creating explicit new timeline and detection versions.

## Purpose and boundary

Meridian is a local, fictional healthcare cybersecurity environment. It creates deterministic telemetry and forensic artifacts for academic investigation. It has no patient records, hospital connection, real networking, packet generation, treatment workflow, or device-control capability.

## Architecture

Meridian Hospital → Behaviour Engine → Scenario Engine → Simulation Run → Synthetic Events → Evidence Artifacts → MedForensics Case → Integrity → Parsing → Timeline → Deterministic Analysis → Findings → Investigator Review

The hospital domain is versioned and relationship-aware: departments, identities, workstations, services, systems, medical devices, logical networks, dependencies, and expected communications are validated as one manifest. Normal behaviour is seeded and bounded by start time, duration, volume, and selected entities. The scenario registry injects one of ten implemented, safe incident patterns into that baseline.

Each run saves its configuration, generator/scenario/domain versions, domain fingerprint, reproducibility fingerprint, event digest, counts, timestamps, and failure summary. Reproduction re-runs the saved configuration and compares the actual event digest. Protected ground truth is stored separately and is available only through the existing Administrator/Reviewer/Auditor research authorization.

Evidence generation groups observable events into parser-compatible JSON, CSV, and log artifacts. The manifest records per-artifact record counts and SHA-256 digests. Import verifies every byte before preserving evidence, custody, and provenance in a new or authorized existing case. The Phase 9 pipeline then performs integrity verification, parsing, normalized-event creation, timeline construction, deterministic detection, findings, and claim preparation.

## UI workflow

`/digital-twin` is the single launch workspace: inspect real domain counts and assets, choose a registry scenario, configure a run, and execute it. The run detail presents saved configuration, event summaries and a capped preview, reproduction identifiers, evidence metadata/digests, and linked-investigation pipeline status. Evidence must exist before the create/attach screen is available. Every action is a server request to the existing Phase 1–9 services; JavaScript only disables repeated form submission.

## Security controls

Views and mutations use authenticated RBAC and case scope. Run creators or administrators can access unlinked runs; case permissions govern linked runs. Evidence import is path-bounded, digest-verified, provenance-preserving, and audited. Protected truth is absent from ordinary event, evidence, export, and investigation UI. Case defaults are blinded even though a run creator can still see the scenario in the operational run workspace.

## Limitations

The event preview is intentionally capped and regenerated from the saved, current-version configuration; there is no bulk browser event viewer. Full role-separated scenario concealment is not implemented for a user who both configures and investigates a run. SQLite and local filesystem storage are single-instance demonstration choices. Local AI/ML is not connected by this phase; deterministic analysis is operational and AI remains disabled. External DFIR adapters and real healthcare/device integration are outside scope.
