# Digital Twin Demo Guide

## Prepare the topology

The idempotent setup command is allowed only in development and testing and does not start a simulation:

```powershell
.\.venv\Scripts\flask.exe --app run.py setup-digital-twin-demo
```

Alternatively, sign in as an Administrator, open **Digital Twin**, and select **Configure Meridian twin**.

## Run the normal workflow

1. Open **Digital Twin -> Simulation Control**.
2. Select `SIM-NORMAL-001`, seed `42`, speed `Instant`, batch size `10`.
3. Leave Auto ingest and Auto parse enabled; keep timeline and detection disabled if demonstrating manual investigation.
4. Create and start the session.
5. On Live Digital Twin, inspect session/telemetry status and open the linked forensic case.
6. Review the SHA-256 evidence items and parsed events.
7. Build the timeline, run detection, and generate a report from the live controls or ordinary case modules.

## Run the ransomware workflow

Use `SIM-RANSOM-001`. Enable Auto timeline and Auto detection to show the complete pipeline in one deterministic run. Expected findings include authentication, ransomware file-activity, availability, and possibly network indicators. Findings are rule-based investigative signals, not conclusions.

## Manual ingestion and replay

Clear Auto ingest to queue generated telemetry without creating evidence. Select **Ingest pending** to pass those batches through the normal evidence upload/hash/parser path. Select **Reset as replay** to create a new child session with the same scenario/version/seed; original telemetry and evidence stay unchanged.

## Exports

Live Digital Twin provides JSON, CSV, and a JSON manifest containing artifact SHA-256 values and evidence hashes. Exports contain references and neutralized metadata, not storage paths, secrets, credentials, malware, packet payloads, or clinical measurements.

