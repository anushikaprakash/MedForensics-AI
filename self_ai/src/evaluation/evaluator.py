"""Phase 10 read-only TRAIN/VALIDATION evaluation orchestrator."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from self_ai.src.baselines.metrics import classification_metrics
from self_ai.src.data_generation.hashing import sha256_file
from self_ai.src.neural_network.architecture import load_canonical_architecture
from self_ai.src.neural_network.losses import categorical_cross_entropy
from self_ai.src.neural_network.network import MFAINetwork
from self_ai.src.neural_network.prediction import load_label_map
from self_ai.src.training.checkpoint import load_parameter_file

from .baseline_comparison import compare_frozen_baselines
from .class_analysis import (
    confusion_pairs,
    enriched_class_metrics,
    error_taxonomy,
    false_negative_analysis,
    false_positive_analysis,
)
from .confidence_analysis import analyze_confidence, top_scores_and_margins
from .reporting import write_json, write_plots, write_report
from .sample_analysis import (
    attach_observable_context,
    feature_error_audit,
    hard_negative_analysis,
    load_validation_records,
    shortcut_analysis,
    subset_analysis,
)
from .validators import ensure_probability_matrix, load_matrix, read_json, verify_integrity


def _network(root: Path, integrity: dict) -> MFAINetwork:
    architecture = load_canonical_architecture(root)
    parameters = load_parameter_file(root / "models/model_v1_candidate/weights.npz", architecture)
    network = MFAINetwork(
        architecture=architecture,
        parameters=parameters,
        initialization_seed=int(integrity["training_manifest"]["initialization_seed"]),
        label_map=load_label_map(root / "config/label_map_v1.json"),
    )
    network.trained = True
    return network


def _parameter_snapshots(network) -> tuple[np.ndarray, ...]:
    return tuple(
        array.copy()
        for parameter in network.parameters
        for array in (parameter.weights, parameter.biases)
    )


def _assert_parameters_unchanged(network, snapshots) -> None:
    current = tuple(
        array
        for parameter in network.parameters
        for array in (parameter.weights, parameter.biases)
    )
    if len(current) != len(snapshots) or not all(
        np.array_equal(value, saved) for value, saved in zip(current, snapshots, strict=True)
    ):
        raise RuntimeError("candidate parameters changed during evaluation")


def _evaluate_partition(network, matrix, class_names) -> tuple[np.ndarray, np.ndarray, dict]:
    X_before = matrix["X"].copy()
    result = network.forward(matrix["X"])
    probabilities = ensure_probability_matrix(
        result.probabilities, matrix["X"].shape[0], len(class_names)
    )
    predictions = np.argmax(probabilities, axis=1).astype(np.int64)
    if not np.array_equal(matrix["X"], X_before):
        raise RuntimeError("evaluation modified its input feature matrix")
    metrics = enriched_class_metrics(matrix["y"], predictions, class_names)
    metrics["loss"] = categorical_cross_entropy(probabilities, matrix["y"])
    return probabilities, predictions, metrics


def _phase9_consistency(stored, train_metrics, validation_metrics, tolerance) -> dict:
    comparisons = {}
    for partition, current in (("training", train_metrics), ("validation", validation_metrics)):
        old = stored[partition]
        for name in ("accuracy", "macro_precision", "macro_recall", "macro_f1", "weighted_f1"):
            difference = float(current[name] - old[name])
            comparisons[f"{partition}.{name}"] = difference
        old_loss = stored[f"{partition}_loss"]
        comparisons[f"{partition}.loss"] = float(current["loss"] - old_loss)
        comparisons[f"{partition}.confusion_matrix_max_absolute_difference"] = float(
            np.max(np.abs(np.asarray(current["confusion_matrix"]) - np.asarray(old["confusion_matrix"])))
        )
        comparisons[f"{partition}.per_class_f1_max_absolute_difference"] = float(
            max(abs(a["f1"] - b["f1"]) for a, b in zip(current["per_class"], old["per_class"], strict=True))
        )
    return {
        "tolerance": float(tolerance),
        "numerical_differences": comparisons,
        "maximum_absolute_difference": max(abs(value) for value in comparisons.values()),
        "match": all(abs(value) <= tolerance for value in comparisons.values()),
    }


def evaluate(root: str | Path | None = None) -> dict:
    base = Path(root) if root is not None else Path(__file__).resolve().parents[2]
    integrity = verify_integrity(base)
    processed = integrity["processed_manifest"]
    train = load_matrix(
        base / "data/processed/train_matrix_v1.npz",
        int(processed["train_sample_count"]), int(processed["feature_count"]),
    )
    validation = load_matrix(
        base / "data/processed/validation_matrix_v1.npz",
        int(processed["validation_sample_count"]), int(processed["feature_count"]),
    )
    records = load_validation_records(
        base / "data/validation/validation_v1.jsonl", validation["sample_ids"]
    )
    network = _network(base, integrity)
    snapshots = _parameter_snapshots(network)
    class_names = integrity["class_names"]
    train_probabilities, train_predictions, train_metrics = _evaluate_partition(network, train, class_names)
    validation_probabilities, validation_predictions, validation_metrics = _evaluate_partition(
        network, validation, class_names
    )
    _assert_parameters_unchanged(network, snapshots)

    config = integrity["config"]
    stored = read_json(base / "models/model_v1_candidate/validation_metrics.json")
    consistency = _phase9_consistency(
        stored, train_metrics, validation_metrics, float(config["metric_tolerance"])
    )
    if not consistency["match"]:
        raise RuntimeError(f"recomputed metrics do not match Phase 9: {consistency}")

    pairs = confusion_pairs(validation["y"], validation_predictions, class_names)
    false_negatives = false_negative_analysis(validation["y"], validation_predictions, class_names)
    false_positives = false_positive_analysis(validation["y"], validation_predictions, class_names)
    taxonomy = error_taxonomy(validation["y"], validation_predictions)
    confidence = analyze_confidence(
        validation["sample_ids"], validation["y"], validation_predictions,
        validation_probabilities, class_names, config,
    )
    confidence["high_confidence_errors"] = attach_observable_context(
        confidence["high_confidence_errors"], records, config["selected_observable_fields"]
    )
    confidence["low_confidence_correct"] = attach_observable_context(
        confidence["low_confidence_correct"], records, config["selected_observable_fields"]
    )
    hard_negatives = hard_negative_analysis(
        records, validation_predictions, class_names, config["hard_negative_role"]
    )
    feature_names = [item["name"] for item in integrity["feature_order"]["features"]]
    feature_audit = feature_error_audit(
        validation["X"], validation["y"], validation_predictions, feature_names
    )
    subgroups = subset_analysis(
        validation["X"], validation["y"], validation_predictions, feature_names,
        config["operational_subgroups"], class_names, config["minimum_subgroup_sample_count"],
    )
    shortcut_subsets = shortcut_analysis(
        validation["X"], validation["y"], validation_predictions, feature_names,
        config["shortcut_features"], class_names,
    )
    baseline = compare_frozen_baselines(
        base, validation["X"], validation["y"], validation_predictions,
        validation_metrics, class_names, config["essentially_unchanged_f1_tolerance"],
    )
    linear_predictions = baseline.pop("linear_predictions")
    agreement = baseline["agreement"]
    top_scores, margins = top_scores_and_margins(validation_probabilities)
    correct = validation_predictions == validation["y"]
    train_validation_gap = {
        "train_loss": train_metrics["loss"],
        "validation_loss": validation_metrics["loss"],
        "loss_gap_validation_minus_train": validation_metrics["loss"] - train_metrics["loss"],
        "train_accuracy": train_metrics["accuracy"],
        "validation_accuracy": validation_metrics["accuracy"],
        "accuracy_gap_train_minus_validation": train_metrics["accuracy"] - validation_metrics["accuracy"],
        "train_macro_f1": train_metrics["macro_f1"],
        "validation_macro_f1": validation_metrics["macro_f1"],
        "macro_f1_gap_train_minus_validation": train_metrics["macro_f1"] - validation_metrics["macro_f1"],
        "interpretation": "No classification gap and a small loss gap on internal synthetic partitions; this is not proof of external generalization.",
    }
    result = {
        "evaluation_version": config["evaluation_version"],
        "class_names": class_names,
        "metric_tolerance": float(config["metric_tolerance"]),
        "training_sample_count": int(train["y"].size),
        "validation_sample_count": int(validation["y"].size),
        "train_metrics": train_metrics,
        "validation_metrics": validation_metrics,
        "phase9_consistency": consistency,
        "confusion_pairs": pairs,
        "false_negatives": false_negatives,
        "false_positives": false_positives,
        "error_taxonomy": taxonomy,
        "confidence": confidence,
        "hard_negatives": hard_negatives,
        "feature_error_audit": feature_audit,
        "subgroups": subgroups,
        "shortcut_subsets": shortcut_subsets,
        "baseline_comparison": baseline,
        "baseline_agreement": agreement,
        "train_validation_gap": train_validation_gap,
        "integrity": integrity,
        "predictions": validation_predictions,
        "probabilities": validation_probabilities,
        "linear_predictions": linear_predictions,
        "confidence_arrays": {
            "correct_top_scores": top_scores[correct],
            "incorrect_top_scores": top_scores[~correct],
            "correct_margins": margins[correct],
            "incorrect_margins": margins[~correct],
        },
    }
    return result


def _reproducibility(first, second) -> dict:
    checks = {
        "predictions_identical": np.array_equal(first["predictions"], second["predictions"]),
        "probabilities_identical": np.array_equal(first["probabilities"], second["probabilities"]),
        "metrics_identical": first["validation_metrics"] == second["validation_metrics"],
        "confusion_matrix_identical": first["validation_metrics"]["confusion_matrix"] == second["validation_metrics"]["confusion_matrix"],
        "confidence_bins_identical": first["confidence"]["calibration_bins"] == second["confidence"]["calibration_bins"],
        "error_taxonomy_identical": first["error_taxonomy"] == second["error_taxonomy"],
        "baseline_comparison_identical": first["baseline_comparison"] == second["baseline_comparison"],
    }
    checks["passed"] = all(checks.values())
    return checks


def _public(value):
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, dict):
        return {key: _public(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_public(item) for item in value]
    if isinstance(value, np.integer):
        return int(value)
    if isinstance(value, np.floating):
        return float(value)
    return value


def run(root: str | Path | None = None) -> dict:
    base = Path(root) if root is not None else Path(__file__).resolve().parents[2]
    weight_path = base / "models/model_v1_candidate/weights.npz"
    weight_hash_before = sha256_file(weight_path)
    first = evaluate(base)
    second = evaluate(base)
    reproducibility = _reproducibility(first, second)
    if not reproducibility["passed"]:
        raise RuntimeError(f"Phase 10 evaluation was not reproducible: {reproducibility}")
    weight_hash_after = sha256_file(weight_path)
    if weight_hash_before != weight_hash_after:
        raise RuntimeError("candidate weight hash changed during Phase 10")
    first["weight_hash_before"] = weight_hash_before
    first["weight_hash_after"] = weight_hash_after
    first["reproducibility"] = reproducibility

    output = base / "metrics/evaluation_v1"
    output.mkdir(parents=True, exist_ok=True)
    artifacts = {
        "validation_metrics.json": {
            "training": first["train_metrics"],
            "validation": first["validation_metrics"],
            "train_validation_gap": first["train_validation_gap"],
            "phase9_consistency": first["phase9_consistency"],
        },
        "confusion_matrix.json": {
            "convention": "rows=true labels; columns=predicted labels",
            "class_names": first["class_names"],
            "matrix": first["validation_metrics"]["confusion_matrix"],
            "largest_off_diagonal_pairs": first["confusion_pairs"],
        },
        "per_class_metrics.json": {"classes": first["validation_metrics"]["per_class"]},
        "error_taxonomy.json": {
            **first["error_taxonomy"],
            "false_negatives": first["false_negatives"],
            "false_positives": first["false_positives"],
        },
        "confidence_analysis.json": {
            key: value for key, value in first["confidence"].items()
            if key not in {"calibration_bins", "high_confidence_errors", "low_confidence_correct"}
        },
        "calibration_bins.json": {
            "bins": first["confidence"]["calibration_bins"],
            "expected_calibration_error": first["confidence"]["expected_calibration_error"],
        },
        "high_confidence_errors.json": {
            "provenance_is_model_input": False,
            "samples": first["confidence"]["high_confidence_errors"],
        },
        "low_confidence_correct.json": {
            "provenance_is_model_input": False,
            "samples": first["confidence"]["low_confidence_correct"],
        },
        "baseline_comparison.json": first["baseline_comparison"],
        "subgroup_analysis.json": {
            "terminology": "operational subgroups; not human demographic fairness groups",
            "subgroups": first["subgroups"],
        },
        "shortcut_subset_analysis.json": {
            "causal_claim": False,
            "subsets": first["shortcut_subsets"],
        },
        "hard_negative_analysis.json": first["hard_negatives"],
        "feature_error_audit.json": first["feature_error_audit"],
        "reproducibility.json": reproducibility,
    }
    for name, value in artifacts.items():
        write_json(output / name, _public(value))
    plot_paths = write_plots(output, first)
    report_path = base / "docs/MFAI_VALIDATION_EVALUATION_REPORT_V1.md"
    write_report(report_path, first)

    artifact_names = sorted(list(artifacts) + [path.name for path in plot_paths])
    artifact_hashes = {name: sha256_file(output / name) for name in artifact_names}
    integrity = first["integrity"]
    manifest = {
        "evaluation_version": first["evaluation_version"],
        "evaluation_config_hash": integrity["config_hash"],
        "model_candidate_version": integrity["model_config"]["candidate_version"],
        "model_weight_hash": weight_hash_after,
        "architecture_version": integrity["model_config"]["architecture_version"],
        "dataset_version": integrity["processed_manifest"]["dataset_version"],
        "validation_matrix_hash": integrity["processed_manifest"]["validation_matrix_hash"],
        "train_matrix_hash": integrity["processed_manifest"]["train_matrix_hash"],
        "validation_sample_count": first["validation_sample_count"],
        "training_sample_count": first["training_sample_count"],
        "metric_implementation_version": "self_ai.src.baselines.metrics Phase 5 v1 plus Phase 10 class counts",
        "baseline_versions": {"majority": "1.0.0", "linear_softmax": "1.0.0"},
        "test_evaluated": False,
        "model_modified": False,
        "training_performed": False,
        "parameter_updates_performed": False,
        "model_weight_hash_before": weight_hash_before,
        "model_weight_hash_after": weight_hash_after,
        "phase9_metric_match": first["phase9_consistency"]["match"],
        "evaluation_reproducible": reproducibility["passed"],
        "evaluation_artifact_hashes": artifact_hashes,
        "manifest_self_hash": "not stored; avoids circular self-hash",
    }
    write_json(output / "evaluation_manifest.json", manifest)
    first["evaluation_manifest"] = manifest
    first["artifact_hashes"] = artifact_hashes
    first["report_hash"] = sha256_file(report_path)
    return first


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description="Run frozen MFAI-Core Phase 10 evaluation")
    parser.add_argument("--root", type=Path, default=None)
    args = parser.parse_args(argv)
    result = run(args.root)
    print(json.dumps({
        "validation_accuracy": result["validation_metrics"]["accuracy"],
        "validation_macro_f1": result["validation_metrics"]["macro_f1"],
        "validation_errors": result["error_taxonomy"]["total_validation_errors"],
        "evaluation_reproducible": result["reproducibility"]["passed"],
        "model_modified": result["weight_hash_before"] != result["weight_hash_after"],
        "test_evaluated": False,
    }, sort_keys=True))


if __name__ == "__main__":
    main()
