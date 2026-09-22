"""Integrity and input validation for Phase 10 evaluation."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from self_ai.src.data_generation.hashing import sha256_file
from self_ai.src.training.artifact_io import verify_candidate_hash_manifest


def read_json(path: str | Path) -> dict:
    value = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"expected a JSON object: {path}")
    return value


def validate_config(config: dict) -> None:
    edges = config.get("confidence_bin_edges")
    if not isinstance(edges, list) or len(edges) < 2 or edges[0] != 0.0 or edges[-1] != 1.0:
        raise ValueError("confidence bins must span 0.0 through 1.0")
    if any(left >= right for left, right in zip(edges, edges[1:])):
        raise ValueError("confidence bins must be strictly increasing")
    if config.get("frozen_before_primary_evaluation") is not True:
        raise ValueError("evaluation configuration was not frozen")
    if config.get("training_allowed") is not False or config.get("model_updates_allowed") is not False:
        raise ValueError("evaluation configuration must prohibit training and updates")
    if config.get("test_evaluation_allowed") is not False:
        raise ValueError("evaluation configuration must preserve the locked final partition")


def verify_integrity(root: str | Path) -> dict:
    base = Path(root)
    candidate = base / "models/model_v1_candidate"
    candidate_results = verify_candidate_hash_manifest(candidate)
    model_config = read_json(candidate / "model_config.json")
    training_manifest = read_json(candidate / "training_manifest.json")
    processed_manifest_path = base / "data/processed/processed_manifest_v1.json"
    processed_manifest = read_json(processed_manifest_path)
    feature_order = read_json(base / "data/processed/feature_order_v1.json")
    labels = read_json(base / "config/label_map_v1.json")["labels"]
    config_path = base / "config/evaluation_config_v1.json"
    config = read_json(config_path)
    validate_config(config)

    checks = {
        "candidate_hash_manifest": all(candidate_results.values()),
        "candidate_trained": model_config.get("trained") is True,
        "candidate_locked_partition_unevaluated": model_config.get("test_evaluated") is False,
        "architecture_version": model_config.get("architecture_version") == "1.0.0",
        "feature_count": model_config.get("input_features") == feature_order.get("feature_count") == 40,
        "label_count": model_config.get("output_classes") == len(labels) == 7,
        "candidate_version": model_config.get("candidate_version") == config.get("candidate_version"),
        "train_matrix_hash": sha256_file(base / "data/processed/train_matrix_v1.npz")
        == processed_manifest.get("train_matrix_hash"),
        "validation_matrix_hash": sha256_file(base / "data/processed/validation_matrix_v1.npz")
        == processed_manifest.get("validation_matrix_hash"),
        "validation_source_hash": sha256_file(base / "data/validation/validation_v1.jsonl")
        == processed_manifest.get("source_validation_hash"),
    }
    if not all(checks.values()):
        raise ValueError(f"Phase 10 integrity gate failed: {checks}")
    return {
        "checks": checks,
        "config": config,
        "config_hash": sha256_file(config_path),
        "model_config": model_config,
        "training_manifest": training_manifest,
        "processed_manifest": processed_manifest,
        "feature_order": feature_order,
        "class_names": [item["name"] for item in sorted(labels, key=lambda item: item["id"])],
        "candidate_hashes": read_json(candidate / "artifact_hashes.json")["sha256"],
    }


def load_matrix(path: str | Path, rows: int, width: int) -> dict[str, np.ndarray]:
    with np.load(path, allow_pickle=False) as artifact:
        if set(artifact.files) != {"X", "y", "sample_ids", "scenario_ids"}:
            raise ValueError("processed matrix arrays do not match the canonical contract")
        result = {name: np.array(artifact[name], copy=True) for name in artifact.files}
    if result["X"].shape != (rows, width) or result["X"].dtype != np.float64:
        raise ValueError("processed feature matrix shape or dtype is invalid")
    if result["y"].shape != (rows,) or not np.issubdtype(result["y"].dtype, np.integer):
        raise ValueError("processed label vector shape or dtype is invalid")
    if result["sample_ids"].shape != (rows,) or result["scenario_ids"].shape != (rows,):
        raise ValueError("processed identifier vectors are invalid")
    if not np.isfinite(result["X"]).all() or (result["y"] < 0).any() or (result["y"] >= 7).any():
        raise ValueError("processed matrix contains invalid values")
    return result


def ensure_probability_matrix(probabilities, rows: int, classes: int) -> np.ndarray:
    values = np.asarray(probabilities, dtype=np.float64)
    if values.shape != (rows, classes) or not np.isfinite(values).all():
        raise ValueError("probability matrix is invalid")
    if (values < 0.0).any() or (values > 1.0).any():
        raise ValueError("probability values must be within [0,1]")
    if not np.allclose(values.sum(axis=1), 1.0, atol=1e-12, rtol=0.0):
        raise ValueError("probability rows do not sum to one")
    return values
