"""Read-only comparison with frozen Phase 5 baselines."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from self_ai.src.baselines.artifact_io import verify_hash_manifest
from self_ai.src.baselines.linear_softmax import stable_softmax
from self_ai.src.baselines.metrics import classification_metrics


METRIC_NAMES = ("accuracy", "macro_precision", "macro_recall", "macro_f1", "weighted_f1")


def compare_frozen_baselines(root, X_validation, y_validation, mfai_predictions, mfai_metrics, class_names, unchanged_tolerance):
    base = Path(root)
    majority_root = base / "baselines/majority_v1"
    linear_root = base / "baselines/linear_softmax_v1"
    verify_hash_manifest(majority_root, majority_root / "artifact_hashes.json")
    verify_hash_manifest(linear_root, linear_root / "artifact_hashes.json")

    majority_config = json.loads((majority_root / "config.json").read_text(encoding="utf-8"))
    majority_predictions = np.full(
        len(y_validation), majority_config["majority_class_id"], dtype=np.int64
    )
    with np.load(linear_root / "weights.npz", allow_pickle=False) as artifact:
        if set(artifact.files) != {"weights", "biases"}:
            raise ValueError("linear baseline weight artifact is invalid")
        weights = np.array(artifact["weights"], copy=True)
        biases = np.array(artifact["biases"], copy=True)
    weight_before = weights.copy()
    bias_before = biases.copy()
    linear_predictions = np.argmax(stable_softmax(X_validation @ weights + biases), axis=1).astype(np.int64)
    if not np.array_equal(weights, weight_before) or not np.array_equal(biases, bias_before):
        raise RuntimeError("frozen linear baseline changed during inference")

    majority_metrics = classification_metrics(y_validation, majority_predictions, class_names)
    linear_metrics = classification_metrics(y_validation, linear_predictions, class_names)
    comparison = {
        metric: {
            "majority": majority_metrics[metric],
            "linear_softmax": linear_metrics[metric],
            "mfai_core": mfai_metrics[metric],
        }
        for metric in METRIC_NAMES
    }
    per_class = []
    for linear, mfai in zip(linear_metrics["per_class"], mfai_metrics["per_class"], strict=True):
        difference = float(mfai["f1"] - linear["f1"])
        if abs(difference) < unchanged_tolerance:
            interpretation = "essentially_unchanged"
        elif difference > 0:
            interpretation = "mfai_improved"
        else:
            interpretation = "mfai_worsened"
        per_class.append({
            "class_id": linear["class_id"],
            "class_name": linear["class_name"],
            "linear_precision": linear["precision"],
            "mfai_precision": mfai["precision"],
            "linear_recall": linear["recall"],
            "mfai_recall": mfai["recall"],
            "linear_f1": linear["f1"],
            "mfai_f1": mfai["f1"],
            "f1_difference_mfai_minus_linear": difference,
            "interpretation": interpretation,
        })

    truth = np.asarray(y_validation, dtype=np.int64)
    mfai = np.asarray(mfai_predictions, dtype=np.int64)
    agreement = mfai == linear_predictions
    mfai_correct = mfai == truth
    linear_correct = linear_predictions == truth
    agreement_data = {
        "agreement_count": int(agreement.sum()),
        "agreement_percentage": float(100.0 * agreement.mean()),
        "disagreement_count": int((~agreement).sum()),
        "mfai_correct_linear_wrong": int(np.sum(mfai_correct & ~linear_correct)),
        "linear_correct_mfai_wrong": int(np.sum(~mfai_correct & linear_correct)),
        "both_wrong_differently": int(np.sum(~mfai_correct & ~linear_correct & ~agreement)),
    }
    return {
        "partition": "validation only",
        "baseline_retrained": False,
        "baseline_parameters_modified": False,
        "comparison": comparison,
        "majority_metrics": majority_metrics,
        "linear_softmax_metrics": linear_metrics,
        "mfai_core_metrics": mfai_metrics,
        "per_class_linear_vs_mfai": per_class,
        "essentially_unchanged_f1_tolerance": float(unchanged_tolerance),
        "agreement": agreement_data,
        "linear_predictions": linear_predictions,
    }
