# MFAI-Core v1 Model Card

## Model name and version

MFAI-Core Optimized Candidate v1, release 1.0.0; candidate A4; architecture `[40, 24, 12, 7]` with 1375 trainable parameters.

## Intended purpose

Local, deterministic investigator assistance for classifying structured, synthetic MedForensics security-event features. Outputs may prioritize review and provide model-behavior explanations.

## Not intended for

Clinical diagnosis, treatment, patient-safety decisions, autonomous security action, identity attribution, guilt, intent, negligence, legal conclusions, or forensic proof. It is not validated for deployment on real hospital data.

## Architecture and implementation

A from-scratch NumPy multilayer perceptron: 40 inputs, hidden layers 24 and 12, and 7 logits. Training, backpropagation, loss, metrics, and explanations were implemented locally without pretrained weights, hosted model APIs, or deep-learning frameworks.

## Data and evaluation

The model was trained and evaluated only on versioned synthetic data. The locked test partition contains 2060 records. The one-time final evaluation produced accuracy 1.000000, macro-precision 1.000000, macro-recall 1.000000, macro-F1 1.000000, weighted-F1 1.000000, and cross-entropy 0.000074632826. Calibration was not fitted; softmax values are model scores, not automatically calibrated probabilities.

| Class | Support | Precision | Recall | F1 |
|---|---:|---:|---:|---:|
| NORMAL | 330 | 1.000 | 1.000 | 1.000 |
| AUTHENTICATION_ANOMALY | 320 | 1.000 | 1.000 | 1.000 |
| NETWORK_ANOMALY | 275 | 1.000 | 1.000 | 1.000 |
| SUSPICIOUS_EHR_ACCESS | 265 | 1.000 | 1.000 | 1.000 |
| FILE_RANSOMWARE_ACTIVITY | 300 | 1.000 | 1.000 | 1.000 |
| MEDICAL_DEVICE_CONFIGURATION_ACTIVITY | 275 | 1.000 | 1.000 | 1.000 |
| SYSTEM_AVAILABILITY_INCIDENT | 295 | 1.000 | 1.000 | 1.000 |

## Limitations

Perfect in-distribution synthetic performance is plausible because the generator deliberately encodes separable observable patterns; it does not establish external validity. Generator assumptions, synthetic shortcut structure, distribution shift, unseen workflows, field missingness, adversarial behavior, and institutional variation can materially reduce performance. Human review and independent real-world validation are required.

## Integrity

Weights SHA-256: `00707600dc979450ce63a2faead606bb5f10f18a0a5e33b0c74d40975f3603e4`. First locked-test access: `2026-08-24T13:42:23.830576Z`. Model modified after access: `false`.
