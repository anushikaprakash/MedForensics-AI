# Phase 15 Final Report

**Completion date:** 2026-08-12  
**Application:** MedForensics AI  
**Current application version:** 1.0.0  
**Scope:** Optional local virtual/ESP32 synthetic IoMT security telemetry lab  
**Virtual Edge Validation: PASSED**  
**Physical Hardware Validation: PENDING**

## 1–10. Product, architecture, files, and protocol

1. **Current application version:** 1.0.0. Phase 15 is an additive, optional development/test capability and does not alter the v1.0 real-world authorization boundary.
2. **Edge architecture:** virtual source or ESP32 USB serial -> local Edge Agent -> loopback bearer-authenticated gateway -> EdgeDevice/EdgeSession -> shared Phase 14 TelemetryRecord/IngestionBatch -> existing evidence SHA-256/parser/events/timeline/detection/investigation/report pipeline.
3. **Files created:** thirteen `app/edge` modules; six edge templates; seven local-agent files; virtual generator and live validator; ESP32 sketch/guide; migration; 41 focused tests; edge environment example; hardware/virtual/final-report documentation.
4. **Files modified:** application factory/config/dependencies; Phase 14 models/ingestion/routes; case, security, report, navigation, twin, UI and CSS integration; root configuration/readme; project, SRS, architecture, roadmap, research, security, threat, twin, ingestion, limitation, and future documents.
5. **Dependency added:** `pyserial>=3.5,<4`; PySerial 3.5 installed. Virtual mode and tests do not open a serial port.
6. **Database changes:** added `edge_sequences`, `edge_devices`, and `edge_sessions`; added minimal edge provenance to `telemetry_records`; made shared batch/telemetry ownership mutually exclusive between simulation and edge session.
7. **Migration result:** `f14a20260812 -> a15a20260812 (head)` passed on development and clean test databases. Downgrade/re-upgrade passed. `flask db check` reports no new operations.
8. **Edge models:** durable `EDGE-YYYY-NNNN` devices and `EDGESESSION-YYYY-NNNN` sessions with case/twin mapping, status, token digest, last-seen/sequence, protocol/transport, counters, and gateway version.
9. **MF-EDGE design:** `MF-EDGE/1.0` NDJSON. Required protocol/sequence/type/category/severity/message; optional uptime/metadata. Exact allowlists and bounded types/length/depth apply.
10. **Device provisioning:** Administrator-only web enrollment; no public registration; synthetic research/digital-twin case selected server-side; virtual/USB transport compatibility validated; optional twin mapping.

## 11–20. Security, time, clients, firmware, and batching

11. **Token security:** 36-byte URL-safe random secret plus public device reference; token shown once; only SHA-256 stored; constant-time digest comparison; rotation, disable, enable, and revocation; no token in exports/audits.
12. **Sequence validation:** positive integer required; duplicate rejected/counted; backward replay rejected; gap accepted with explicit missing range/count; low-uptime `device_started` sequence 1 begins a correct new session.
13. **Time handling:** server-assigned Gateway UTC is trusted ingestion chronology; `device_uptime_ms` is relative only; the two remain distinct in telemetry and exports.
14. **Clinical-field rejection:** patient name/ID, MRN, diagnosis, medication, dosage, prescription, birth date, phone, address, and clinical note keys are recursively rejected; their values are never included in audit reasons.
15. **Virtual device:** deterministic normal, authentication, configuration, ransomware-context, and network-warning modes. Ransomware context is text only; no malware or attack executes.
16. **Edge Agent:** dependency-light local forwarder validates MF-EDGE framing, forwards bounded JSON with bearer authentication, retries temporary connection failures, and does not change forensic results.
17. **USB Serial:** PySerial transport uses one explicit COM port and configurable baud (115200 default); automatic COM scanning is prohibited; the agent reads only.
18. **ESP32 firmware:** USB-only Arduino sketch emits sequential safe events and uptime; no Wi-Fi/internet/sensor is required; optional button emits `demo_marker`; no control or attack code exists.
19. **Evidence batching:** shared Phase 14 batching groups accepted edge telemetry by category at a configurable batch size (10 default), flushes at completion/disconnect, and reuses existing in-memory evidence upload validation/storage.
20. **SHA-256:** existing evidence storage calculates immutable SHA-256 for each batch; live validation reverified all four produced evidence items as `Verified`.

## 21–30. Forensic integrations and authorization

21. **Parser:** existing JSON evidence parser consumes the `events` envelope; no edge-specific duplicate parser exists.
22. **Normalized events:** each accepted live record linked to its parsed `JSON record N`; live validation produced 10/10 linked normalized events.
23. **Provenance:** NormalizedEvent -> Evidence -> IngestionBatch -> TelemetryRecord -> EdgeSession -> EdgeDevice -> assigned Case; optional EdgeDevice -> TwinMedicalDevice mapping remains read-only.
24. **Timeline:** existing deterministic timeline built and rebuilt from edge-derived normalized events; no timestamp invention or special edge timeline engine.
25. **Detection:** existing rules run unchanged. Authentication validation produced two supported findings after safe source identity mapping supplied the already-required grouping fields.
26. **AI boundary:** edge ingestion never invokes AI. Existing optional grounded AI remains disabled by default and can see only bounded, redacted case-derived context after normal parsing/provenance controls.
27. **Claim verification:** existing deterministic engine verified one atomic edge-derived username/IP/time claim as Supported; source links remained same-case.
28. **Reports:** existing report generator includes edge source/session metadata, virtual/physical validation labels, synthetic evidence warning, evidence hashes, and `Not Physically Tested` language where applicable.
29. **RBAC:** only Administrator can provision or change credentials/status. Administrator, Investigator, Reviewer, and Auditor get read access only when role/case assignment permits; direct cross-case identifiers safely deny.
30. **Audit:** safe records cover provisioning, token rotation, enable/disable/revoke, accepted/rejected telemetry, authentication denial, sequence warnings, and exports without credentials or clinical values.

## 31–40. Exports, validation, results, and defects

31. **Exports:** case-authorized JSON/CSV include device/session counters, events, timestamps, evidence and normalized-event references; token hashes, tokens, physical paths, and formula-active CSV cells are excluded/neutralized.
32. **Virtual result:** live real-HTTP run passed with device `EDGE-2026-0001`, session `EDGESESSION-2026-0001`, case `MF-2026-0015`, 10 telemetry, 10 normalized events, and 4 evidence batches.
33. **Physical status:** **PENDING.** No ESP32 was available or connected. Firmware, drivers, board variants, USB cable, upload/reset, and serial stability remain physically untested.
34. **Exact tests:** focused Phase 15 `41 passed in 26.61s`; Phase 14/15 integration `66 passed`; definitive entire suite `254 passed in 247.19s`.
35. **Passed count:** 254 definitive all-phase tests.
36. **Failed count:** 0 in the definitive run.
37. **Skipped count:** 0.
38. **Warnings:** 0 pytest warnings. Development startup intentionally warns when `SECRET_KEY` is unset because sessions reset on restart.
39. **Errors encountered:** migration index drift, missing authentication grouping/vocabulary in initial synthetic scenario, live-script project import failure, and initially over-broad claim wording.
40. **Root causes:** prior named indexes did not reflect unique model metadata; edge source mapping lacked fields expected by existing detector; direct script execution omitted project root; claim text contained semantics not uniformly supported by every referenced event.

## 41–50. Fixes, commands, instructions, limits, and decision

41. **Fixes:** normalized indexes in migration; added bounded synthetic username/private IP/hostname and explicit login messages; resolved project root in validator; used a precise source-grounded claim. Rules and claim thresholds were not weakened.
42. **Exact Windows validation commands:** 

```powershell
.\.venv\Scripts\python.exe -m pip install "pyserial>=3.5,<4"
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m flask --app run.py db upgrade
.\.venv\Scripts\python.exe -m flask --app run.py db current
.\.venv\Scripts\python.exe -m flask --app run.py db check
.\.venv\Scripts\python.exe -m pytest -q tests\test_phase15_edge_lab.py
.\.venv\Scripts\python.exe -m pytest -q tests\test_phase14_digital_twin.py tests\test_phase15_edge_lab.py
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe run.py
.\.venv\Scripts\python.exe tools\validate_phase15_virtual.py
```

43. **Virtual demo:** provision a Virtual Device from Edge Lab, set `MF_EDGE_TOKEN` locally, then run `.\.venv\Scripts\python.exe tools\virtual_edge_device.py --scenario normal --forward`. Never print/commit the token.
44. **ESP32 setup:** upload `hardware/esp32_medforensics_edge/esp32_medforensics_edge.ino`, select the exact board/COM port, provision an ESP32 source, set token and `MF_EDGE_SERIAL_PORT`, then run `.\.venv\Scripts\python.exe -m tools.edge_agent.agent --mode serial`. This remains unvalidated.
45. **Browser pages for later manual testing:** `/login`, `/edge/devices`, `/edge/devices/new`, `/edge/devices/<id>`, `/edge/setup`, assigned `/cases/<id>`, produced evidence/event/timeline/finding/claim/report pages. Deep final manual validation is deferred as requested.
46. **Known limitations:** local single-process SQLite/filesystem scope; in-memory throttling; token authentication is not hardware attestation/mTLS; no physical-board validation; relative device time; key-based clinical guard is not DLP/de-identification; no vendor/clinical protocols, Wi-Fi lab, hospital network, or production certification.
47. **No real device control:** confirmed. No real or certified medical device was connected, controlled, configured, rebooted, updated, scanned, or commanded.
48. **No real patient data:** confirmed. All device, case, identity, IP, messages, evidence, and findings used in validation are synthetic.
49. **Completion:** Phase 15 software implementation is complete. Virtual validation and all regressions passed. The application works without hardware.
50. **Recommended Phase 16 scope:** proposal only—physical ESP32 validation with a controlled board/cable/driver test matrix and hardening research such as mTLS/hardware-backed identity. Do not begin it automatically; real medical devices, hospitals, patient data, clinical/control functions, and offensive capabilities remain excluded.

## Final status

```text
Physical Hardware Validation:
PENDING

Virtual Edge Validation:
PASSED
```
