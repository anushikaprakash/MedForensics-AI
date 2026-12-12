# Meridian external-style evaluation of frozen MFAI-Core v1

This evaluation is separate from the historical Dataset v1 locked test. No training, refitting, threshold tuning, or locked-test execution occurred.

- Runs: 19; packages: 19; artifacts: 114
- Normalized events: 985; scored: 936; excluded ambiguous: 49
- Accuracy: 0.935897; macro F1: 0.631873; weighted F1: 0.920932
- Normal false-positive rate: 0.000000 (0/135)
- Frozen release artifacts unchanged: True
- Out-of-training-range feature values: 628 of 39400

## Per-class results

| Class | Precision | Recall | F1 | Support |
|---|---:|---:|---:|---:|
| NORMAL | 0.960993 | 1.000000 | 0.980108 | 813 |
| AUTHENTICATION_ANOMALY | 0.900000 | 0.750000 | 0.818182 | 36 |
| NETWORK_ANOMALY | 0.000000 | 0.000000 | 0.000000 | 30 |
| SUSPICIOUS_EHR_ACCESS | 1.000000 | 0.375000 | 0.545455 | 24 |
| FILE_RANSOMWARE_ACTIVITY | 0.384615 | 1.000000 | 0.555556 | 15 |
| MEDICAL_DEVICE_CONFIGURATION_ACTIVITY | 1.000000 | 0.750000 | 0.857143 | 12 |
| SYSTEM_AVAILABILITY_INCIDENT | 1.000000 | 0.500000 | 0.666667 | 6 |

## Domain shift and errors

Out-of-range features: `{"ehr_access_events_same_identity_10m": 56, "same_identity_auth_failures_15m": 28, "same_source_system_events_10m": 544}`. Error pairs:
`{"AUTHENTICATION_ANOMALY -> NORMAL": 9, "MEDICAL_DEVICE_CONFIGURATION_ACTIVITY -> NORMAL": 3, "NETWORK_ANOMALY -> FILE_RANSOMWARE_ACTIVITY": 21, "NETWORK_ANOMALY -> NORMAL": 9, "SUSPICIOUS_EHR_ACCESS -> AUTHENTICATION_ANOMALY": 3, "SUSPICIOUS_EHR_ACCESS -> NORMAL": 12, "SYSTEM_AVAILABILITY_INCIDENT -> FILE_RANSOMWARE_ACTIVITY": 3}`.
The largest failure is NETWORK_ANOMALY: no eligible network event was classified as that class;
21 were classified FILE_RANSOMWARE_ACTIVITY and 9 NORMAL. This is meaningful generator/domain shift.

## Ambiguous run

The 49 events from SCN-AMBIGUOUS-001 were excluded from standard metrics. Prediction distribution:
`{"AUTHENTICATION_ANOMALY": 2, "NORMAL": 46, "SYSTEM_AVAILABILITY_INCIDENT": 1}`. Deterministic rules produced no finding.

## Historical comparison

The recorded Dataset v1 locked-test accuracy/macro-F1/weighted-F1 are 1.0/1.0/1.0.
Those historical artifacts were read, not re-evaluated. Meridian results are a separate newer-generator evaluation.

Softmax outputs are uncalibrated model scores, not probabilities of truth, intent, guilt, causation, or harm.
