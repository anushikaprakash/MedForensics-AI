# MFAI-Core Self-AI Specification

## Purpose and first model

MFAI-Core (MedForensics Artificial Intelligence Core) is a locally designed and trained forensic event-classification project, isolated from the existing MedForensics application while it is developed and validated.

The first planned model is **MFAI-Core Event Classifier v1**. Its exact role will be to classify one derived, normalized MedForensics forensic event into one forensic event category. It will not analyze raw evidence directly and will not autonomously decide an investigation.

## Conceptual input and output

The future input is a structured numerical feature vector derived through custom preprocessing of a normalized forensic event. Potential source concepts include event source/type, time characteristics, authentication, privilege, origin, network, EHR, file, medical-device configuration, availability, after-hours, and known-device activity. This is conceptual only: the exact feature schema will be established in Phase 2 after inspecting the application and synthetic environments.

The future output may include a predicted class, per-class confidence/probability, model version, dataset version, feature-schema version, artifact-integrity information, and feasible explanation metadata. No output format or probability is produced in Phase 1.

## Proposed design labels

1. `NORMAL`
2. `AUTHENTICATION_ANOMALY`
3. `NETWORK_ANOMALY`
4. `SUSPICIOUS_EHR_ACCESS`
5. `FILE_RANSOMWARE_ACTIVITY`
6. `MEDICAL_DEVICE_CONFIGURATION_ACTIVITY`
7. `SYSTEM_AVAILABILITY_INCIDENT`

These are proposed design labels, not trained capabilities or observed results.

## Relationship to deterministic analysis

Deterministic evidence hashing, parsing, timelines, rule-based findings, lineage, and claim verification remain authoritative for their stated functions. A future MFAI-Core prediction will be a separate derived opinion that an investigator may compare with deterministic findings. Rule-based findings and AI predictions must remain visually and logically separate, retain distinct provenance, and never overwrite one another.

## Investigator-assistance boundary

MFAI-Core predictions are not forensic proof. They must not determine or claim guilt, identity, criminal intent, medical negligence, patient harm, legal liability, or clinical diagnosis. Confidence must not be interpreted as probability of guilt. Human investigator review remains required.

## Security and forensic principles

1. AI predictions are not forensic proof.
2. Deterministic evidence integrity remains authoritative.
3. MFAI-Core never modifies original evidence.
4. MFAI-Core consumes derived/normalized data.
5. Rule-based findings and AI predictions remain separate.
6. Confidence is not probability of guilt.
7. Output should be reproducible where possible.
8. Model and dataset provenance must be traceable.
9. Synthetic training data must be clearly identified.
10. Human investigator review remains required.

## Future integration concept

This is a future architecture, not a Phase 1 integration:

```text
Evidence
   ↓
Integrity Verification
   ↓
Parser
   ↓
Normalized Events
   ↓
Timeline
   ↓
Rule-Based Detection
   ↓
Forensic Findings ──────┐
                       │
              ┌────────▼──────────────────┐
              │ MFAI-Core                 │
              │ Self-Trained Local AI     │
              └────────┬──────────────────┘
                       ↓
                AI Prediction
                       ↓
          Investigator Comparison
                       ↓
             Claim Verification
                       ↓
                    Report
```

Integration will occur only after separate implementation, training, evaluation, artifact validation, and authorization.
