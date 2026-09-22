# Synthetic Dataset Policy

## Permitted source boundary

Only clearly identified synthetic data created by our controlled MedForensics synthetic environments may be used to train, validate, or test MFAI-Core. Phase 1 generates no data.

Potential future synthetic sources include authentication activity, firewall/network activity, EHR access activity, server activity, file activity, medical-device security activity, configuration changes, availability events, timeline scenarios, and independently recorded synthetic ground truth.

## Prohibited data

- Real patient records or protected health information (PHI)
- Real hospital credentials
- Real confidential hospital logs
- Externally downloaded training datasets
- Data whose synthetic provenance cannot be verified

Original evidence must never be modified by MFAI-Core. Future learning inputs must be derived from controlled synthetic normalized records.

## Required provenance

Every future dataset release and row/example lineage scheme must support recording:

- dataset version
- generation seed
- scenario ID
- ground-truth label
- class counts
- feature-schema version
- SHA-256 hashes for dataset artifacts/manifests
- explicit train, validation, or test membership

Generation logic, label rules, exclusions, duplicates, leakage checks, transformations, and any class balancing must be versioned and reproducible. Synthetic status must be visible in manifests and reports. Splits must be established without using final test results to tune the model.
