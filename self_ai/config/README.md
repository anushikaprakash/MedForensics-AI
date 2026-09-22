# Configuration

This directory contains versioned, specification-only schemas for MFAI-Core Event Classifier v1:

- `feature_schema_v1.json`: 40 ordered observable input features; no fitted values.
- `label_map_v1.json`: canonical seven-label ordering.
- `scenario_schema_v1.json`: synthetic scenario families and possible event-level labels.
- `dataset_schema_v1.json`: future sample contract separating model features from target and provenance.
- `dataset_schema_v1_1.json`: backward-compatible Phase 3 record contract adding raw model-observable fields required for training-only preprocessing in Phase 4; v1.0.0 is preserved.
- `neural_architecture_v1.json`: architecture and lifecycle metadata for the trained Phase 9 `40 -> 32 -> 16 -> 7 -> stable softmax` MFAI-Core candidate; it contains no parameter values.
- `training_config_v1.json`: the predeclared Phase 9 initialization, deterministic shuffle, mini-batch, learning-rate, epoch, and early-stopping configuration.
- `evaluation_config_v1.json`: the frozen Phase 10 validation-evaluation protocol, including confidence bins, report sample counts, operational subgroups, shortcut subsets, and numerical tolerances.
- `phase11_experiments_v1.json`: the predeclared Phase 11 reference, six-candidate comparison, common controls, and validation-only selection policy; its SHA-256 was frozen before candidate training.
- `explanation_config_v1.json`: the frozen Phase 12 predicted-logit attribution methods, top-k limits, safe reference values, feature groups, static descriptions, six-example validation audit, and continuous-only stability diagnostic.
- `inference_config_v1.json`: the frozen Phase 13 result/input versions, explanation default, top-k, strict-integrity, softmax tolerance, local-only/no-training/no-refit/test-lock declarations, and explicit decision to keep optional batch inference disabled.
- `integration_config_v1.json`: the frozen Phase 14 feature-flag default, same-case/same-evidence context rule, strict integrity and failure isolation, audit boundary, result version, and no-override/no-evidence-write/no-claim-verification/no-training/no-refit/no-UI/no-persistence controls.
- `deterministic_mfai_mapping_v1.json`: the transparent Phase 14 versioned mapping from the seven existing deterministic rule IDs and versions to comparable MFAI classes; unknown rules remain `NOT_COMPARABLE`.

Dataset v1, fitted preprocessing state, frozen baseline artifacts, Phase 9 A0, and the Phase 11 optimized candidate remain preserved. Phase 14 reuses the Phase 13 engine and its Phase 12 verified copy-based bundle without retraining or refitting, returning transient separated deterministic/MFAI/comparison results. The locked final test remains unevaluated; no UI, route, database persistence, or report integration exists.
