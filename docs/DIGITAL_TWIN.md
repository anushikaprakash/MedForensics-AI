# Synthetic Hospital Digital Twin

## Purpose and boundary

Phase 14 adds a local cybersecurity-telemetry producer for repeatable digital-forensic investigations. It is not a clinical simulator, medical-device controller, hospital network emulator, malware laboratory, or real-time connector. It contains no real patient, employee, hospital, credential, PHI, malware, exploit, or packet data.

The canonical environment is **Meridian Care Hospital Digital Twin**, with fictional systems and devices inside private `10.10.10.0/24`, `10.10.20.0/24`, `10.10.30.0/24`, and `10.10.40.0/24` metadata zones. These addresses are labels only. The application performs no discovery, scanning, socket activity, packet generation, protocol emulation, or external ingestion.

## Architecture

The module lives in `app/digital_twin/` and separates:

- hospital, system, device, and private-topology registry;
- deterministic scenario and telemetry generation;
- simulated-clock lifecycle state;
- internal batch ingestion into existing immutable evidence storage;
- live-state projections and neutralized exports;
- authenticated UI, central authorization, CSRF, and audit integration.

All durable references use yearly non-reusable counters: `DT-YYYY-NNNN`, `SYS-YYYY-NNNN`, `DEV-YYYY-NNNN`, and `SIM-YYYY-NNNN`.

## Scenarios

Phase 14 scenario definitions include an explicit Phase 13 research-scenario mapping for taxonomy alignment while retaining a separate live-telemetry sequence suited to operational simulation. This avoids copying Phase 13 ground-truth records into the operational database.

- `SIM-NORMAL-001` — routine operations
- `SIM-RANSOM-001` — multi-stage ransomware indicators
- `SIM-AUTH-001` — repeated login failures followed by success
- `SIM-EHR-001` — unusual after-hours synthetic EHR access
- `SIM-DEVICE-001` — synthetic device configuration changes
- `SIM-NETWORK-001` — blocked connection/scan pattern
- `SIM-INCOMPLETE-001` — sparse evidence and a missing timestamp

Each session records the scenario code/version, deterministic seed, speed, batch size, automation settings, creator, case, parent replay, simulated time, and counts. The same seed and version reproduce the same sequence; different seeds vary fictional users, sources, and time anchors.

## Lifecycle and safety

The lifecycle is `Created -> Running -> Paused/Completed/Stopped/Failed`. Speeds `1x`, `5x`, `10x`, `50x`, `100x`, and `Instant` mean records per simulated-clock step; they never cause wall-clock sleeping. Reset creates a linked replay session rather than editing or deleting prior telemetry/evidence.

The feature is enabled by default only in development and testing. Production defaults to disabled. There is no public telemetry submission endpoint. All controls require authentication and CSRF-protected POST requests.

## Authorization

- Administrator: configure topology, create/control simulations, investigate, export.
- Investigator: create/control simulations; a new synthetic case is automatically assigned as Owner.
- Reviewer and Auditor: read-only, subject to case assignment/global auditor configuration.
- Session state and exports resolve to the linked case through the central authorization hook, preventing cross-session enumeration.

## Provenance

Every successful parsed record supports this chain:

`Simulation Session -> Telemetry Record -> Ingestion Batch -> Evidence (SHA-256) -> Normalized Event -> Timeline Entry / Finding / Report reference`

Simulation evidence is clearly labeled in case descriptions, evidence descriptions and notes, exports, manifests, and generated report executive summaries/purpose.

## Phase 15 optional edge mapping

An `EdgeDevice` may optionally reference one `TwinMedicalDevice` for synthetic attribution. The mapping does not add a connection or control channel: the twin record remains inert metadata, and the edge device remains a separate administrator-provisioned source assigned server-side to a synthetic case. Twin-device detail pages expose the read-only mapping. Edge sessions retain their own `EDGESESSION-YYYY-NNNN` provenance and then reuse the Phase 14 telemetry/evidence batching layer.
