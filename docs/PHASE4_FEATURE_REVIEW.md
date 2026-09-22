# Phase 4 Feature Review

## Review boundary

The automated review used TRAIN and VALIDATION only. It did not read LOCKED_TEST rows. Dataset v3 retains the existing 40-feature vector as a raw baseline candidate so Phase 5 can compare changes without silently moving the Phase 4 data contract.

## Findings

- 40 baseline features were measured across 30,600 development samples.
- Constant in the development partitions: `actor_present`, `category_malware`, `category_other`, `severity_critical`, `severity_unknown`, and `timestamp_missing`.
- `severity_informational` and `availability_failure_indicator` were flagged as suspiciously near-deterministic. In particular, the present availability indicator fired only for normal examples, so its semantics must be corrected or excluded before training.
- Exact 40-feature vectors repeat because the baseline vector is intentionally compact. These are not duplicate evidence records: sample IDs, observable hashes, run groups, identities, and provenance remain distinct.
- Category indicators are informative but should not be mistaken for sufficient incident evidence; normal hard negatives deliberately share categories and behaviors with anomalies.

## Phase 5 candidate recommendations

Phase 5 should evaluate, on TRAIN only, context-rate features, identity/source diversity, role-to-department relationships, maintenance-window context, endpoint novelty, action sequences, and cross-source temporal correlation. It should consider removing or revising constant features and repair the availability semantics before selecting a candidate. Any preprocessing must be fitted on TRAIN only, applied unchanged to VALIDATION and ROBUSTNESS, and frozen before a one-time governed LOCKED_TEST evaluation.

These are candidate recommendations, not final selected features and not a claim of predictive accuracy.
