# Phase 4 Dataset Demonstration Guide

## Safe professor demonstration

1. Open `docs/PHASE4_DATASET_CARD.md` and explain the four partitions and seven fixed classes.
2. Open `docs/PHASE4_MERIDIAN_AUDIT.md` and show the single real data boundary from Meridian package to NormalizedEvent and feature extraction.
3. Run `.\.venv\Scripts\python.exe -B -m tools.verify_phase4_dataset` and show that every gate is `true`, training is false, and locked access is zero.
4. Open `self_ai/v3/release_candidate/reports/parser_compatibility_report.json` and show 943 artifacts, 38,600 parsed records, and zero skips.
5. Open `reports/representative_lineage_audit.json` and demonstrate one verified source-to-sample chain per class.
6. Open the leakage, duplicate, split-isolation, and entity-isolation reports. Explain that exact compact feature-vector repetitions are disclosed, while source records, IDs, observables, groups, and entities do not leak across governed splits.
7. Open `docs/PHASE4_FEATURE_REVIEW.md` and explain that Phase 4 identified feature risks but deliberately did not train.

Do not open LOCKED_TEST feature or protected-label files during the demonstration. Use only governance metadata and hash verification. Do not present synthetic results as clinical or production validation.
