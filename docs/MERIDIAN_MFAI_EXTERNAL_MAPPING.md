# Meridian → MFAI-Core v1 external evaluation mapping

Mapping version: `1.0.0`. This mapping is evaluation-only and is never supplied
to inference or stored in MedForensics evidence.

| Meridian scenario | Evaluation treatment |
|---|---|
| `SCN-NORMAL-001` | All events map to `NORMAL`. |
| `SCN-CREDENTIAL-001` | Injected authentication/context actions map to `AUTHENTICATION_ANOMALY`; ordinary background events map to `NORMAL`. |
| `SCN-NETWORK-001` | Injected connection/policy actions map to `NETWORK_ANOMALY`; ordinary background events map to `NORMAL`. |
| `SCN-EHR-ACCESS-001` | Injected session/EHR actions map to `SUSPICIOUS_EHR_ACCESS`; ordinary background events map to `NORMAL`. |
| `SCN-RANSOMWARE-001` | Mixed event mapping: authentication actions → class 1, unusual connection → class 2, file actions → class 4, service/availability actions → class 6, background → `NORMAL`. |
| `SCN-DEVICE-001` | Injected management/configuration/integrity/security-alert actions map to `MEDICAL_DEVICE_CONFIGURATION_ACTIVITY`; background events map to `NORMAL`. |
| `SCN-AMBIGUOUS-001` | `AMBIGUOUS`; excluded from clean seven-class metrics and reported qualitatively. |
| `SCN-INSIDER-001` | `OUT_OF_TAXONOMY`; no guilt/intent class exists. Not run in evaluation v1. |
| `SCN-EXFILTRATION-001` | `OUT_OF_TAXONOMY`; no exfiltration class exists. Not run in evaluation v1. |
| `SCN-CONFLICT-001` | `AMBIGUOUS`; no single clean target. Not run in evaluation v1. |

Targets are attached only after each prediction. The fixed seeds are `101`,
`202`, and `303`; no fitting, tuning, selection, or retraining is permitted.
