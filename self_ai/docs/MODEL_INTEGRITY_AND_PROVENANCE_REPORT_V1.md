# MFAI-Core Model Integrity and Provenance Report v1

## 1. Selected Phase 11 candidate

Candidate `A4` was selected by the frozen Phase 11 validation-only rule. Its copied weight SHA-256 is `00707600dc979450ce63a2faead606bb5f10f18a0a5e33b0c74d40975f3603e4`.

## 2. Version contract

- Bundle: `1.0.0-phase12-explainable-bundle`
- Model: `1.0.0-phase11-optimized-candidate`
- Architecture: `phase11-a4-v1`
- Dataset: `1.0.0`
- Preprocessing: `1.0.0`
- Feature schema/order: `1.0.0` / `1.0.0`
- Label map: `1.0.0`
- Explanation: `1.0.0-input-logit-attribution`

## 3. Critical artifact hashes

| Artifact | SHA-256 |
|---|---|
| `README.md` | `a822c2114b838f45997e01f428eb9f2825744df984241dd20905aaac62630d3f` |
| `architecture.json` | `f46e7cbc1dc285e57f5000b236dd13794d08dfd9cf951b1c1c7549c6d1ddc61d` |
| `bundle_manifest.json` | `f40038eb8ed6a0d0c602bdf9844ee5a938c3d67c8753192ce4171de36d8b96bf` |
| `dataset_manifest.json` | `d88e648860c6af630b1d5fa1c1f26bc270cf05ad94bd644d9fa3e29f4baf0bd3` |
| `explanation_config.json` | `3a0b28f9631cb6371b1f0fb1e82ee49c239af4f5f013ac6d05c28e1314676c60` |
| `feature_order.json` | `b5f05840c2451ebb83a5faebc080a930119249b8c7da907b795f804892e01a89` |
| `feature_schema.json` | `eca9336c5c80f95f57ab0eaf51564d6ffb865c658aed5481813cc2c1c0ad88c4` |
| `label_map.json` | `4a028ae7e44711df69b9553ec7cb76c3f4fcf91f8c7fb93bcda10f4200ac6c51` |
| `model_config.json` | `9592a9ee90bf6f9c8ab14c27539a6d463b6dc34d28d9100ae0262f6986fe1314` |
| `phase11_experiment_config.json` | `4bd54179dfe2c032de59bddb62280d45e444adf1dda0512d4dc04f2cb585b5a3` |
| `preprocessing_state.json` | `4281b78912c9e39fbebbeafd13188601006e1f7a6dd08b137f723aecbc1f669e` |
| `processed_manifest.json` | `8175c73eae197d63ac940102015df978ec74f2b6ae37ea2a0c4bf7390536e601` |
| `selection_manifest.json` | `76cfa4ad2db922f5c580b1c933cb42ed7b0501e37ea956107d269875790e7eab` |
| `training_manifest.json` | `ee271db9afd4c21dc65693bc36eb1595aef869257b16da8651aae9120ff35742` |
| `validation_metrics.json` | `c782598ef75037ab241e7b843fd489366abe0f0e6e1b053827774bf04bd1954d` |
| `weights.npz` | `00707600dc979450ce63a2faead606bb5f10f18a0a5e33b0c74d40975f3603e4` |

## 4. Loader validation rules

The loader refuses missing files, hash mismatches, malformed JSON, non-finite or wrongly shaped weights, architecture/schema width mismatches, feature-order divergence, preprocessing incompatibility, dataset/version divergence, label incompatibility, an incorrect Phase 11 source candidate, or any unlocked-test/training declaration.

## 5. Corruption-test results

- `valid_bundle_accepted`: `True`
- `corrupted_weights_rejected`: `True`
- `corrupted_architecture_rejected`: `True`
- `corrupted_feature_schema_rejected`: `True`
- `corrupted_feature_order_rejected`: `True`
- `corrupted_preprocessing_rejected`: `True`
- `corrupted_label_map_rejected`: `True`
- `passed`: `True`

All corruptions were applied only to temporary copies. The real Phase 11 candidate and Phase 12 bundle were never corrupted.

## 6. Provenance chain

```text
Synthetic Hospital Generator
        ↓
Dataset v1 + SHA-256
        ↓
Preprocessing v1 + processed-matrix SHA-256
        ↓
From-scratch training
        ↓
Candidate weights SHA-256
        ↓
Phase 11 validation-only selection
        ↓
Phase 12 explainable model bundle
        ↓
Prediction + explanation + provenance record hash
```

## 7. Limitations

Integrity proves byte and contract consistency, not model correctness, real-world validity, malicious intent, causality, or forensic truth. Dataset v1 is synthetic, the bundle is not a production release, and the locked final test remains untouched.
