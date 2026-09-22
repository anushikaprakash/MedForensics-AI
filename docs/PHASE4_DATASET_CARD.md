# Meridian MFAI Dataset v3.0.0 Card

**Status:** Frozen for Phase 5 training  
**Samples:** 38,600  
**Synthetic data:** Yes  
**Training performed in Phase 4:** No  
**Locked-test access/evaluations:** 0 / 0

## Purpose

This dataset supports future local, explainable healthcare-cybersecurity classification research. It was generated from the fictional Meridian hospital model and normalized through the real MedForensics evidence pipeline. It contains no patient or production hospital data.

## Partitions

| Partition | Groups | Samples | Normal | Each anomaly class |
|---|---:|---:|---:|---:|
| TRAIN | 121 | 24,200 | 9,800 | 2,400 |
| VALIDATION | 32 | 6,400 | 2,560 | 640 |
| LOCKED_TEST | 24 | 4,800 | 1,920 | 480 |
| ROBUSTNESS | 16 | 3,200 | 1,280 | 320 |

The seven fixed classes are NORMAL, AUTHENTICATION_ANOMALY, NETWORK_ANOMALY, SUSPICIOUS_EHR_ACCESS, FILE_RANSOMWARE_ACTIVITY, MEDICAL_DEVICE_CONFIGURATION_ACTIVITY, and SYSTEM_AVAILABILITY_INCIDENT. Overall normal share is 40.31%.

## Isolation and integrity

Partitions are assigned by simulation run before record generation. No run group or generation seed crosses a partition. Development-to-validation/test overlaps for username, actor, hostname, device ID, and IP address are zero. Model-visible files contain no target, family, scenario, difficulty, seed, or ground-truth fields. Hash manifests bind the data, protected labels, packages, reports, contracts, and release metadata.

## Intended use

Phase 5 may fit on TRAIN, select and calibrate on VALIDATION, and diagnose behavior on ROBUSTNESS. LOCKED_TEST remains unavailable until the architecture, preprocessing, candidate, thresholds, and evaluation protocol are frozen.

## Limitations

The dataset reflects simulator assumptions. It does not establish real-hospital generalization, clinical safety, evidentiary admissibility, security certification, regulatory compliance, or production readiness. Repeated compact feature vectors are reported honestly. Future independent external validation remains necessary, and human investigators retain responsibility for conclusions.

The machine-generated card frozen with the dataset is `self_ai/v3/release_candidate/DATASET_CARD.md`; the authoritative counts and hashes are in `manifests/dataset_manifest_v3.json` and `manifests/freeze_manifest.json`.
