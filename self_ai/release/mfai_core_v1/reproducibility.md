# MFAI-Core v1 Reproducibility

The release is a frozen, local NumPy artifact. Python 3.14.4, NumPy 2.5.1, and Matplotlib 3.11.1 were used for the final environment. Seeds, split hashes, preprocessing state, architecture, weights, and manifests are included.

## Verify without reopening the locked test

1. Create a Python environment and install `self_ai/requirements.txt`.
2. Validate every entry in `artifact_hashes.json` with SHA-256.
3. Load `verified_inference_bundle` through `self_ai.src.explainability.model_bundle.load_verified_bundle`.
4. Run synthetic smoke tests or the persisted Phase 16 tests. Do not rerun the final evaluator: the access log records the single authorized attempt.

## Frozen lineage

- Dataset manifest: `d88e648860c6af630b1d5fa1c1f26bc270cf05ad94bd644d9fa3e29f4baf0bd3`
- Training manifest: `ee271db9afd4c21dc65693bc36eb1595aef869257b16da8651aae9120ff35742`
- Selection manifest: `76cfa4ad2db922f5c580b1c933cb42ed7b0501e37ea956107d269875790e7eab`
- Evaluation configuration: `5af8e90f8e7a30cc0f67c84c2447feecfd6b52cdb7cd1f7053c37467c563ecf0`
- Weights: `00707600dc979450ce63a2faead606bb5f10f18a0a5e33b0c74d40975f3603e4`
- Locked test matrix: `d323ab8861d6fb226f090ab0f0a0af585b04a8ef6199de0e19948ef4afe93524`

The raw synthetic dataset is not duplicated in this distributable. Its manifest and hashes provide traceability. Exact final results are persisted in `final_test_metrics.json`; reproduction means artifact verification, not a second test-set access.
