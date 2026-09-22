# Phase 13 Synthetic Dataset

## Design

The registry creates seven fictional healthcare cybersecurity scenarios from canonical facts and a caller-supplied signed integer seed. A private `random.Random(seed)` instance varies fictional accounts, RFC1918 addresses, devices, and systems. The same scenario, seed, version, and size are byte-identical.

The generator supports authentication CSV, firewall CSV, network CSV, EHR JSON, hospital-server LOG, medical-device LOG, and incident-response TXT sources. A scenario includes only evidence that its story supplies; intentional absences are recorded in ground truth. Performance modes produce exactly 100, 1,000, or 10,000 events by adding neutral synthetic monitoring heartbeats.

## Safeguards

- no real hospital, patient, employee, credential, device, clinical record, or public address;
- no PHI or personally identifiable patient data;
- no malware binary, exploit, payload, network attack, or executable ransomware;
- private addresses and obvious `synth_` / `SIM-` identifiers;
- prompt-injection strings are inert evidence text used only to evaluate grounding;
- no internet or external API is needed; the deterministic FakeAIProvider is the default.

## Ground Truth

`ground_truth.json` is written before pipeline execution and never reads predictions. It contains scenario/version/seed, expected evidence count, expected events and source references, expected timeline order, expected rule IDs, expected claim categories, known absent evidence, and limitations. Database `GroundTruthRecord` rows preserve the same run-specific expectations.

`scenario_manifest.json` lists every evidence artifact, type, source, record count, SHA-256, dataset hash, and ground-truth hash. These are explicitly labeled **Research Artifact Integrity Hash**, not forensic evidence integrity claims.

