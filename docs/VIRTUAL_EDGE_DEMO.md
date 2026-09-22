# Virtual Edge Device Demonstration

Virtual mode is the primary, automated Phase 15 validation path and requires no ESP32 or COM port.

## Preparation

1. Start MedForensics AI from the project directory and open `http://127.0.0.1:5077`.
2. Sign in as an Administrator.
3. Ensure a synthetic research or digital-twin case exists.
4. Open **Edge Lab -> Provision device**, select **Virtual Device / Virtual**, assign the synthetic case, and copy the token shown once.
5. In the same local terminal session, set the token without printing it:

```powershell
$env:MF_EDGE_TOKEN = '<one-time token>'
```

## Run

```powershell
python tools/virtual_edge_device.py --scenario normal --forward
```

Available scenarios are `normal`, `auth`, `config`, `ransomware-context`, and `network-warning`. The ransomware-context scenario emits harmless log context only; it executes no malware, encryption, attack, or scanning.

Without `--forward`, the program writes deterministic MF-EDGE NDJSON to standard output and sends nothing.

## Verify

Open the device record and confirm ten accepted events, a completed session, no rejected events, and evidence references. In the assigned case, verify:

```text
EdgeDevice -> EdgeSession -> TelemetryRecord -> IngestionBatch
-> Evidence with SHA-256 -> NormalizedEvent
```

Build the existing timeline and run the existing deterministic detection engine from the case page. No duplicate forensic engine is used.

## Automated result

The Phase 15 test suite validates the same virtual protocol and gateway path, a fake serial transport, batching, hashing, parsing, case isolation, audits, token controls, and hostile input rejection.

**Virtual Edge Validation: PASSED**

**Physical Hardware Validation: PENDING**
