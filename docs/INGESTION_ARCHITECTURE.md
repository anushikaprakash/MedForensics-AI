# Synthetic Telemetry Ingestion Architecture

## Phase 15 edge-source extension

An Administrator-provisioned virtual or USB-serial source submits one strict `MF-EDGE/1.0` JSON object through the loopback bearer-authenticated gateway. The server supplies device, case, session, and Gateway UTC provenance. Edge rows use the same `TelemetryRecord` and `IngestionBatch` tables with an exclusive simulation-or-edge origin constraint. From the batch forward, steps 5–9 below are unchanged.

`EdgeDevice -> EdgeSession -> TelemetryRecord -> IngestionBatch -> Evidence SHA-256 -> NormalizedEvent`

Only `/edge/v1/telemetry` is machine-accessible and CSRF exempt. It is JSON-only, 8 KB by default, per-device rate limited, strict-schema validated, local-only by default, and unable to select a case, path, URL, or executable behavior. Device uptime is relative; Gateway UTC is trusted ingestion chronology.

## Internal flow

1. The deterministic scenario generator returns bounded in-memory telemetry records.
2. The simulated clock materializes the next `1/5/10/50/100/all` records without sleeping.
3. Validators confirm scenario, source registration, field bounds, allowed categories/severities, and RFC1918-only source metadata.
4. Records are persisted as `TelemetryRecord` rows and grouped deterministically by category into batches of `10`, `25`, or `50`.
5. Each batch is serialized to a UTF-8 JSON `events` document.
6. The internal service passes an in-memory file to the existing upload validator and evidence storage service.
7. Existing evidence storage creates an immutable original, records SHA-256, assigns an `EV-YYYY-NNNN` reference, and appends chain-of-custody audit data.
8. If enabled, the existing JSON parser creates `NormalizedEvent` rows. Telemetry links are resolved by evidence ID and `JSON record N` raw reference.
9. Optional existing timeline and detection services operate on the linked synthetic case.

## Trust boundaries

- No unauthenticated or unrestricted ingestion endpoint exists.
- Phase 15 adds one authenticated machine endpoint; it is neither unauthenticated nor unrestricted and remains disabled in production by default.
- Browser clients can select bounded scenario settings but cannot submit arbitrary telemetry.
- Topology addresses are metadata; the service has no network transport implementation.
- Clinical measurements, real identifiers, credentials, exploit content, binaries, packets, and device-control commands are out of scope and absent.
- Uploaded evidence bytes are not overwritten by pause, stop, reset, replay, export, or analysis.
- Failures use transaction rollback and safe error messages; prior successful evidence remains available.

## Traceability fields

Session: reference, case, scenario/version, seed, parent, creator, clock and automation state.  
Telemetry: event identifier, sequence, source reference, simulated timestamp, category/action/severity, batch, evidence, normalized event.  
Batch: session/batch number, deterministic filename, record count, evidence, SHA-256, state.
