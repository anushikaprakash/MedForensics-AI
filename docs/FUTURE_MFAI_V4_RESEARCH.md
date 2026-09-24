# Controlled future MFAI-Core v4 research proposal

Status: **FUTURE RESEARCH — NOT STARTED**.

This workflow is intentionally absent from normal application operation. It must never modify or overwrite the frozen v3 release.

1. Approve a new, versioned Meridian Dataset v4 protocol and data-generation change log.
2. Generate new synthetic rows into a new directory and manifest; do not reuse v3 locked-test rows.
3. Create train, validation, robustness, and a fresh untouched locked-test split before model selection.
4. Hash and freeze the dataset manifest, feature contract, preprocessing contract, training code, evaluation protocol, and locked-test ledger.
5. Train multiple v4 candidates from scratch using training data only.
6. Select with validation/robustness results, freeze exactly one candidate, and record all candidate comparisons.
7. Evaluate the new locked test once, record access/evaluation count, and prohibit post-test tuning.
8. Run independent security, bias, false-positive, false-negative, calibration, reproducibility, and external-validity review.
9. Package v4 beside v3 with a new identity hash. Promotion requires an explicit configuration and reviewed migration; there is no silent replacement.

The v3 artifact and its receipts remain available for reproducibility even if a future v4 is approved.
