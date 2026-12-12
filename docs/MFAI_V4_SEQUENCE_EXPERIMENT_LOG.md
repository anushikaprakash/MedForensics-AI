# MFAI-Core v4 Sequence Intelligence experiment log

Status: **ACTIVE RESEARCH — NOT PROMOTED**

This log records the separately versioned MFAI-Core v4 sequence research required by the 2026-10-10 protocol. MFAI-Core v3 remains the frozen event-level baseline and must not be retrained, renamed, or overwritten.

## Safety checkpoint — 2026-10-10

- Restoration commit: `d145d7e88bb3c93e7e1c34ac0164bf73fa90af8b`
- Pre-checkpoint commit: `1efceebb564a084807da8c9e35d6fa27c514fb6a`
- V3 release: `MFAI-Core v3.0.0 final research build`
- V3 model identity SHA-256: `e331531e9a9660491ef5fa28acfd1e90f5f2d64e00d5b13e571796d601d237d7`
- V3 release files verified: 18 of 18; hash mismatches: 0
- V3 locked-test access/evaluation count: 1/1 (historical immutable result)
- V3 post-test tuning: `NONE`
- Focused baseline tests: 65 passed, 0 failed
- Approved UI tree fingerprint at checkpoint: `59634c9b333c466927c3ad8f81188ae48c4a6eef`
- Frontend change policy for this work: `app/templates/`, `app/static/`, presentation JavaScript, images, navigation, layout, and CSS are frozen.

## Reproduced V3 baseline

Source: sealed `self_ai/v3/phase5/LOCKED_TEST_FINAL_REPORT.json`; confusion-matrix rows are true labels and columns are predicted labels.

- Sample count: 4,800
- NORMAL support: 1,920
- NORMAL true positives: 1,252
- NORMAL recall: `1252 / 1920 = 0.6520833333` (65.21%)
- Protocol's NORMAL false-positive behavior (false-negative rate on true NORMAL rows): `668 / 1920 = 0.3479166667` (34.79%)
- Accuracy: 0.8535416667
- Macro precision: 0.8516086510
- Macro recall / balanced accuracy: 0.9398809524
- Macro F1: 0.8803142128

Per-class sealed metrics:

| Class | Precision | Recall | F1 | Support |
|---|---:|---:|---:|---:|
| NORMAL | 0.972805 | 0.652083 | 0.780792 | 1,920 |
| AUTHENTICATION_ANOMALY | 0.919231 | 0.995833 | 0.956000 | 480 |
| NETWORK_ANOMALY | 0.698198 | 0.968750 | 0.811518 | 480 |
| SUSPICIOUS_EHR_ACCESS | 0.970588 | 0.962500 | 0.966527 | 480 |
| FILE_RANSOMWARE_ACTIVITY | 1.000000 | 1.000000 | 1.000000 | 480 |
| MEDICAL_DEVICE_CONFIGURATION_ACTIVITY | 0.699708 | 1.000000 | 0.823328 | 480 |
| SYSTEM_AVAILABILITY_INCIDENT | 0.700730 | 1.000000 | 0.824034 | 480 |

## Experiment rules

- TRAIN_V4 and VALIDATION_V4 may be used for fitting and selection.
- ROBUSTNESS_V4 is diagnostic only.
- LOCKED_TEST_V4 labels remain inaccessible until the selected candidate, preprocessing, sequence policy, thresholds, class mapping, and calibration are frozen and hashed.
- External LANL and local Juice Shop labels/data remain outside model selection until the first blind evaluation is recorded.
- Dataset origin is provenance only and is never a model feature.
- Every candidate starts from deterministic random initialization; no pretrained checkpoint or embedding is permitted.
- Any failure to meet the requested metrics will be reported as a research result, not hidden or relabeled.

## Experiment chronology

### Dataset v4 and leakage audit

- TRAIN_V4: 1,400 sequences.
- VALIDATION_V4: 420 sequences.
- ROBUSTNESS_V4: 280 sequences.
- LOCKED_TEST_V4: 420 sequences; labels stored separately from the public feature archive.
- Independent seeds and scenario/run/actor/host/source/session namespaces were used for every partition.
- Cross-partition overlap audit: passed; all protected-group overlaps were zero.
- Dataset-origin feature present: no.

### Validation-only architecture comparison

All candidates used hidden size 12, 28 epochs, batch size 64, the same 53-feature sequence representation, the same partitions, and seeded random initialization. No pretrained weights were used.

| Model | Params | NORMAL recall | Macro F1 | Balanced accuracy | Anomaly macro recall | Correlation F1 | False merge | False split |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| LSTM | 3,311 | 0.9667 | 0.9788 | 0.9786 | 0.9806 | 0.9231 | 1.0000 | 0.0000 |
| GRU | 2,519 | 0.9667 | 0.9811 | 0.9810 | 0.9833 | 0.9803 | 0.0333 | 0.0333 |
| TCN | 2,507 | 1.0000 | 0.7932 | 0.8095 | 0.7778 | 0.9231 | 1.0000 | 0.0000 |
| Transformer Encoder | 1,979 | 0.9833 | 0.5701 | 0.5810 | 0.5139 | 0.9717 | 0.0500 | 0.0472 |

Decision: GRU won on validation-only multi-objective ranking. The TCN's NORMAL recall did not justify its precision/anomaly collapse, and the Transformer seven-class head was substantially weaker.

### Freeze and one-time locked evaluation

- Frozen model: GRU, 2,519 parameters.
- Model hash: `bca234607fefcd643f87e6e40500d59bf3892405a3608df2c91f0306afc844ce`.
- Sequence policy: 15-minute relationship window, maximum 32 events.
- Locked access/evaluation: 1/1 after freeze; used for selection: no; post-test tuning: none.
- LOCKED_TEST_V4: NORMAL recall 1.0000; NORMAL false-positive behavior 0.0000; macro F1 0.9952; balanced accuracy 0.9952.
- Correlation P/R/F1: 0.9971 / 0.9694 / 0.9831.
- Event-membership F1: 0.9134; false merge 0.0167; false split 0.0306.
- Median time to detection: six events, estimated at 120 seconds.

### External blind evaluation

- LANL: 8 MiB WLS day-01 prefix, 8,000 parsed records, 2,405 selected successful authentication/logoff events, 80 sequences, 59 users, and 1,476 hosts.
- LANL initial result: NORMAL recall 0.0000; false-positive rate 1.0000; 85% authentication anomaly and 15% network anomaly.
- OWASP Juice Shop: official v20.2.0 local release; 10 independent sessions and 91 events.
- Juice Shop result: attack-chain recall 1.0000 on six suspicious/unusual sessions, but NORMAL sequence recall 0.0000 on four normal sessions.
- External data used for training or selection: no.
- Retraining or threshold changes after blind result: none.

Decision: synthetic locked-test success did not generalize. The candidate is not promoted. Final verdict: **MFAI-CORE V4 REQUIRES FURTHER RESEARCH**.

### Final implementation and regression verification — 2026-10-11

- Focused V3/V4 sequence, persistence, migration, shell-compatibility, and connected-workflow checks: 15 passed.
- Clean full repository regression from a non-synced temporary root: 2,138 passed, 1 skipped, 1 pre-existing SQLAlchemy identity-map warning, 0 failed in 1,607.63 seconds.
- Alembic head: `m29a20261010`.
- `git diff --check`: passed (line-ending conversion notices only).
- Approved frontend diff relative to the restoration commit: none in `app/templates/` or `app/static/`.
- MFAI-Core v3 recorded model identity remains `e331531e9a9660491ef5fa28acfd1e90f5f2d64e00d5b13e571796d601d237d7`.
- MFAI-Core v4 frozen model identity remains `bca234607fefcd643f87e6e40500d59bf3892405a3608df2c91f0306afc844ce`; frozen weights SHA-256 is `f007068238d12e693e8fad26bc41e12fc256a248200ca9901526407f514b37d5`.
- No V4 route, page, template, stylesheet, image, navigation item, or presentation JavaScript was introduced.
