# Phase 4 to Phase 5 Handoff

## Frozen inputs

Dataset v3.0.0 is under `self_ai/v3/release_candidate`. The ordinary loader permits only TRAIN, VALIDATION, and ROBUSTNESS; it rejects LOCKED_TEST before any file read. The v1 and v2 model releases remain separate and unchanged.

## Required Phase 5 order

1. Verify the Phase 4 release and frozen model hashes.
2. Read TRAIN and its protected targets through the governed development loader.
3. Repair or exclude the flagged availability indicator and evaluate candidate feature changes using TRAIN only.
4. Fit all preprocessing, encoders, scalers, and imputation on TRAIN only.
5. Use VALIDATION for candidate selection, calibration, thresholds, and error analysis.
6. Use ROBUSTNESS only for diagnostic stress testing; never add it to training.
7. Freeze architecture, feature contract, preprocessing, model weights, thresholds, label map, and evaluation plan.
8. Request explicit authorization for one final LOCKED_TEST evaluation and record the access.

## Prohibitions

Do not refit on VALIDATION, ROBUSTNESS, or LOCKED_TEST. Do not tune after locked evaluation. Do not overwrite v1/v2 weights. Do not use scenario family, seed, difficulty, package/run identifiers, protected provenance, or forensic-tool conclusions as model inputs. Do not claim real-world, clinical, or production performance from synthetic evaluation.

## Starting verification

```powershell
.\.venv\Scripts\python.exe -B -m tools.verify_phase4_dataset
```

This command verifies manifests and file hashes; it does not parse or expose locked-test rows.
