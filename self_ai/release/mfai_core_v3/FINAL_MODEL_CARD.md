# MFAI-Core v3 Final Model Card

## Identity and purpose

- Name/version: MFAI-Core 3.0.0 (`e331531e9a9660491ef5fa28acfd1e90f5f2d64e00d5b13e571796d601d237d7`)
- Purpose: local seven-class healthcare digital-forensic event triage and investigator support.
- Architecture: [41, 32, 16, 8, 7] fully connected network, ReLU hidden layers and softmax output; 2071 learned parameters.
- Training method: deterministic, from-scratch NumPy mini-batch gradient descent; no pretrained model or external AI API.

## Data and governance

Dataset v3.0.0 is wholly synthetic. TRAIN contains 24,200 rows, VALIDATION 6,400, ROBUSTNESS 3,200, and LOCKED_TEST 4,800. TRAIN alone fitted preprocessing and weights. VALIDATION selected the candidate, calibrated temperature, and set the confidence threshold. ROBUSTNESS was diagnostic. LOCKED_TEST was accessed and evaluated exactly once after freeze; access/evaluation counts are 1/1 and post-test tuning is NONE. The class distribution is 40% NORMAL and 10% for each of six anomaly classes in validation/locked/robustness; TRAIN contains 9,800 NORMAL and 2,400 of each anomaly.

## Inputs and outputs

The frozen contract contains 41 causal/runtime-computable numeric features: time cycles, event type/presence indicators, corrected authorization/availability indicators, and trailing same-case context counts. It excludes truth labels, generator identifiers, semantic roles, future events, and severity one-hot shortcuts. Output contains seven calibrated scores, one selected class, a validation-derived confidence flag, and local feature-zeroing sensitivity descriptions. The explanation is associative, not causal.

## Recorded performance

- Validation: accuracy 0.8625, macro F1 0.8947, weighted F1 0.8650, normal FPR 0.3309.
- Robustness diagnostic: accuracy 0.9250, macro F1 0.9360, weighted F1 0.9262, normal FPR 0.1250.
- One-time LOCKED_TEST: accuracy 0.8535, macro F1 0.8803, weighted F1 0.8505, balanced accuracy 0.9399, normal FPR 0.3479, ECE 0.0525.
- Locked per-class recall: NORMAL=0.6521, AUTHENTICATION_ANOMALY=0.9958, NETWORK_ANOMALY=0.9688, SUSPICIOUS_EHR_ACCESS=0.9625, FILE_RANSOMWARE_ACTIVITY=1.0000, MEDICAL_DEVICE_CONFIGURATION_ACTIVITY=1.0000, SYSTEM_AVAILABILITY_INCIDENT=1.0000.

## Limitations and known failure modes

The high locked normal false-positive rate (0.3479) is a material limitation: ambiguous, high-volume, maintenance-like, device and availability controls can resemble anomaly patterns. Network, device and availability predictions can be over-triggered on benign controls. Synthetic-to-real domain shift is unmeasured. Missing context, parser errors, novel workflows, clock problems and adversarial manipulation may degrade output. Scores are not probabilities of malicious intent and predictions are not forensic proof.

## Intended and prohibited use

Intended use is supervised research, teaching, controlled synthetic demonstrations, and prioritization for qualified investigators. Human review and source-evidence verification are mandatory.

**NOT validated for autonomous clinical/security decisions. NOT proof of malicious intent. NOT validated on real hospital production data.** Do not use it to diagnose patients, automatically discipline staff, take autonomous containment action, establish legal conclusions, or process production patient data without separate governance, validation and authorization.
