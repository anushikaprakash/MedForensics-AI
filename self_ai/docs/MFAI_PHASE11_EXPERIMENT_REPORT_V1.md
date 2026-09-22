# MFAI-Core Phase 11 Controlled Experiment Report v1

## 1. Objective

Compare one preserved reference and six predeclared alternatives using TRAIN for parameter updates and VALIDATION for early stopping and candidate selection. This is controlled experimentation, not automated search or post-hoc tweaking.

## 2. Why experiments were selected

Phase 10 found A0 validation accuracy and macro F1 of 1.0, zero errors, correct classification of 185 hard negatives, and no classification gap. The experiment therefore tests sensitivity and parsimony rather than claiming to repair an observed defect. Learning rates 0.01/0.1, hidden widths 48/24 and 24/12, and batch sizes 32/128 each change one major factor relative to A0.

## 3. Locked-test policy

The locked final test partition was not loaded for inference, metrics, tuning, selection, error analysis, or confidence analysis. Repeated use of VALIDATION makes it part of development and is exactly why the final test remains locked.

## 4. Frozen baseline/reference

A0 is the unchanged Phase 9 `40 -> 32 -> 16 -> 7` candidate with 1,959 parameters, validation macro F1 1.0, validation loss `6.672033095699426e-05`, and weight hash `03c240441fc001a6591de33b3c8240a36e729d3d4c4842b010c9ff1d74ca8fe3`.

## 5. Predeclared candidate set

| ID | Architecture | LR | Batch | Max epochs | Patience | Init seed | Shuffle seed |
|---|---|---:|---:|---:|---:|---:|---:|
| A0 | `40 -> 32 -> 16 -> 7` | 0.05 | 64 | 300 | 30 | 260816 | 260816 |
| A1 | `40 -> 32 -> 16 -> 7` | 0.01 | 64 | 300 | 30 | 260816 | 260816 |
| A2 | `40 -> 32 -> 16 -> 7` | 0.1 | 64 | 300 | 30 | 260816 | 260816 |
| A3 | `40 -> 48 -> 24 -> 7` | 0.05 | 64 | 300 | 30 | 260816 | 260816 |
| A4 | `40 -> 24 -> 12 -> 7` | 0.05 | 64 | 300 | 30 | 260816 | 260816 |
| A5 | `40 -> 32 -> 16 -> 7` | 0.05 | 32 | 300 | 30 | 260816 | 260816 |
| A6 | `40 -> 32 -> 16 -> 7` | 0.05 | 128 | 300 | 30 | 260816 | 260816 |

## 6. Common experimental controls

All runs use Dataset v1, identical TRAIN/VALIDATION hashes, preprocessing state, feature order, labels, seed policy, He-normal initialization, our Phase 9 Dense/ReLU/softmax/cross-entropy/backpropagation/gradient-descent engine, patience 30, and minimum delta `1e-5`. Each new candidate starts independently from fresh random parameters; equal seeds do not imply equal arrays for differently shaped architectures.

## 7. Candidate results

| Candidate | Architecture | Parameters | LR | Batch | Epochs | Best epoch | Validation loss | Accuracy | Macro F1 | Weighted F1 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A0 | `40 -> 32 -> 16 -> 7` | 1959 | 0.05 | 64 | 282 | 252 | 6.6720330957e-05 | 1.000000 | 1.000000 | 1.000000 |
| A1 | `40 -> 32 -> 16 -> 7` | 1959 | 0.01 | 64 | 300 | 299 | 0.000365763887575 | 1.000000 | 1.000000 | 1.000000 |
| A2 | `40 -> 32 -> 16 -> 7` | 1959 | 0.1 | 64 | 212 | 182 | 4.36702796692e-05 | 1.000000 | 1.000000 | 1.000000 |
| A3 | `40 -> 48 -> 24 -> 7` | 3319 | 0.05 | 64 | 280 | 250 | 7.02461459218e-05 | 1.000000 | 1.000000 | 1.000000 |
| A4 | `40 -> 24 -> 12 -> 7` | 1375 | 0.05 | 64 | 282 | 252 | 6.67682270772e-05 | 1.000000 | 1.000000 | 1.000000 |
| A5 | `40 -> 32 -> 16 -> 7` | 1959 | 0.05 | 32 | 188 | 158 | 5.12692160146e-05 | 1.000000 | 1.000000 | 1.000000 |
| A6 | `40 -> 32 -> 16 -> 7` | 1959 | 0.05 | 128 | 300 | 299 | 0.000123128295118 | 1.000000 | 1.000000 | 1.000000 |

Macro F1—not accuracy alone—is the primary measure because it gives every canonical class equal weight.

## 8. Per-class comparison

| Class | A0 | A1 | A2 | A3 | A4 | A5 | A6 |
|---|---:|---:|---:|---:|---:|---:|---:|
| `NORMAL` | 1.000000 | 1.000000 | 1.000000 | 1.000000 | 1.000000 | 1.000000 | 1.000000 |
| `AUTHENTICATION_ANOMALY` | 1.000000 | 1.000000 | 1.000000 | 1.000000 | 1.000000 | 1.000000 | 1.000000 |
| `NETWORK_ANOMALY` | 1.000000 | 1.000000 | 1.000000 | 1.000000 | 1.000000 | 1.000000 | 1.000000 |
| `SUSPICIOUS_EHR_ACCESS` | 1.000000 | 1.000000 | 1.000000 | 1.000000 | 1.000000 | 1.000000 | 1.000000 |
| `FILE_RANSOMWARE_ACTIVITY` | 1.000000 | 1.000000 | 1.000000 | 1.000000 | 1.000000 | 1.000000 | 1.000000 |
| `MEDICAL_DEVICE_CONFIGURATION_ACTIVITY` | 1.000000 | 1.000000 | 1.000000 | 1.000000 | 1.000000 | 1.000000 | 1.000000 |
| `SYSTEM_AVAILABILITY_INCIDENT` | 1.000000 | 1.000000 | 1.000000 | 1.000000 | 1.000000 | 1.000000 | 1.000000 |

## 9. Error taxonomy

| Candidate | NORMAL → suspicious | Suspicious → NORMAL | Suspicious → wrong suspicious |
|---|---:|---:|---:|
| A0 | 0 | 0 | 0 |
| A1 | 0 | 0 | 0 |
| A2 | 0 | 0 | 0 |
| A3 | 0 | 0 | 0 |
| A4 | 0 | 0 | 0 |
| A5 | 0 | 0 | 0 |
| A6 | 0 | 0 | 0 |

## 10. Hard-negative comparison

Synthetic provenance is used for analysis only and is never a model input.

| Candidate | Hard negatives | Correct NORMAL | False positives |
|---|---:|---:|---:|
| A0 | 185 | 185 | 0 |
| A1 | 185 | 185 | 0 |
| A2 | 185 | 185 | 0 |
| A3 | 185 | 185 | 0 |
| A4 | 185 | 185 | 0 |
| A5 | 185 | 185 | 0 |
| A6 | 185 | 185 | 0 |

## 11. Overfitting analysis

| Candidate | Accuracy gap | Macro-F1 gap | Validation-minus-training loss |
|---|---:|---:|---:|
| A0 | 0 | 0 | 7.8121294039e-06 |
| A1 | 0 | 0 | 3.58903004582e-05 |
| A2 | 0 | 0 | 5.20076369721e-06 |
| A3 | 0 | 0 | 1.27854229942e-05 |
| A4 | 0 | 0 | 5.24471727127e-06 |
| A5 | 0 | 0 | 5.95335345559e-06 |
| A6 | 0 | 0 | 1.41389001903e-05 |

Small internal gaps are interpreted cautiously and do not establish external generalization.

## 12. Complexity comparison

The practically equivalent pool was `A0, A1, A2, A3, A4, A5, A6`. The policy then selected the fewest-parameter candidate. Additional capacity is not automatically preferable when macro F1 is practically equivalent.

## 13. Selected candidate

Selected `A4` with architecture `40 -> 24 -> 12 -> 7`, 1375 parameters, validation macro F1 `1.0`, and loss `6.67682270771508e-05`. The exact frozen rule was: highest validation macro F1; candidates within practical tolerance are equivalent; then fewest parameters; then lower validation loss; then stable candidate ID.

## 14. Reproducibility

Selected-candidate repeat status: `True`. History `True`, best epoch `True`, stopping epoch `True`, weights `True`, validation predictions `True`, metrics `True`, and deterministic core artifact hashes `True`.

## 15. Limitations

- Dataset v1 is synthetic and templated with documented shortcut risk.
- Only six new candidates and one primary seed were examined.
- VALIDATION was reused across candidates and is now part of model development.
- The locked final test remains untouched.
- Softmax scores are not necessarily calibrated probabilities.
- The promoted artifact is an optimized research candidate, not a final production release.
- No clinical, legal, forensic-proof, or real-hospital validity claim is supported.

## How I can explain Phase 11 to my professor

I did not randomly keep changing the model until the accuracy looked good. I first defined a small set of experiments and a fixed selection rule. Each candidate started from new random weights and was trained using the same training dataset. I compared them only on validation data. The final test set remained untouched so that later we can measure the chosen model fairly on data that never influenced development.
