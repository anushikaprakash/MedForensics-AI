# Phase 13 Research Framework

## Purpose

MedForensics AI v1.0 includes a controlled, local research laboratory for evaluating the existing forensic pipeline with deterministic synthetic evidence. It measures software behavior; it does not establish clinical effectiveness, regulatory compliance, hospital readiness, or real-world security performance.

## Architecture

`Synthetic scenario -> canonical facts -> evidence files + independent ground truth -> existing v1 pipeline -> predictions -> benchmark comparison -> stored metrics -> dashboard/export/report`

Research logic is isolated in `app/research/`. It calls the production evidence, parser, timeline, detection, grounded-AI, claim-verification, and report services. It does not replace or duplicate those engines. Each run creates a `Case.is_research_case = true` case, excluded from ordinary case queries by default.

## Scenario Registry

| Code | Purpose |
|---|---|
| SCN-AUTH-001 | Credential attack followed by unusual EHR access |
| SCN-RANSOM-001 | Safe log-only ransomware-style and service-availability simulation |
| SCN-DEVICE-001 | Medical-device configuration tampering without patient-harm inference |
| SCN-BENIGN-001 | Authorized maintenance false-positive control |
| SCN-ACCESS-001 | After-hours, high-volume EHR access without intent inference |
| SCN-INCOMPLETE-001 | Missing evidence and unresolved time |
| SCN-CONFLICT-001 | Conflicting account, address, or timestamp evidence |

## Experiment Workflow

1. An administrator selects a scenario, seed, run count, dataset size, AI mode, replay mode, and modules.
2. The generator creates evidence and ground truth before predictions exist.
3. The existing MedForensics pipeline operates on a marked research case.
4. The benchmark engine compares actual stored outputs with ground truth.
5. Raw run results, metrics, errors, hashes, and manifests are retained.
6. Reviewer and Auditor roles may read results; only an Administrator may execute or alter an experiment.

## Replay

Replay is a visualization of stored synthetic events. `1x`, `10x`, `100x`, and `Instant` advance simulated positions without sleeping or interacting with a real system. Start, pause, resume, stop, and reset are POST/CSRF-protected controls.

## Reproducibility

Same scenario, seed, framework version, and dataset size generate byte-identical evidence and ground truth. Each run records application/Python/scenario/rule/parser/prompt versions, configuration, timestamps, ground-truth hash, dataset hash, result hash, and manifest hash. EXP/RUN counters are durable and do not reuse identifiers after deletion.

## Research Ethics and Limitations

All hospitals, accounts, private addresses, device IDs, and records are fictional. Attack behavior is represented only as inert text logs. No malware, exploit, external target, real patient data, real device, internet service, or paid AI is required. Synthetic results require independent external validation before any real-world claim.

