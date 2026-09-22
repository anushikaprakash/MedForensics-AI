# Optional Physical IoMT Edge Device Lab

## Purpose and boundary

Phase 15 adds an optional, local demonstration source for synthetic cybersecurity telemetry. The recommended ESP32 is not a medical device and does not control one. It produces no patient identity, diagnosis, medication, dosage, prescription, clinical note, physiological measurement, therapy, or hospital connection. It has no Wi-Fi requirement, network scanner, malware, exploit, packet generator, firmware-control route, or remote-command capability.

**Hardware integration implemented but physical-board validation remains pending.**

**Physical Hardware Validation: PENDING**

The application remains fully functional with no board, USB cable, serial port, or PySerial runtime use.

## Architecture

```text
ESP32 synthetic generator -> explicit USB serial port -> local Edge Agent
  -> Bearer-authenticated loopback gateway -> Phase 14 TelemetryRecord
  -> shared IngestionBatch -> existing Evidence storage + SHA-256
  -> existing JSON parser -> NormalizedEvent -> Timeline / Detection / Investigation
```

Virtual mode replaces only the ESP32/serial input. It uses the same `MF-EDGE/1.0` event object and the same authenticated `/edge/v1/telemetry` gateway.

## MF-EDGE/1.0

Frames are newline-delimited JSON. Required fields are `protocol`, positive integer `sequence`, allowlisted `event_type`, `category`, `severity`, and bounded `message`. Optional fields are non-negative `device_uptime_ms` and bounded JSON `metadata`. Device uptime is relative. The server assigns trusted Gateway UTC receive time, edge device/session, case, evidence, and normalized-event provenance.

Patient/clinical keys are rejected recursively and their values are never written to audit details. Unknown top-level fields, including client-selected case identifiers, are rejected. Duplicate and lower sequences are rejected; a gap is accepted with an explicit missing-sequence warning. A new `device_started` frame at sequence 1 with low uptime begins a new session after prior activity.

## Authentication and transport controls

- Only an Administrator provisions, rotates, enables, disables, or revokes a device.
- A high-entropy bearer token is shown once; only its SHA-256 digest is stored.
- Tokens encode only the public `EDGE-YYYY-NNNN` lookup reference and a random secret.
- Comparison is constant-time; disabled and revoked devices fail closed.
- The machine endpoint is loopback-only by default, JSON-only, limited to 8 KB, and rate limited per device to 120 events/minute by default.
- `POST /edge/v1/telemetry` is the only CSRF exemption because it has no browser-session authentication. All browser mutations remain CSRF protected.
- Serial mode requires a specific COM port and never scans the host.

Configuration controls include `EDGE_ENABLED`, `EDGE_REQUIRE_LOOPBACK`, `EDGE_RATE_LIMIT`, `EDGE_MAX_PAYLOAD_BYTES`, `EDGE_BATCH_SIZE`, `EDGE_CONNECTED_SECONDS`, and `EDGE_IDLE_SECONDS`. Production leaves the module disabled by default.

## Monitoring, not control

The device UI is read-only telemetry monitoring plus access-token lifecycle. It offers no configuration write, reboot, firmware upload, clinical action, command execution, URL fetch, or file-path input. “Connected”, “Idle”, and “Offline” are synthetic edge connection labels based on trusted gateway receive time; they are not clinical availability claims.

## Physical setup (optional, unvalidated)

Use an ESP32 development board and USB data cable. Load the sketch in `hardware/esp32_medforensics_edge/`, provision an “ESP32 Synthetic IoMT Device”, set the one-time token and explicit COM port as environment values, then run `python -m tools.edge_agent.agent --mode serial`. Default baud is 115200.

No physical board was connected in this development session. Therefore the firmware, USB enumeration, driver behavior, cable quality, serial stability, board reset behavior, and optional button behavior remain unverified.
