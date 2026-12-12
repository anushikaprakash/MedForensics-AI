# MFAI Final Normal-Recall Correction

Status: **frozen final correction; no further model generation authorized**

This correction is limited to the two blockers identified after MFAI V4.2. It does not replace, retrain, or overwrite V3, V4, V4.1, or V4.2, and it does not change the application UI. The frozen V4.2 GRU remains the seven-class sequence encoder; only a development-selected normal/suspicious gate and a separately selected correlation layer are added.

## Development-only failure analysis

The immutable V4.2 baseline had 60.00% worst-domain normal recall. On the Meridian development validation partition, 28 legitimate sequences were classified as suspicious. The complete per-sequence record is in `self_ai/final_mfai/research/meridian_false_positive_analysis.json`; it records predicted class, confidence, normal-gate output, sequence length, important mean/maximum feature channels, event categories, temporal density, relationship context, and the highest-density driving events.

Conceptual clustering found:

| Legitimate pattern | Count |
|---|---:|
| Authentication-heavy normal workflow | 16 |
| Normal network burst | 11 |
| System/service activity | 1 |

The dominant cause was authentication-heavy legitimate activity. More generally, the V4.2 gate saturated on short, dense, related activity containing high-salience authentication or network indicators even when the sequence was a legitimate workflow.

## Hard-normal expansion

Development-only hard normals were created from development train data, not from any historical or new final holdout. The new scenarios cover failed-login recovery, clinical-record bursts, clinician access bursts, authorized device configuration, authorized service restart, legitimate network volume, normal file operations, administrative maintenance, and mixed legitimate workflows. They have new sequence identifiers and bounded observable perturbations; they are not duplicated final scenarios.

## Gate comparison and selection

Selection maximized the minimum normal recall across Meridian, LANL, and Juice Shop, subject to anomaly macro recall remaining at least 80%. No final holdout participated.

| Candidate | Threshold | Worst-domain normal recall | Anomaly macro recall | Macro F1 |
|---|---:|---:|---:|---:|
| A — existing V4.2 Extra-Trees | 0.335 | 60.00% | 99.10% | 95.44% |
| B — calibrated Extra-Trees | 0.700 | **100.00%** | **98.20%** | **98.66%** |
| C — random-forest-style gate | 0.920 | 100.00% | 93.81% | 96.09% |
| D — logistic baseline | 0.290 | 62.86% | 98.01% | 95.05% |
| E — compact GRU binary gate | 0.585 | 64.29% | 98.87% | 95.84% |
| F — reduced domain-invariant gate | 0.830 | 100.00% | 77.34% | 77.00% |

Candidate B was selected because it tied for the best minimum domain normal recall while preserving substantially more anomaly recall and macro F1 than the other 100%-normal candidates. The selection was not based on average accuracy.

## Feature ablation

The requested development-only ablation tested same-session context, density, authentication indicators, source context, host/identity/IP activity, time delta, and healthcare category indicators. Removing healthcare-category indicators reached 100% normal recall but reduced anomaly macro recall to 75.34%, below the required floor. Removing event density reduced Meridian normal recall to 75.71%. Removing authentication indicators, host activity, identity activity, or IP activity improved normal recognition in their individual ablation fits, confirming that concentrated activity/context signals drove many false positives, but those groups also carry useful anomaly information.

The final feature set therefore remains all 39 bounded, causally computable V4.1 features. The correction changes calibration and cross-domain gate selection rather than deleting useful features blindly.

## Frozen development result

| Measure | Result |
|---|---:|
| Meridian normal recall | 100.00% |
| LANL normal recall | 100.00% |
| Juice normal recall | 100.00% |
| Worst-domain normal recall | 100.00% |
| Anomaly macro recall | 98.20% |
| Macro F1 | 98.66% |

The historical V4.2 baseline and all predecessor hashes remain immutable.
