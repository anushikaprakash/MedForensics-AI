# MFAI Validation Evaluation Report v1

## 1. Objective

Phase 10 scientifically evaluates the frozen Phase 9 MFAI-Core candidate. It performs inference and diagnostics only; it does not teach, tune, calibrate, or update the model.

## 2. Model provenance

The `1.0.0-phase9-candidate` model was trained from random initialization using only our synthetic dataset, NumPy, and our own forward, loss, backpropagation, optimizer, and metric implementations. Its evaluated architecture is 40 → 32 → 16 → 7 and its SHA-256 weight hash is `03c240441fc001a6591de33b3c8240a36e729d3d4c4842b010c9ff1d74ca8fe3`.

## 3. Evaluation dataset

TRAIN (9,850 samples) is used only to recompute frozen-candidate train metrics for the train–validation gap. VALIDATION (2,090 samples) is the sole Phase 10 diagnostic partition. Raw synthetic VALIDATION provenance is used only for offline analysis and is not a model input.

## 4. Locked test policy

The locked final test set was not used for inference, metric calculation, tuning, calibration, or error analysis in Phase 10.

## 5. Overall validation metrics

Validation loss is `6.6720330957e-05`; accuracy `1`; macro precision `1`; macro recall `1`; macro F1 `1`; weighted F1 `1`. All differences from stored Phase 9 metrics are within the frozen `1e-12` tolerance: `True`.

## 6. Per-class performance

| Class | Support | TP | FP | FN | TN | Precision | Recall | F1 | FPR | FNR |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `NORMAL` | 405 | 405 | 0 | 0 | 1685 | 1.000000 | 1.000000 | 1.000000 | 0.000000 | 0.000000 |
| `AUTHENTICATION_ANOMALY` | 275 | 275 | 0 | 0 | 1815 | 1.000000 | 1.000000 | 1.000000 | 0.000000 | 0.000000 |
| `NETWORK_ANOMALY` | 275 | 275 | 0 | 0 | 1815 | 1.000000 | 1.000000 | 1.000000 | 0.000000 | 0.000000 |
| `SUSPICIOUS_EHR_ACCESS` | 265 | 265 | 0 | 0 | 1825 | 1.000000 | 1.000000 | 1.000000 | 0.000000 | 0.000000 |
| `FILE_RANSOMWARE_ACTIVITY` | 300 | 300 | 0 | 0 | 1790 | 1.000000 | 1.000000 | 1.000000 | 0.000000 | 0.000000 |
| `MEDICAL_DEVICE_CONFIGURATION_ACTIVITY` | 275 | 275 | 0 | 0 | 1815 | 1.000000 | 1.000000 | 1.000000 | 0.000000 | 0.000000 |
| `SYSTEM_AVAILABILITY_INCIDENT` | 295 | 295 | 0 | 0 | 1795 | 1.000000 | 1.000000 | 1.000000 | 0.000000 | 0.000000 |

All classes tie on precision, recall, and F1. This is reported as a tie, not as a uniquely “best” class.

## 7. Confusion matrix

Rows are true labels and columns are predicted labels, in canonical class-ID order 0–6.

| 0 | 1 | 2 | 3 | 4 | 5 | 6 |
|---:|---:|---:|---:|---:|---:|---:|
| 405 | 0 | 0 | 0 | 0 | 0 | 0 |
| 0 | 275 | 0 | 0 | 0 | 0 | 0 |
| 0 | 0 | 275 | 0 | 0 | 0 | 0 |
| 0 | 0 | 0 | 265 | 0 | 0 | 0 |
| 0 | 0 | 0 | 0 | 300 | 0 | 0 |
| 0 | 0 | 0 | 0 | 0 | 275 | 0 |
| 0 | 0 | 0 | 0 | 0 | 0 | 295 |

## 8. Major confusion pairs

No off-diagonal validation confusion pairs occurred.

## 9. False-negative analysis

- `AUTHENTICATION_ANOMALY`: 0 FN; rate 0.000000; most common wrong class none; predicted NORMAL 0.
- `NETWORK_ANOMALY`: 0 FN; rate 0.000000; most common wrong class none; predicted NORMAL 0.
- `SUSPICIOUS_EHR_ACCESS`: 0 FN; rate 0.000000; most common wrong class none; predicted NORMAL 0.
- `FILE_RANSOMWARE_ACTIVITY`: 0 FN; rate 0.000000; most common wrong class none; predicted NORMAL 0.
- `MEDICAL_DEVICE_CONFIGURATION_ACTIVITY`: 0 FN; rate 0.000000; most common wrong class none; predicted NORMAL 0.
- `SYSTEM_AVAILABILITY_INCIDENT`: 0 FN; rate 0.000000; most common wrong class none; predicted NORMAL 0.

These are synthetic validation outcomes and are not evidence of real-world harm.

## 10. False-positive analysis

There are 405 NORMAL samples, 0 NORMAL→suspicious predictions, and a NORMAL false-alarm rate of 0.000000. The most frequent suspicious false alarm is none.

## 11. Hard-negative behavior

The explicit synthetic `hard_negative` role contains 185 validation samples. PROVENANCE IS NOT A MODEL INPUT.

- `alert_validation`: 25 samples; 25 correct NORMAL; 0 false positives (0.0000%).
- `bulk_file_change`: 24 samples; 24 correct NORMAL; 0 false positives (0.0000%).
- `bulk_record_view`: 29 samples; 29 correct NORMAL; 0 false positives (0.0000%).
- `config_change`: 20 samples; 20 correct NORMAL; 0 false positives (0.0000%).
- `connection_blocked`: 19 samples; 19 correct NORMAL; 0 false positives (0.0000%).
- `login_failed`: 17 samples; 17 correct NORMAL; 0 false positives (0.0000%).
- `scheduled_restart`: 29 samples; 29 correct NORMAL; 0 false positives (0.0000%).
- `service_unavailable`: 22 samples; 22 correct NORMAL; 0 false positives (0.0000%).

## 12. Confidence diagnostics

Correct top scores: mean 0.999933303016, median 0.999973813795. Incorrect top scores: mean N/A (no samples), median N/A (no samples). Overall range: 0.994768138739–0.999999999994. Correct margins: mean 0.999884574885, median 0.999958096817; incorrect margins are unavailable because there were no errors. Low-margin frequency below 0.1: 0.000000.

| Fixed bin | Count | Correct | Incorrect | Mean top score | Empirical accuracy | Gap |
|---|---:|---:|---:|---:|---:|---:|
| [0.0, 0.5) | 0 | 0 | 0 | N/A (no samples) | N/A (no samples) | N/A (no samples) |
| [0.5, 0.6) | 0 | 0 | 0 | N/A (no samples) | N/A (no samples) | N/A (no samples) |
| [0.6, 0.7) | 0 | 0 | 0 | N/A (no samples) | N/A (no samples) | N/A (no samples) |
| [0.7, 0.8) | 0 | 0 | 0 | N/A (no samples) | N/A (no samples) | N/A (no samples) |
| [0.8, 0.9) | 0 | 0 | 0 | N/A (no samples) | N/A (no samples) | N/A (no samples) |
| [0.9, 1.0] | 2090 | 2090 | 0 | 0.999933303016 | 1 | 6.66969838271e-05 |

Validation ECE is `6.66969838271e-05`. This is a diagnostic of softmax-score behavior; softmax scores are not automatically calibrated probabilities and no calibration fitting occurred.

## 13. High-confidence errors

None; the candidate made zero validation errors.

## 14. Baseline comparison

All values use VALIDATION only. Frozen Phase 5 baselines were loaded and were not retrained.

| Metric | Majority | Linear Softmax | MFAI-Core |
|---|---:|---:|---:|
| Accuracy | 0.193780 | 0.990431 | 1.000000 |
| Macro Precision | 0.027683 | 0.990424 | 1.000000 |
| Macro Recall | 0.142857 | 0.992945 | 1.000000 |
| Macro F1 | 0.046378 | 0.991508 | 1.000000 |
| Weighted F1 | 0.062911 | 0.990398 | 1.000000 |

The detailed artifact also reports all seven per-class precision, recall, and F1 differences and uses absolute F1 difference < 0.005 for “essentially unchanged.”

## 15. Train-validation gap

Train/validation accuracy: 1/1 (gap 0). Train/validation macro F1: 1/1 (gap 0). Train/validation loss: 5.89082015531e-05/6.6720330957e-05 (gap 7.8121294039e-06). The classification gaps are zero and losses are close; this suggests no visible divergence on these internal synthetic partitions, but one run cannot establish generalization.

## 16. Operational subgroup analysis

These are operational subsets of synthetic cybersecurity events, not human demographic groups.

| Feature | Subgroup | N | Accuracy | Macro F1 | Error rate |
|---|---|---:|---:|---:|---:|
| `after_hours` | normal_hours | 1489 | 1 | 1 | 0 |
| `after_hours` | after_hours | 601 | 1 | 1 | 0 |
| `weekend` | weekday | 1424 | 1 | 1 | 0 |
| `weekend` | weekend | 666 | 1 | 1 | 0 |
| `ip_is_private` | non_private_or_absent_ip | 641 | 1 | 0.428571428571 | 0 |
| `ip_is_private` | private_ip | 1449 | 1 | 0.714285714286 | 0 |
| `scheduled_authorized_context` | not_scheduled_authorized | 1852 | 1 | 1 | 0 |
| `scheduled_authorized_context` | scheduled_authorized | 238 | 1 | 0.142857142857 | 0 |

Subset macro F1 is calculated over all seven canonical classes. Where a subset contains fewer classes, absent classes contribute zero under the established metric policy; therefore accuracy, error rate, class coverage, and the machine-readable warning must be read alongside macro F1.

## 17. Shortcut-risk observations

| Feature | Subset | N | Accuracy | Macro F1 | Error rate |
|---|---|---:|---:|---:|---:|
| `authentication_failure_indicator` | authentication_failure_indicator_absent | 1813 | 1 | 1 | 0 |
| `authentication_failure_indicator` | authentication_failure_indicator_present | 277 | 1 | 0.285714285714 | 0 |
| `connection_blocked_indicator` | connection_blocked_indicator_absent | 1796 | 1 | 0.857142857143 | 0 |
| `connection_blocked_indicator` | connection_blocked_indicator_present | 294 | 1 | 0.285714285714 | 0 |
| `category_ehr_access` | category_ehr_access_absent | 1781 | 1 | 0.857142857143 | 0 |
| `category_ehr_access` | category_ehr_access_present | 309 | 1 | 0.285714285714 | 0 |
| `category_file_activity` | category_file_activity_absent | 1786 | 1 | 1 | 0 |
| `category_file_activity` | category_file_activity_present | 304 | 1 | 0.285714285714 | 0 |
| `category_malware` | category_malware_absent | 2045 | 1 | 1 | 0 |
| `category_malware` | category_malware_present | 45 | 1 | 0.285714285714 | 0 |
| `configuration_change_indicator` | configuration_change_indicator_absent | 1795 | 1 | 0.857142857143 | 0 |
| `configuration_change_indicator` | configuration_change_indicator_present | 295 | 1 | 0.285714285714 | 0 |
| `availability_failure_indicator` | availability_failure_indicator_absent | 1773 | 1 | 0.857142857143 | 0 |
| `availability_failure_indicator` | availability_failure_indicator_present | 317 | 1 | 0.285714285714 | 0 |

Accuracy did not collapse on any reported absent/present subset. Lower subset macro-F1 values reflect incomplete class coverage under the seven-class averaging policy, not observed errors. This is observational only and does not demonstrate causality or robust real-world behavior; perfect internal results remain a strong synthetic-template/shortcut-risk warning.

## 18. Limitations

- The dataset is synthetic, templated, and has limited scenario families.
- Softmax scores are not automatically calibrated probabilities.
- Only one trained architecture and configuration have been evaluated so far.
- Validation findings can influence future experiments, so the final test remains locked.
- Perfect internal performance may reflect generator regularities and feature-label shortcuts.
- Model output is investigator assistance only, not an autonomous forensic conclusion.
- No clinical, patient-safety, legal, real-hospital, or real-world validity conclusion is supported.

## 19. Next phase

Phase 11 may perform a small, controlled, predefined hyperparameter/architecture experiment using TRAIN and VALIDATION only, after explicit authorization. Phase 10 does not begin that experiment.

## How I can explain Phase 10 to my professor

Phase 9 taught the network. Phase 10 does not teach it anything new. I freeze the trained weights and study how well the model behaves on validation data it did not use for parameter updates. I examine the confusion matrix, false positives, false negatives, confidence scores, and class-specific performance. This shows where the model succeeds and where it fails before I perform controlled model experiments.
