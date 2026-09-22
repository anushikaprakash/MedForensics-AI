# Phase 9 — Full Forensic Pipeline Integration

## Full Forensic Pipeline

```text
Preserved Evidence
→ SHA-256 integrity verification
→ existing extension parser
→ canonical NormalizedEvent
→ existing cross-source timeline
→ existing deterministic rule registry
→ source-linked ForensicFinding
→ investigator-created Claim and separate review
```

Phase 9 adds a thin case-level orchestrator, not a Digital Twin parser or findings engine. It invokes `verify_evidence_integrity`, `parse_evidence`, `build_timeline`, and `run_detection`. The case screen also retains the individual Parse, Timeline and Detection controls.

JSON, CSV and LOG artifacts use the existing Generic JSON Parser, Generic CSV Parser and Generic Synthetic Log Parser. Normalized records retain timestamp, source type/system, category/action, actor/user, IP, device, hostname, severity, description, raw record reference, parser identity, confidence, case and evidence foreign keys. The evidence association then provides the safe Simulation Run provenance.

Original evidence is never rewritten during analysis. Every file is rehashed before parsing or reuse. A Missing or Mismatch result stops the pipeline before derived analysis. Malformed files produce a failed `ParsingRun`; timeline and detection remain Pending. Timeline or detection failures similarly leave explicit stage status and preserve prior successful runs.

Timestamped events are ordered in normalized time with database event ID as the stable equal-time tie-breaker. Missing timestamps remain unresolved rather than receiving invented values. Cross-source validation reconstructs authentication failure, authentication success, logical connection and file activity from separate evidence files using event timestamps alone.

Rerunning the pipeline reuses successful parsing runs and the same normalized-event IDs after verifying unchanged evidence. Timeline and detection intentionally create new historical run versions. Only the latest successful run is current; findings are unique within a run by rule/support/condition fingerprint. No Claim is created from a finding automatically.

## Deterministic rule coverage

| Rule | Observable logic | Natural Digital Twin coverage |
|---|---|---|
| `AUTH-001` | Five login failures sharing identity/context within 10 minutes | Authentication scenarios are relevant, but current generated wording says authentication rather than login; no Phase 9 match. |
| `AUTH-002` | Three login failures then login success within 15 minutes | Credential/ransomware-like sequences are relevant, but the same wording mismatch prevents a current match. |
| `RANSOM-001` | Explicit encryption, ransom-note, extension-change or ransom terms | Ransomware-like evidence intentionally uses neutral mass-modification indicators, so it does not match. |
| `EHR-001` | Explicit abnormal/bulk EHR activity, off-hours activity, or 10 records/10 minutes | Unauthorized EHR scenario triggers this general rule. |
| `DEVICE-001` | Explicit medical-device configuration/firmware/calibration/mode/access-control change | Device configuration scenario triggers this rule. |
| `NETWORK-001` | 10 blocked connections/5 minutes or five hostnames/10 minutes from one source | Network scenario records denied attempts and destination systems, not ten “blocked” texts or five normalized hostnames; no current match. |
| `SYSTEM-001` | Explicit stopped/unavailable/offline/lost/disconnected indicators | Relevant to availability observations; current tested scenario serialization did not produce a match. |

These are engineering gaps, not failed parsing. No thresholds or scenario-aware shortcuts were added. In the seed-42 validation, EHR and device scenarios produced one finding each; normal, ransomware-like, credential, network, ambiguous and conflicting scenarios produced zero.

Example safe traceability:

```text
FD-2026-000001 (DEVICE-001)
→ EN-2026-000047
→ EV-2026-0006
→ SIM-2026-0001
```

Protected ground truth is not imported by, passed to, or queried from parsing, normalization, timeline, detection, or finding creation. Research evaluation remains separate. AI inference and MFAI are not invoked by the Phase 9 orchestrator.

Limitations include the rule/scenario vocabulary and field gaps above, generic parser semantics, synchronous SQLite execution, no explicit contradiction engine, no automatic claim creation, no final Digital Twin UI, and no external DFIR adapters.

Validation command:

```powershell
.\.venv\Scripts\python.exe -m pytest -q tests\test_phase9_digital_twin_pipeline.py
```
