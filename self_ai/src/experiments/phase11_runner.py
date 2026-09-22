"""Execute the frozen Phase 11 candidate set in stable order and promote its winner."""

from __future__ import annotations

import argparse
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import shutil

import numpy as np

from self_ai.src.data_generation.hashing import sha256_file
from self_ai.src.evaluation.validators import verify_integrity as verify_phase10_integrity
from self_ai.src.neural_network.architecture import count_parameters, load_canonical_architecture
from self_ai.src.neural_network.network import MFAINetwork
from self_ai.src.neural_network.prediction import load_label_map
from self_ai.src.preprocessing.artifact_io import write_json
from self_ai.src.training.artifact_io import verify_candidate_hash_manifest
from self_ai.src.training.checkpoint import load_parameter_file, write_parameter_file
from self_ai.src.training.trainer import train_network
from self_ai.src.training.validators import load_train_validation_data

from .analysis import array_hash, candidate_diagnostics, load_reference_result, parameter_content_hash
from .config import build_architecture, load_experiment_config, phase11_training_config
from .reporting import write_plots, write_report
from .selection import select_candidate


def _canonical_hash(value) -> str:
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _public(value):
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, dict):
        return {key: _public(item) for key, item in value.items() if not key.startswith("_")}
    if isinstance(value, (list, tuple)):
        return [_public(item) for item in value]
    if isinstance(value, np.integer):
        return int(value)
    if isinstance(value, np.floating):
        return float(value)
    return value


def _artifact_manifest(directory: Path, names: list[str]) -> dict:
    value = {
        "algorithm": "SHA-256",
        "sha256": {name: sha256_file(directory / name) for name in sorted(names)},
        "self_hash": "not stored; avoids circular self-hash",
    }
    write_json(directory / "artifact_hashes.json", value)
    return value


def _reproducibility_core(item: dict) -> dict:
    return {
        "candidate_id": item["candidate_id"],
        "training_history": item["_history_records"],
        "best_epoch": item["best_epoch"],
        "stopping_epoch": item["stopping_epoch"],
        "weight_file_hash": item["weight_file_hash"],
        "validation_prediction_hash": item["validation_prediction_hash"],
        "validation_metrics": {
            "loss": item["validation_loss"],
            "accuracy": item["validation_accuracy"],
            "macro_precision": item["validation_macro_precision"],
            "macro_recall": item["validation_macro_recall"],
            "macro_f1": item["validation_macro_f1"],
            "weighted_f1": item["validation_weighted_f1"],
            "per_class": item["per_class"],
            "confusion_matrix": item["confusion_matrix"],
        },
    }


def _verify_gate(root: Path) -> dict:
    log = (root / "docs/AI_RESEARCH_LOG.md").read_text(encoding="utf-8")
    if "PHASE 10 STATUS: PASS" not in log:
        raise RuntimeError("Phase 10 status is not PASS")
    candidate_root = root / "models/model_v1_candidate"
    candidate_results = verify_candidate_hash_manifest(candidate_root)
    if not all(candidate_results.values()):
        raise RuntimeError("A0 artifact hash verification failed")
    phase10 = verify_phase10_integrity(root)
    evaluation_manifest = json.loads(
        (root / "metrics/evaluation_v1/evaluation_manifest.json").read_text(encoding="utf-8")
    )
    if evaluation_manifest["model_modified"] or evaluation_manifest["test_evaluated"]:
        raise RuntimeError("Phase 10 did not preserve the required model/final-partition boundary")
    return {"phase10": phase10, "evaluation_manifest": evaluation_manifest}


def _candidate_config_payload(candidate: dict, architecture, config_hash: str, common: dict) -> dict:
    counts = count_parameters(architecture)
    return {
        "candidate": candidate,
        "candidate_config_hash": config_hash,
        "architecture_version": architecture.version,
        "weight_count": counts.weights,
        "bias_count": counts.biases,
        "total_parameters": counts.total,
        "dataset_controls": common,
        "initialization_origin": "fresh local seeded He-normal random parameters",
        "warm_start": False,
        "transfer_learning": False,
        "baseline_weights_loaded": False,
        "reference_weights_loaded": False,
        "other_candidate_weights_loaded": False,
        "test_evaluated": False,
    }


def _train_one(root: Path, data, candidate: dict, common: dict, output: Path) -> dict:
    architecture = build_architecture(candidate)
    training_config = phase11_training_config(root, candidate)
    candidate_hash = _canonical_hash(candidate)
    network = MFAINetwork.from_architecture(
        architecture,
        seed=candidate["initialization_seed"],
        label_map_path=root / "config/label_map_v1.json",
    )
    initial_content_hash = parameter_content_hash(network.parameters)
    run_result = train_network(
        network,
        data,
        training_config,
        training_config_hash=candidate_hash,
        checkpoint_directory=None,
    )
    trained_content_hash = parameter_content_hash(network.parameters)
    if initial_content_hash == trained_content_hash:
        raise RuntimeError(f"{candidate['candidate_id']} parameters did not change")
    diagnostics = candidate_diagnostics(
        network,
        data,
        run_result,
        root,
        json.loads((root / "config/evaluation_config_v1.json").read_text(encoding="utf-8")),
    )
    output.mkdir(parents=True, exist_ok=True)
    weight_hash = write_parameter_file(output / "weights.npz", network.parameters)
    config_payload = _candidate_config_payload(candidate, architecture, candidate_hash, common)
    write_json(output / "config.json", config_payload)
    history_records = run_result.history.as_list()
    write_json(output / "training_history.json", {"candidate_id": candidate["candidate_id"], "records": history_records})
    item = {
        "candidate_id": candidate["candidate_id"],
        "source": "fresh Phase 11 random initialization",
        "architecture": candidate["architecture"],
        "architecture_text": " -> ".join(str(value) for value in candidate["architecture"]),
        "architecture_version": architecture.version,
        "learning_rate": candidate["learning_rate"],
        "batch_size": candidate["batch_size"],
        "maximum_epochs": candidate["maximum_epochs"],
        "patience": candidate["patience"],
        "minimum_delta": candidate["minimum_delta"],
        "initialization_seed": candidate["initialization_seed"],
        "shuffle_seed": candidate["shuffle_seed"],
        "controlled_change": candidate["controlled_change"],
        "epochs_completed": run_result.epochs_completed,
        "best_epoch": run_result.best_epoch,
        "stopping_epoch": run_result.stopping_epoch,
        "stopped_due_to_patience": run_result.stopped_due_to_patience,
        "best_checkpoint_restored": run_result.best_checkpoint_restored,
        "training_duration_seconds": run_result.duration_seconds,
        "all_gradients_finite": run_result.all_gradients_finite,
        "all_parameters_finite": run_result.all_parameters_finite,
        "initial_parameter_content_hash": initial_content_hash,
        "trained_parameter_content_hash": trained_content_hash,
        "weight_file_hash": weight_hash,
        "candidate_config_hash": candidate_hash,
        **diagnostics,
        "test_evaluated": False,
        "pretrained_model_used": False,
        "pretrained_weights_used": False,
        "external_AI_used": False,
        "external_dataset_used": False,
        "_history_records": history_records,
        "_network": network,
    }
    public_metrics = _public(item)
    public_metrics.pop("validation_predictions", None)
    public_metrics.pop("validation_probabilities", None)
    write_json(output / "metrics.json", public_metrics)
    core = _reproducibility_core(item)
    write_json(output / "reproducibility_core.json", core)
    hashes = _artifact_manifest(
        output,
        ["weights.npz", "config.json", "training_history.json", "metrics.json", "reproducibility_core.json"],
    )
    item["candidate_artifact_hashes"] = hashes["sha256"]
    item["reproducibility_core_hash"] = sha256_file(output / "reproducibility_core.json")
    return item


def _reference_internal(root: Path, data) -> dict:
    item = load_reference_result(root)
    architecture = load_canonical_architecture(root)
    parameters = load_parameter_file(root / "models/model_v1_candidate/weights.npz", architecture)
    network = MFAINetwork(
        architecture,
        parameters,
        initialization_seed=260816,
        label_map=load_label_map(root / "config/label_map_v1.json"),
    )
    network.trained = True
    predictions = np.argmax(network.forward(data.X_validation).probabilities, axis=1).astype(np.int64)
    history = json.loads(
        (root / "models/model_v1_candidate/training_history.json").read_text(encoding="utf-8")
    )["records"]
    item["trained_parameter_content_hash"] = parameter_content_hash(network.parameters)
    item["weight_file_hash"] = sha256_file(root / "models/model_v1_candidate/weights.npz")
    item["validation_prediction_hash"] = array_hash(predictions)
    item["_history_records"] = history
    item["_network"] = network
    return item


def _candidate_definition(config: dict, candidate_id: str) -> dict:
    if candidate_id == "A0":
        value = dict(config["reference_candidate"])
        value["controlled_change"] = "reference_reproduction"
        return value
    return next(item for item in config["candidates"] if item["candidate_id"] == candidate_id)


def _verify_reproduction(primary: dict, repeated: dict, primary_core_hash: str, repeat_root: Path) -> dict:
    repeated_core_hash = sha256_file(repeat_root / "reproducibility_core.json")
    checks = {
        "training_history_identical": primary["_history_records"] == repeated["_history_records"],
        "best_epoch_identical": primary["best_epoch"] == repeated["best_epoch"],
        "stopping_epoch_identical": primary["stopping_epoch"] == repeated["stopping_epoch"],
        "weights_identical": primary["weight_file_hash"] == repeated["weight_file_hash"],
        "validation_predictions_identical": primary["validation_prediction_hash"] == repeated["validation_prediction_hash"],
        "validation_metrics_identical": _reproducibility_core(primary)["validation_metrics"]
        == _reproducibility_core(repeated)["validation_metrics"],
        "artifact_hashes_identical": primary_core_hash == repeated_core_hash,
        "primary_core_hash": primary_core_hash,
        "repeated_core_hash": repeated_core_hash,
    }
    checks["passed"] = all(value for key, value in checks.items() if key.endswith("identical"))
    if not checks["passed"]:
        raise RuntimeError(f"selected candidate reproduction failed: {checks}")
    return checks


def _promote(root: Path, selected: dict, decision: dict, results: list[dict], config_hash: str, reproducibility: dict) -> dict:
    target = root / "models/model_v1_optimized_candidate"
    target.mkdir(parents=True, exist_ok=True)
    weight_hash = write_parameter_file(target / "weights.npz", selected["_network"].parameters)
    model_config = {
        "model_name": "MFAI-Core Optimized Candidate v1",
        "optimized_candidate_version": "1.0.0-phase11-optimized-candidate",
        "source_candidate_id": selected["candidate_id"],
        "architecture": selected["architecture"],
        "architecture_version": selected.get("architecture_version", "1.0.0"),
        "input_features": 40,
        "output_classes": 7,
        "total_parameters": selected["total_parameters"],
        "trained": True,
        "production_release": False,
        "test_evaluated": False,
    }
    write_json(target / "model_config.json", model_config)
    write_json(target / "training_history.json", {"candidate_id": selected["candidate_id"], "records": selected["_history_records"]})
    training_manifest = {
        "training_phase": 11,
        "source_candidate_id": selected["candidate_id"],
        "initial_parameter_content_hash": selected["initial_parameter_content_hash"],
        "trained_parameter_content_hash": selected["trained_parameter_content_hash"],
        "weight_file_hash": weight_hash,
        "candidate_config_hash": selected.get("candidate_config_hash"),
        "phase11_experiment_config_hash": config_hash,
        "architecture": selected["architecture"],
        "total_parameters": selected["total_parameters"],
        "learning_rate": selected["learning_rate"],
        "batch_size": selected["batch_size"],
        "initialization_seed": selected.get("initialization_seed", 260816),
        "shuffle_seed": selected.get("shuffle_seed", 260816),
        "epochs_completed": selected["epochs_completed"],
        "best_epoch": selected["best_epoch"],
        "stopping_epoch": selected["stopping_epoch"],
        "all_candidates_started_from_random_weights": True,
        "our_training_engine_used": True,
        "pretrained_model_used": False,
        "pretrained_weights_used": False,
        "external_AI_used": False,
        "external_dataset_used": False,
        "test_evaluated": False,
    }
    write_json(target / "training_manifest.json", training_manifest)
    validation_metrics = {
        key: _public(selected[key])
        for key in (
            "validation_loss", "validation_accuracy", "validation_macro_precision",
            "validation_macro_recall", "validation_macro_f1", "validation_weighted_f1",
            "per_class", "confusion_matrix", "error_taxonomy", "hard_negative", "confidence",
            "train_validation_gap",
        )
    }
    validation_metrics["test_evaluated"] = False
    write_json(target / "validation_metrics.json", validation_metrics)
    all_results = [
        {
            "candidate_id": item["candidate_id"],
            "architecture": item["architecture"],
            "total_parameters": item["total_parameters"],
            "validation_macro_f1": item["validation_macro_f1"],
            "validation_loss": item["validation_loss"],
        }
        for item in results
    ]
    selection_manifest = {
        "selection_version": "1.0.0",
        "selected_candidate_id": selected["candidate_id"],
        "selection_primary_metric": "validation_macro_f1",
        "selection_primary_value": selected["validation_macro_f1"],
        "tie_breaker_metric": "validation_loss",
        "practical_tolerance": decision["practical_f1_tolerance"],
        "complexity_rule": "fewest parameters within the practical-equivalence pool",
        "reference_candidate": "A0",
        "all_candidate_results": all_results,
        "decision": decision,
        "selected_candidate_reproducibility": reproducibility,
        "test_evaluated": False,
        "selected_using_validation_only": True,
    }
    write_json(target / "selection_manifest.json", selection_manifest)
    readme = f"""# MFAI-Core Optimized Candidate v1

This is the Phase 11 validation-selected research candidate. It is not a final production model.

- Source candidate: `{selected['candidate_id']}`
- Architecture: `{' -> '.join(str(value) for value in selected['architecture'])}`
- Total parameters: `{selected['total_parameters']}`
- Validation macro F1: `{selected['validation_macro_f1']}`
- Validation loss: `{selected['validation_loss']}`
- Weight SHA-256: `{weight_hash}`
- Locked final test evaluated: `NO`

The source candidate began from fresh local seeded random parameters and was trained using our own NumPy training engine on synthetic TRAIN data. VALIDATION controlled early stopping and the predeclared candidate-selection rule. No pretrained weights, transfer learning, baseline weights, external AI, or final-test result was used.
"""
    (target / "README.md").write_text(readme, encoding="utf-8", newline="\n")
    hashes = _artifact_manifest(
        target,
        [
            "weights.npz", "model_config.json", "training_manifest.json", "training_history.json",
            "validation_metrics.json", "selection_manifest.json", "README.md",
        ],
    )
    return {
        "root": str(target),
        "weight_hash": weight_hash,
        "training_manifest_hash": hashes["sha256"]["training_manifest.json"],
        "selection_manifest_hash": hashes["sha256"]["selection_manifest.json"],
        "artifact_hashes": hashes["sha256"],
    }


def run(root: str | Path | None = None) -> dict:
    base = Path(root) if root is not None else Path(__file__).resolve().parents[2]
    gate = _verify_gate(base)
    config_path = base / "config/phase11_experiments_v1.json"
    config = load_experiment_config(config_path)
    config_hash = sha256_file(config_path)
    common = config["common_controls"]
    for name, relative in (
        ("train_matrix_hash", "data/processed/train_matrix_v1.npz"),
        ("validation_matrix_hash", "data/processed/validation_matrix_v1.npz"),
        ("preprocessing_state_hash", "data/processed/preprocessing_state_v1.json"),
        ("feature_order_hash", "data/processed/feature_order_v1.json"),
    ):
        if sha256_file(base / relative) != common[name]:
            raise RuntimeError(f"frozen data control failed: {name}")
    architecture = load_canonical_architecture(base)
    data = load_train_validation_data(
        base, feature_count=architecture.input_features, class_count=architecture.output_classes
    )
    experiment_root = base / "experiments/phase11"
    experiment_root.mkdir(parents=True, exist_ok=True)
    a0_hash_before = sha256_file(base / "models/model_v1_candidate/weights.npz")
    reference = _reference_internal(base, data)
    write_json(experiment_root / "A0_reference.json", _public(reference))
    a0_core = _reproducibility_core(reference)
    write_json(experiment_root / "A0_reproducibility_core.json", a0_core)
    results = [reference]
    for candidate in config["candidates"]:
        results.append(
            _train_one(base, data, candidate, common, experiment_root / candidate["candidate_id"])
        )
    selected_public, decision = select_candidate(results, config["selection_policy"])
    selected = next(item for item in results if item["candidate_id"] == selected_public["candidate_id"])
    reproduction_root = experiment_root / "selected_reproduction"
    repeated = _train_one(
        base,
        data,
        _candidate_definition(config, selected["candidate_id"]),
        common,
        reproduction_root,
    )
    primary_core_hash = (
        sha256_file(experiment_root / "A0_reproducibility_core.json")
        if selected["candidate_id"] == "A0"
        else selected["reproducibility_core_hash"]
    )
    reproducibility = _verify_reproduction(selected, repeated, primary_core_hash, reproduction_root)
    write_json(experiment_root / "selected_reproducibility.json", reproducibility)

    public_results = []
    for item in results:
        value = _public(item)
        value.pop("validation_predictions", None)
        value.pop("validation_probabilities", None)
        public_results.append(value)
    write_json(
        experiment_root / "candidate_comparison.json",
        {
            "selection_policy": config["selection_policy"],
            "candidate_results": public_results,
            "selection_decision": decision,
            "test_evaluated": False,
        },
    )
    class_names = list(reference["_network"].label_map.names)
    plot_paths = write_plots(experiment_root, public_results, class_names)
    report_path = base / "docs/MFAI_PHASE11_EXPERIMENT_REPORT_V1.md"
    write_report(report_path, config, public_results, decision, reproducibility)
    promotion = _promote(base, selected, decision, results, config_hash, reproducibility)
    a0_hash_after = sha256_file(base / "models/model_v1_candidate/weights.npz")
    if a0_hash_before != a0_hash_after:
        raise RuntimeError("A0 changed during Phase 11")
    experiment_manifest = {
        "experiment_version": config["experiment_version"],
        "date": "2026-08-18",
        "dataset_version": common["dataset_version"],
        "train_hash": common["train_matrix_hash"],
        "validation_hash": common["validation_matrix_hash"],
        "preprocessing_state_hash": common["preprocessing_state_hash"],
        "feature_order_hash": common["feature_order_hash"],
        "feature_schema_version": common["feature_schema_version"],
        "label_map_version": common["label_map_version"],
        "predeclared_candidate_config_hash": config_hash,
        "candidate_ids": [item["candidate_id"] for item in results],
        "new_candidate_ids": [item["candidate_id"] for item in config["candidates"]],
        "selection_policy": config["selection_policy"],
        "selection_decision": decision,
        "selected_candidate_id": selected["candidate_id"],
        "selected_reproducibility": reproducibility,
        "reference_weight_hash_before": a0_hash_before,
        "reference_weight_hash_after": a0_hash_after,
        "reference_modified": False,
        "candidate_summaries": [
            {
                "candidate_id": item["candidate_id"],
                "architecture": item["architecture"],
                "total_parameters": item["total_parameters"],
                "learning_rate": item["learning_rate"],
                "batch_size": item["batch_size"],
                "epochs_completed": item["epochs_completed"],
                "best_epoch": item["best_epoch"],
                "validation_loss": item["validation_loss"],
                "validation_accuracy": item["validation_accuracy"],
                "validation_macro_f1": item["validation_macro_f1"],
                "weight_file_hash": item["weight_file_hash"],
                "initial_parameter_content_hash": item["initial_parameter_content_hash"],
                "trained_parameter_content_hash": item["trained_parameter_content_hash"],
            }
            for item in results
        ],
        "plot_hashes": {path.name: sha256_file(path) for path in plot_paths},
        "report_hash": sha256_file(report_path),
        "promotion": promotion,
        "test_evaluated": False,
        "pretrained_model_used": False,
        "pretrained_weights_used": False,
        "external_AI_used": False,
        "external_dataset_used": False,
        "real_patient_data_used": False,
        "automated_hyperparameter_search_used": False,
        "all_candidates_started_from_random_weights": True,
        "our_training_engine_used": True,
        "phase10_gate_passed": True,
    }
    write_json(experiment_root / "experiment_manifest.json", experiment_manifest)
    return {
        "selected_candidate_id": selected["candidate_id"],
        "selected_validation_macro_f1": selected["validation_macro_f1"],
        "selected_validation_loss": selected["validation_loss"],
        "selected_total_parameters": selected["total_parameters"],
        "reproducible": reproducibility["passed"],
        "a0_modified": a0_hash_before != a0_hash_after,
        "test_evaluated": False,
        "candidate_count": len(results),
        "gate": gate["evaluation_manifest"]["phase9_metric_match"],
    }


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description="Run frozen MFAI-Core Phase 11 experiments")
    parser.add_argument("--root", type=Path, default=None)
    args = parser.parse_args(argv)
    print(json.dumps(run(args.root), sort_keys=True))


if __name__ == "__main__":
    main()
