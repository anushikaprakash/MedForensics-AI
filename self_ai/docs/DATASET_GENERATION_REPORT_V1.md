# MFAI Synthetic Forensic Event Dataset v1 — Generation Report

## Release identity

- Command: `.venv\Scripts\python.exe -m self_ai.src.data_generation.generator --seed 260816 --target-samples 14000`
- Master seed: `260816`
- Dataset version: `1.0.0`
- Generator version: `1.0.0`
- Annotation rules: `1.0.0`
- Dataset-record schema: `1.1.0` (preserves v1.0.0 and adds raw observable fields required for Phase 4)
- Data boundary: synthetic only; no external dataset or real patient data
- Model training: not performed

## Planned versus actual

The Phase 2 plan targeted approximately 14,000 records and 70/15/15 grouped splits. The actual release contains 14,000 records: 9,850 train (70.36%), 2,090 validation (14.93%), and 2,060 locked test (14.71%). These are measured file counts.

| Label | Actual total | Actual % | Train | Validation | Test |
|---|---:|---:|---:|---:|---:|
| `NORMAL` | 2,525 | 18.04% | 1,790 | 405 | 330 |
| `AUTHENTICATION_ANOMALY` | 1,887 | 13.48% | 1,292 | 275 | 320 |
| `NETWORK_ANOMALY` | 1,870 | 13.36% | 1,320 | 275 | 275 |
| `SUSPICIOUS_EHR_ACCESS` | 1,802 | 12.87% | 1,272 | 265 | 265 |
| `FILE_RANSOMWARE_ACTIVITY` | 2,040 | 14.57% | 1,440 | 300 | 300 |
| `MEDICAL_DEVICE_CONFIGURATION_ACTIVITY` | 1,870 | 13.36% | 1,320 | 275 | 275 |
| `SYSTEM_AVAILABILITY_INCIDENT` | 2,006 | 14.33% | 1,416 | 295 | 295 |

Normal is below the 22% planning target and file/availability are modestly above their 12–13% targets. This results from independently grouped mixed scenarios and was accepted rather than relabeling or copying rows. Every class is represented in every split.

## Scenario instances and event counts

| Family | Instances | Events |
|---|---:|---:|
| Benign operations | 18 | 360 |
| Benign maintenance | 18 | 360 |
| Authentication sequence | 35 | 1,720 |
| Network activity | 34 | 1,700 |
| EHR access | 34 | 1,700 |
| Ransomware progression | 68 | 4,080 |
| Medical-device configuration | 34 | 1,700 |
| System availability | 34 | 1,700 |
| Incomplete evidence | 17 | 340 |
| Conflicting evidence | 17 | 340 |
| **Total** | **309** | **14,000** |

Variation covers seed-derived times/weekdays, spacing, synthetic actors/assets/addresses, optional fields, severity, actions, event volume, and mixed incident stages. Hard negatives include isolated failed login, blocked authorized maintenance traffic, authorized high-volume EHR review, scheduled device change, scheduled restart, authorized bulk file change, benign malware-alert validation, and transient availability false alarm.

## Annotation and temporal behavior

Independent `ground_truth_event_role` metadata maps each generated event to one label through annotation rules. It is provenance-only. Unknown roles fail generation instead of becoming `NORMAL`. Six sequence observables use the closed trailing interval `[event_timestamp - window, event_timestamp]` and receive only history plus the current event; future events are not visible.

## Split and duplicate audit

- Train/validation scenario overlap: 0
- Train/test scenario overlap: 0
- Validation/test scenario overlap: 0
- All replay-lineage overlaps: 0
- Duplicate sample IDs: 0
- Duplicate source-event IDs: 0
- Exact duplicate raw observable+target records: 0
- Identical 40-value feature vectors: 2,100
- Cross-split identical feature-vector sets: train/validation 97; train/test 127; validation/test 24

Repeated feature vectors are retained because coarse model observables intentionally omit high-cardinality identifiers and legitimate routine/similar activity can therefore map to the same vector. No raw record, scenario group, replay group, source event, or sample is duplicated across the release.

## Leakage and shortcut audit

No feature contains target, annotation role/reason, scenario code/name, incident type, rule output, ground truth, or pretrained embedding. No preprocessing parameters were fitted.

Initial post-generation review found class-exclusive risks in file/malware and availability indicators. Benign counterexamples were added, and a whole-word fix prevented `unscheduled` from being misread as `scheduled`. The corrected audit has zero deterministic single-label features among seven high-risk indicators. Dominant-label ratios remain 85.85%–93.13% for several indicators, reflecting controlled synthetic templates; Phase 4/5 must preserve this warning and avoid claiming real-world generalization. No classifier was trained for this audit.

## SHA-256 integrity

| Artifact | SHA-256 |
|---|---|
| Raw dataset | `e1f0e21f704bae7bd0e200ddb244ca157fd026e814fbfdb36a9c13f5b49c4ada` |
| Train split | `c082a164d9121690b2c79277b97cbb272903cdd6d9d9723fc88c9700084a4477` |
| Validation split | `5e23036143f73fa9c1854c367adad91a7bcabac3428ac5c2005ed0428cc027f6` |
| Test split | `2d7754fbd2b21a1d9eb07657a986886aa8a83e764ab9181a54d90ed97fa65757` |
| Feature schema | `eca9336c5c80f95f57ab0eaf51564d6ffb865c658aed5481813cc2c1c0ad88c4` |
| Label map | `4a028ae7e44711df69b9553ec7cb76c3f4fcf91f8c7fb93bcda10f4200ac6c51` |
| Scenario schema | `e1a19c84467be13f76211ff5c9fc55f453258801a4f32a2c6348f3387b0bb35e` |
| Dataset schema v1.1 | `89ba06ada8c4dbda161ae4c9dfe3993915c41d636c197e9b016c4374af621642` |

The manifest is not self-hashed, avoiding a circular digest. Statistics and hashes were generated from the actual output files.

## Limitations

This dataset is templated, internally synthetic, not real prevalence, and not independently externally validated. High-risk semantic indicators remain strongly correlated with their designed labels despite hard negatives. Identical coarse feature vectors occur legitimately. Phase 3 creates neither fitted preprocessing nor model evidence, predictions, accuracy, F1, or real-world validity.
