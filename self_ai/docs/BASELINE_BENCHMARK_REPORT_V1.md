# MFAI-Core Baseline Benchmark Report v1

```text
PHASE 5 STATUS: PASS
```

## 1. Objective

Establish transparent reference performance before the future nonlinear MFAI-Core neural network. The majority predictor is a trivial reference; the linear-softmax classifier is a trainable, from-scratch linear boundary with no hidden layer.

## 2. Dataset

Dataset v1.0.0 provides 9,850 training rows and 2,090 validation rows, each with 40 features and one of seven canonical labels.

## 3. Locked-test policy

The final test set was not used for baseline fitting, tuning, model selection, or performance evaluation in Phase 5. Its file hash and X shape were verified only; test labels were not read.

## 4. Majority baseline

The majority class is `NORMAL` (ID 0), derived from training labels only: 1790 of 9,850 rows (18.172589%). Validation accuracy is 0.193780, macro precision 0.027683, macro recall 0.142857, macro F1 0.046378, and weighted F1 0.062911.

## 5. Linear softmax baseline

```text
40 inputs -> linear transformation -> 7 logits -> stable softmax
```

There are 280 trainable weights and 7 trainable biases (287 parameters total), with zero hidden layers.

## 6. Mathematics

The implementation explicitly computes `Z = XW + b`; row-wise stabilized softmax; protected multiclass cross-entropy; `dZ = (P - Y) / N`; `dW = X.T @ dZ`; `db = sum(dZ, axis=0)`; and plain gradient descent updates `W -= learning_rate * dW`, `b -= learning_rate * db`.

## 7. Predefined experiments

The complete candidate set was written before execution. All candidates used seed 260816, local `Normal(0, 0.01)` weight initialization, zero biases, full-batch gradient descent, and no early stopping.

| Candidate | LR | Requested epochs | Completed | Training loss | Validation loss | Training accuracy | Validation accuracy | Validation macro F1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `linear-lr-0.1-e250` | 0.1 | 250 | 250 | 0.228596044 | 0.233060729 | 0.987919 | 0.990431 | 0.991508 |
| `linear-lr-0.05-e250` | 0.05 | 250 | 250 | 0.436898161 | 0.447449578 | 0.981726 | 0.986603 | 0.988000 |
| `linear-lr-0.01-e250` | 0.01 | 250 | 250 | 1.311673168 | 1.322827516 | 0.977462 | 0.980383 | 0.982211 |

## 8. Selected configuration

Selected `linear-lr-0.1-e250`: learning rate 0.1, 250 completed epochs. The rule fixed before execution was highest validation macro F1, then lowest validation cross-entropy, then fewer epochs, then declaration order.

## 9. Benchmark comparison

| Metric | Majority | Linear Softmax |
|---|---:|---:|
| Accuracy | 0.193780 | 0.990431 |
| Macro precision | 0.027683 | 0.990424 |
| Macro recall | 0.142857 | 0.992945 |
| Macro F1 | 0.046378 | 0.991508 |
| Weighted F1 | 0.062911 | 0.990398 |

### Linear validation confusion matrix

Rows are true labels; columns are predicted labels.

| True \ Predicted | NORMAL | AUTHENTICATION_ANOMALY | NETWORK_ANOMALY | SUSPICIOUS_EHR_ACCESS | FILE_RANSOMWARE_ACTIVITY | MEDICAL_DEVICE_CONFIGURATION_ACTIVITY | SYSTEM_AVAILABILITY_INCIDENT |
|---|---:|---:|---:|---:|---:|---:|---:|
| NORMAL | 385 | 7 | 0 | 0 | 0 | 0 | 13 |
| AUTHENTICATION_ANOMALY | 0 | 275 | 0 | 0 | 0 | 0 | 0 |
| NETWORK_ANOMALY | 0 | 0 | 275 | 0 | 0 | 0 | 0 |
| SUSPICIOUS_EHR_ACCESS | 0 | 0 | 0 | 265 | 0 | 0 | 0 |
| FILE_RANSOMWARE_ACTIVITY | 0 | 0 | 0 | 0 | 300 | 0 | 0 |
| MEDICAL_DEVICE_CONFIGURATION_ACTIVITY | 0 | 0 | 0 | 0 | 0 | 275 | 0 |
| SYSTEM_AVAILABILITY_INCIDENT | 0 | 0 | 0 | 0 | 0 | 0 | 295 |

### Linear validation per-class metrics

| ID | Label | Precision | Recall | F1 | Support | FPR | FNR |
|---:|---|---:|---:|---:|---:|---:|---:|
| 0 | `NORMAL` | 1.000000 | 0.950617 | 0.974684 | 405 | 0.000000 | 0.049383 |
| 1 | `AUTHENTICATION_ANOMALY` | 0.975177 | 1.000000 | 0.987433 | 275 | 0.003857 | 0.000000 |
| 2 | `NETWORK_ANOMALY` | 1.000000 | 1.000000 | 1.000000 | 275 | 0.000000 | 0.000000 |
| 3 | `SUSPICIOUS_EHR_ACCESS` | 1.000000 | 1.000000 | 1.000000 | 265 | 0.000000 | 0.000000 |
| 4 | `FILE_RANSOMWARE_ACTIVITY` | 1.000000 | 1.000000 | 1.000000 | 300 | 0.000000 | 0.000000 |
| 5 | `MEDICAL_DEVICE_CONFIGURATION_ACTIVITY` | 1.000000 | 1.000000 | 1.000000 | 275 | 0.000000 | 0.000000 |
| 6 | `SYSTEM_AVAILABILITY_INCIDENT` | 0.957792 | 1.000000 | 0.978441 | 295 | 0.007242 | 0.000000 |

### Gradient and reproducibility checks

The finite-difference check used epsilon 1e-05 and passed with maximum absolute error 1.46563317038e-11 against tolerance 1e-07. Repeating the selected run with the same seed reproduced identical weights, biases, history, validation predictions, metrics, and deterministic artifact hashes.

## 10. Limitations

The data are synthetic, templated, and not representative of real prevalence. Phase 3/4 found strong feature-label correlations, so high validation performance may reflect generator shortcuts. A linear boundary cannot model general nonlinear structure, sequence networks are absent, there are no hidden layers, and locked-test performance remains unevaluated. These results do not establish intelligence, real-hospital validity, clinical safety, forensic proof, or legal conclusions.

## 11. Next step

Phase 6 may begin the from-scratch neural-network mathematical foundation only after explicit authorization. Phase 5 does not implement the final MFAI-Core neural network.
