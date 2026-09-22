"""Candidate diagnostics shared by controlled Phase 11 runs."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np

from self_ai.src.evaluation.class_analysis import error_taxonomy
from self_ai.src.evaluation.confidence_analysis import analyze_confidence
from self_ai.src.evaluation.sample_analysis import hard_negative_analysis, load_validation_records
from self_ai.src.neural_network.architecture import count_parameters
from self_ai.src.training.checkpoint import parameter_arrays


def parameter_content_hash(parameters) -> str:
    digest = hashlib.sha256()
    for name, array in sorted(parameter_arrays(parameters).items()):
        value = np.asarray(array)
        digest.update(name.encode("utf-8"))
        digest.update(str(value.dtype).encode("ascii"))
        digest.update(np.asarray(value.shape, dtype=np.int64).tobytes())
        digest.update(np.ascontiguousarray(value).tobytes())
    return digest.hexdigest()


def array_hash(values) -> str:
    array = np.ascontiguousarray(np.asarray(values))
    digest = hashlib.sha256()
    digest.update(str(array.dtype).encode("ascii"))
    digest.update(np.asarray(array.shape, dtype=np.int64).tobytes())
    digest.update(array.tobytes())
    return digest.hexdigest()


def candidate_diagnostics(network, data, result, root: Path, evaluation_config: dict) -> dict:
    validation_forward = network.forward(data.X_validation)
    probabilities = validation_forward.probabilities
    predictions = np.argmax(probabilities, axis=1).astype(np.int64)
    records = load_validation_records(
        root / "data/validation/validation_v1.jsonl", data.sample_ids_validation
    )
    class_names = list(network.label_map.names)
    confidence = analyze_confidence(
        data.sample_ids_validation,
        data.y_validation,
        predictions,
        probabilities,
        class_names,
        evaluation_config,
    )
    hard = hard_negative_analysis(records, predictions, class_names, "hard_negative")
    taxonomy = error_taxonomy(data.y_validation, predictions)
    train_metrics = result.restored_training.metrics
    validation_metrics = result.restored_validation.metrics
    counts = count_parameters(network.architecture)
    return {
        "total_parameters": counts.total,
        "weight_count": counts.weights,
        "bias_count": counts.biases,
        "training_loss": result.restored_training.loss,
        "validation_loss": result.restored_validation.loss,
        "training_accuracy": train_metrics["accuracy"],
        "validation_accuracy": validation_metrics["accuracy"],
        "training_macro_f1": train_metrics["macro_f1"],
        "validation_macro_f1": validation_metrics["macro_f1"],
        "validation_macro_precision": validation_metrics["macro_precision"],
        "validation_macro_recall": validation_metrics["macro_recall"],
        "validation_weighted_f1": validation_metrics["weighted_f1"],
        "per_class": validation_metrics["per_class"],
        "confusion_matrix": validation_metrics["confusion_matrix"],
        "error_taxonomy": taxonomy,
        "hard_negative": hard,
        "confidence": {
            "mean_top_softmax_score": confidence["correct_top_scores"]["mean"]
            if confidence["incorrect_top_scores"]["count"] == 0
            else float(np.max(probabilities, axis=1).mean()),
            "mean_top_score_correct": confidence["correct_top_scores"]["mean"],
            "mean_top_score_error": confidence["incorrect_top_scores"]["mean"],
            "expected_calibration_error": confidence["expected_calibration_error"],
            "mean_prediction_margin": float(
                np.mean(np.sort(probabilities, axis=1)[:, -1] - np.sort(probabilities, axis=1)[:, -2])
            ),
        },
        "train_validation_gap": {
            "accuracy_train_minus_validation": train_metrics["accuracy"] - validation_metrics["accuracy"],
            "macro_f1_train_minus_validation": train_metrics["macro_f1"] - validation_metrics["macro_f1"],
            "loss_validation_minus_train": result.restored_validation.loss - result.restored_training.loss,
        },
        "validation_prediction_hash": array_hash(predictions),
        "validation_probability_hash": array_hash(probabilities),
        "validation_predictions": predictions,
        "validation_probabilities": probabilities,
    }


def load_reference_result(root: Path) -> dict:
    evaluation = json.loads(
        (root / "metrics/evaluation_v1/validation_metrics.json").read_text(encoding="utf-8")
    )
    confidence = json.loads(
        (root / "metrics/evaluation_v1/confidence_analysis.json").read_text(encoding="utf-8")
    )
    taxonomy = json.loads(
        (root / "metrics/evaluation_v1/error_taxonomy.json").read_text(encoding="utf-8")
    )
    hard = json.loads(
        (root / "metrics/evaluation_v1/hard_negative_analysis.json").read_text(encoding="utf-8")
    )
    manifest = json.loads(
        (root / "models/model_v1_candidate/training_manifest.json").read_text(encoding="utf-8")
    )
    validation = evaluation["validation"]
    training = evaluation["training"]
    return {
        "candidate_id": "A0",
        "source": "Phase 9 reference preserved and Phase 10 independently verified",
        "architecture": [40, 32, 16, 7],
        "architecture_text": "40 -> 32 -> 16 -> 7",
        "total_parameters": 1959,
        "weight_count": 1904,
        "bias_count": 55,
        "learning_rate": 0.05,
        "batch_size": 64,
        "maximum_epochs": 300,
        "epochs_completed": manifest["epochs_completed"],
        "best_epoch": manifest["best_epoch"],
        "stopping_epoch": manifest["stopping_epoch"],
        "training_duration_seconds": manifest["training_duration_seconds"],
        "training_loss": training["loss"],
        "validation_loss": validation["loss"],
        "training_accuracy": training["accuracy"],
        "validation_accuracy": validation["accuracy"],
        "training_macro_f1": training["macro_f1"],
        "validation_macro_f1": validation["macro_f1"],
        "validation_macro_precision": validation["macro_precision"],
        "validation_macro_recall": validation["macro_recall"],
        "validation_weighted_f1": validation["weighted_f1"],
        "per_class": validation["per_class"],
        "confusion_matrix": validation["confusion_matrix"],
        "error_taxonomy": {
            key: taxonomy[key]
            for key in (
                "total_validation_errors", "overall_error_rate", "normal_to_suspicious",
                "suspicious_to_normal", "suspicious_to_wrong_suspicious",
            )
        },
        "hard_negative": hard,
        "confidence": {
            "mean_top_softmax_score": confidence["correct_top_scores"]["mean"],
            "mean_top_score_correct": confidence["correct_top_scores"]["mean"],
            "mean_top_score_error": confidence["incorrect_top_scores"]["mean"],
            "expected_calibration_error": confidence["expected_calibration_error"],
            "mean_prediction_margin": confidence["correct_margins"]["mean"],
        },
        "train_validation_gap": evaluation["train_validation_gap"],
        "initial_parameter_content_hash": manifest["initial_parameter_hash"],
        "trained_parameter_content_hash": manifest["trained_parameter_hash"],
        "weight_file_hash": manifest["trained_parameter_hash"],
        "test_evaluated": False,
    }
