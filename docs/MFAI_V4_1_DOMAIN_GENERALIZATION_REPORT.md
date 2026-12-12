# MFAI-Core V4.1 Domain-Generalization Report

## Governance and frozen identity

- Model: MFAI-Core v4.1 Domain-Generalized Sequence Intelligence
- Frozen model hash: `07a23d991a51a088babc67b45dc29696956ea33d079230c25dd3ce3c038f386f`
- Parameters: 4,294
- Training: from-scratch GRU, domain-balanced batches, hard-normal sampling, exact domain-weighted sequence heads, nonlinear benign/anomaly gate
- Sequence contract: chronological, 15-minute relationship window, maximum 32 events
- Inputs: 39 bounded temporal/behavioral features; no source flag and no V3 probabilities
- OOD: training-feature-distance state with `IN_DISTRIBUTION`, `LOW_CONFIDENCE`, and `OUT_OF_DISTRIBUTION`
- Freeze manifest recorded zero final-holdout access. Final evaluation was run exactly once. Post-holdout tuning: none.

## Validation selected before freeze

Controlled combined validation achieved 85.47% normal recall, 14.53% normal error rate, 95.68% macro F1, 96.76% balanced accuracy, and 98.65% anomaly macro recall. Correlation precision/recall/F1 were 93.49%/99.77%/96.53%, with 17.44% false merge and 0.23% false split. Calibration ECE was 0.0639 and multiclass Brier score 0.1152.

External development subsets each reached 100% normal recall; Juice's supported attack recall was 100%. Meridian validation normal recall was only 64.29%, which was recorded before the freeze.

## One-time final results by domain

| Domain | Sequences | Normal recall | Normal error/FPR | Macro F1 | Supported attack recall | Correlation P/R/F1 | False merge / split |
|---|---:|---:|---:|---:|---:|---|---|
| Meridian internal locked | 490 | 8.57% | 91.43% | 81.15% | 98.33% anomaly macro recall | 89.34% / 99.76% / 94.26% | 71.43% / 0.24% |
| LANL final | 9 | 100.00% | 0.00% | 14.29%¹ | N/A, normal-only | 0 / 0 / 0, no positive chains | 0 / 0 |
| Juice Shop final | 24 | 100.00% | 0.00% | 42.86%¹ | 100.00% (12/12) | 75.00% / 100.00% / 85.71% | 33.33% / 0.00% |
| External combined | 33 | 100.00% | 0.00% | 42.86%¹ | 100.00% on supported Juice attacks | 75.00% / 100.00% / 85.71% | 19.05% / 0.00% |

¹ Macro F1 averages all seven governed classes even when a domain supports only NORMAL or NORMAL plus two anomaly classes. It must not be interpreted as performance on absent classes.

External combined calibration ECE is 0.1330 and multiclass Brier score is 0.1446. Mean inference latency was 0.0501 ms per external sequence in this local NumPy measurement.

## Confusion matrices

Rows are truth and columns are prediction in this order: NORMAL, AUTHENTICATION_ANOMALY, NETWORK_ANOMALY, SUSPICIOUS_EHR_ACCESS, FILE_RANSOMWARE_ACTIVITY, MEDICAL_DEVICE_CONFIGURATION_ACTIVITY, SYSTEM_AVAILABILITY_INCIDENT.

Meridian internal locked:

```text
[[ 6,  0, 22,  0, 17,  8, 17],
 [ 3, 67,  0,  0,  0,  0,  0],
 [ 2,  0, 68,  0,  0,  0,  0],
 [ 0,  0,  2, 68,  0,  0,  0],
 [ 0,  0,  0,  0, 70,  0,  0],
 [ 0,  0,  0,  0,  0, 70,  0],
 [ 0,  0,  0,  0,  0,  0, 70]]
```

LANL final:

```text
[[9, 0, 0, 0, 0, 0, 0]]
```

Juice Shop final:

```text
[[12, 0, 0, 0, 0, 0, 0],
 [ 0, 3, 0, 0, 0, 0, 0],
 [ 0, 0, 9, 0, 0, 0, 0]]
```

The dominant sealed error is not external NORMAL → NETWORK_ANOMALY anymore; it is Meridian NORMAL → NETWORK (22), FILE (17), SYSTEM (17), and DEVICE (8). This shows that benign internal sequences containing isolated high-salience indicators remain indistinguishable from attack chains to the frozen gate. The high internal false-merge rate independently confirms the same issue.

## OOD and uncertainty

Five development methods were compared: maximum softmax, entropy, Mahalanobis hidden distance, training-feature distance, and an energy proxy. Training-feature distance was selected using validation only. Against controlled impossible/permuted sequences it achieved 100% OOD TPR with 0.166% FPR. All final LANL and Juice sequences were considered in-distribution.

This controlled OOD result is not proof of real unseen-domain detection: the synthetic corruptions are far outside the feature range, and no third unseen domain was available. The detector correctly avoids creating an eighth attack class and preserves all seven class scores, but its real-world OOD claim remains limited.

## V3 / V4 / V4.1 comparison

| Model | Unit | Internal normal recall | External normal recall / FPR | Macro F1 | Correlation F1 | OOD | Local latency | Key limitation |
|---|---|---:|---|---:|---:|---|---:|---|
| MFAI V3 | event | 65.21% | not evaluated on these sequence holdouts | 88.03% | N/A | no | event-level path | no sequence correlation; high normal error |
| MFAI V4 | sequence | 100.00% | LANL 0%/100%; Juice 0%/100% | 99.52% controlled | 98.31% | no | 0.0344 ms | catastrophic synthetic-to-external shift |
| MFAI V4.1 | sequence | 8.57% sealed Meridian | LANL 100%/0%; Juice 100%/0% | 81.15% internal; 42.86% external¹ | 94.26% internal; 85.71% external | controlled range detector | 0.0501 ms external | external fix did not generalize back to sealed Meridian normals |

## Promotion decision

V4.1 satisfies the requested external normal target and detects all supported Juice attacks. It also preserves useful external correlation. It does **not** qualify for promotion because sealed Meridian normal recall collapses to 8.57%, internal false merges reach 71.43%, and OOD evidence is limited to controlled corruptions. V3 remains the production/investigation workflow model; V4 and V4.1 remain immutable research baselines.

**Verdict: MFAI DOMAIN-GENERALIZED SEQUENCE MODEL STILL REQUIRES RESEARCH.**
