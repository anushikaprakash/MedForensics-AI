"""From-scratch Phase 9 mini-batch training engine and reproducible CLI."""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
import math
import platform
from pathlib import Path
import sys
import time

import numpy as np

from self_ai.src.baselines.metrics import classification_metrics
from self_ai.src.data_generation.hashing import sha256_file
from self_ai.src.neural_network.architecture import count_parameters, load_canonical_architecture
from self_ai.src.neural_network.backward import loss_and_backward
from self_ai.src.neural_network.losses import categorical_cross_entropy
from self_ai.src.neural_network.network import MFAINetwork

from .artifact_io import (
    write_candidate_hash_manifest,
    write_json_verified,
    write_parameter_file,
    write_text_verified,
    write_training_plots,
    verify_candidate_hash_manifest,
)
from .batching import epoch_permutation, iterate_minibatches
from .checkpoint import (
    assign_parameters,
    copy_parameters,
    load_best_checkpoint,
    save_best_checkpoint,
)
from .early_stopping import EarlyStopping
from .exceptions import TrainingDataError, TrainingNumericalError
from .history import EpochRecord, TrainingHistory
from .optimizer import apply_gradient_descent
from .training_config import TrainingConfig, load_training_config
from .validators import (
    TrainValidationData,
    load_train_validation_data,
    require_finite_parameters,
    require_finite_scalar,
)


@dataclass(frozen=True, slots=True)
class EvaluationSnapshot:
    loss: float
    metrics: dict[str, object]
    predictions: np.ndarray


@dataclass(frozen=True, slots=True)
class TrainingRunResult:
    history: TrainingHistory
    initial_training: EvaluationSnapshot
    initial_validation: EvaluationSnapshot
    restored_training: EvaluationSnapshot
    restored_validation: EvaluationSnapshot
    initial_parameters: tuple
    best_epoch: int
    stopping_epoch: int
    best_validation_loss: float
    stopped_due_to_patience: bool
    best_checkpoint_restored: bool
    epochs_completed: int
    batches_per_epoch: int
    all_gradients_finite: bool
    all_parameters_finite: bool
    weight_change_norms: dict[str, float]
    bias_change_norms: dict[str, float]
    duration_seconds: float
    checkpoint_metadata: dict[str, object] | None


def evaluate_network(
    network: MFAINetwork,
    X,
    y,
    *,
    class_names: tuple[str, ...],
    partition_name: str,
) -> EvaluationSnapshot:
    """Forward-only TRAIN/VALIDATION evaluation; no backward or update is called."""
    if partition_name not in {"training", "validation"}:
        raise TrainingDataError("evaluation is restricted to training and validation")
    result = network.forward(X)
    loss = require_finite_scalar(
        categorical_cross_entropy(result.probabilities, y),
        name=f"{partition_name} loss",
    )
    predictions = np.argmax(result.probabilities, axis=1).astype(np.int64)
    metrics = classification_metrics(y, predictions, class_names)
    return EvaluationSnapshot(loss, metrics, predictions)


def _gradient_norm(gradients) -> float:
    squared = 0.0
    for layer in gradients.layers:
        squared += float(np.sum(layer.d_weights * layer.d_weights))
        squared += float(np.sum(layer.d_biases * layer.d_biases))
    return require_finite_scalar(math.sqrt(squared), name="gradient norm")


def _change_norms(initial_parameters, trained_parameters):
    weight_norms = {}
    bias_norms = {}
    for initial, trained in zip(initial_parameters, trained_parameters, strict=True):
        weight_norms[initial.layer_name] = float(np.linalg.norm(trained.weights - initial.weights))
        bias_norms[initial.layer_name] = float(np.linalg.norm(trained.biases - initial.biases))
    return weight_norms, bias_norms


def train_network(
    network: MFAINetwork,
    data: TrainValidationData,
    config: TrainingConfig,
    *,
    training_config_hash: str,
    checkpoint_directory: str | Path | None = None,
) -> TrainingRunResult:
    """Train with our Phase 8 gradients and validation-loss-only model selection."""
    if network.architecture.input_features != data.feature_count:
        raise TrainingDataError("network input width does not match training data")
    if network.architecture.output_classes != data.class_count:
        raise TrainingDataError("network output width does not match training labels")
    class_names = network.label_map.names
    initial_parameters = copy_parameters(network.parameters)
    initial_training = evaluate_network(
        network, data.X_train, data.y_train, class_names=class_names, partition_name="training"
    )
    initial_validation = evaluate_network(
        network,
        data.X_validation,
        data.y_validation,
        class_names=class_names,
        partition_name="validation",
    )
    history = TrainingHistory()
    stopper = EarlyStopping(config.patience, config.minimum_delta)
    best_parameters = None
    checkpoint_metadata = None
    batches_per_epoch = math.ceil(data.X_train.shape[0] / config.batch_size)
    started = time.perf_counter()

    for epoch in range(1, config.maximum_epochs + 1):
        order = epoch_permutation(
            data.X_train.shape[0], shuffle_seed=config.shuffle_seed, epoch=epoch
        )
        order_hash = hashlib.sha256(np.asarray(order, dtype=np.int64).tobytes()).hexdigest()
        batch_gradient_norms = []
        for batch_number, batch in enumerate(
            iterate_minibatches(
                data.X_train,
                data.y_train,
                data.sample_ids_train,
                batch_size=config.batch_size,
                shuffle_seed=config.shuffle_seed,
                epoch=epoch,
                permutation=order,
            ),
            start=1,
        ):
            try:
                backward_result = loss_and_backward(network, batch.X, batch.y)
                require_finite_scalar(backward_result.loss, name="mini-batch loss")
                gradients = backward_result.backward_result.gradients
                if not gradients.all_finite():
                    raise TrainingNumericalError("mini-batch gradients are not finite")
                batch_gradient_norms.append(_gradient_norm(gradients))
                apply_gradient_descent(
                    network.parameters,
                    gradients,
                    learning_rate=config.learning_rate,
                )
                require_finite_parameters(network.parameters)
            except (ValueError, FloatingPointError) as exc:
                raise TrainingNumericalError(
                    f"training stopped safely at epoch {epoch}, batch {batch_number}: {exc}"
                ) from exc

        training_snapshot = evaluate_network(
            network,
            data.X_train,
            data.y_train,
            class_names=class_names,
            partition_name="training",
        )
        validation_snapshot = evaluate_network(
            network,
            data.X_validation,
            data.y_validation,
            class_names=class_names,
            partition_name="validation",
        )
        history.append(
            EpochRecord(
                epoch=epoch,
                training_loss=training_snapshot.loss,
                validation_loss=validation_snapshot.loss,
                training_accuracy=float(training_snapshot.metrics["accuracy"]),
                validation_accuracy=float(validation_snapshot.metrics["accuracy"]),
                validation_macro_f1=float(validation_snapshot.metrics["macro_f1"]),
                learning_rate=float(config.learning_rate),
                mean_gradient_norm=float(np.mean(batch_gradient_norms)),
                maximum_gradient_norm=float(np.max(batch_gradient_norms)),
                batch_order_hash=order_hash,
            )
        )
        improved, should_stop = stopper.observe_validation_loss(
            epoch=epoch,
            validation_loss=validation_snapshot.loss,
        )
        if improved:
            best_parameters = copy_parameters(network.parameters)
            if checkpoint_directory is not None:
                checkpoint_metadata = save_best_checkpoint(
                    checkpoint_directory,
                    network.parameters,
                    network.architecture,
                    epoch=epoch,
                    validation_loss=validation_snapshot.loss,
                    dataset_version=config.dataset_version,
                    training_config_hash=training_config_hash,
                )
        if should_stop:
            break

    if best_parameters is None:
        raise TrainingNumericalError("training produced no finite validation checkpoint")
    if checkpoint_directory is not None:
        restored, loaded_metadata = load_best_checkpoint(
            checkpoint_directory,
            network.architecture,
            expected_training_config_hash=training_config_hash,
        )
        assign_parameters(network.parameters, restored)
        checkpoint_metadata = loaded_metadata
    else:
        assign_parameters(network.parameters, best_parameters)
    network.trained = True
    require_finite_parameters(network.parameters)
    restored_training = evaluate_network(
        network, data.X_train, data.y_train, class_names=class_names, partition_name="training"
    )
    restored_validation = evaluate_network(
        network,
        data.X_validation,
        data.y_validation,
        class_names=class_names,
        partition_name="validation",
    )
    weight_norms, bias_norms = _change_norms(initial_parameters, network.parameters)
    return TrainingRunResult(
        history=history,
        initial_training=initial_training,
        initial_validation=initial_validation,
        restored_training=restored_training,
        restored_validation=restored_validation,
        initial_parameters=initial_parameters,
        best_epoch=stopper.best_epoch,
        stopping_epoch=history.records[-1].epoch,
        best_validation_loss=stopper.best_validation_loss,
        stopped_due_to_patience=stopper.stopped,
        best_checkpoint_restored=True,
        epochs_completed=len(history.records),
        batches_per_epoch=batches_per_epoch,
        all_gradients_finite=True,
        all_parameters_finite=True,
        weight_change_norms=weight_norms,
        bias_change_norms=bias_norms,
        duration_seconds=float(time.perf_counter() - started),
        checkpoint_metadata=checkpoint_metadata,
    )


def _verify_processed_inputs(root: Path) -> tuple[dict[str, object], dict[str, str]]:
    manifest_path = root / "data/processed/processed_manifest_v1.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    paths = {
        "train_matrix": root / "data/processed/train_matrix_v1.npz",
        "validation_matrix": root / "data/processed/validation_matrix_v1.npz",
        "preprocessing_state": root / "data/processed/preprocessing_state_v1.json",
        "feature_order": root / "data/processed/feature_order_v1.json",
    }
    hashes = {name: sha256_file(path) for name, path in paths.items()}
    expected = {
        "train_matrix": manifest["train_matrix_hash"],
        "validation_matrix": manifest["validation_matrix_hash"],
        "preprocessing_state": manifest["preprocessing_state_hash"],
        "feature_order": manifest["feature_order_hash"],
    }
    if hashes != expected:
        raise TrainingDataError(f"processed source integrity failure: {hashes}")
    return manifest, hashes


def _parameters_identical(first, second) -> bool:
    return all(
        left.layer_name == right.layer_name
        and np.array_equal(left.weights, right.weights)
        and np.array_equal(left.biases, right.biases)
        for left, right in zip(first, second, strict=True)
    )


def _candidate_readme(result: TrainingRunResult, trained_hash: str, initial_hash: str) -> str:
    return f"""# MFAI-Core Phase 9 Candidate

This is the first genuinely trained MFAI-Core neural-network candidate. It is not a final production release.

- Architecture: `40 -> 32 -> 16 -> 7`
- Best epoch: `{result.best_epoch}`
- Stopping epoch: `{result.stopping_epoch}`
- Restored validation loss: `{result.restored_validation.loss}`
- Restored validation macro F1: `{result.restored_validation.metrics['macro_f1']}`
- Initial parameter SHA-256: `{initial_hash}`
- Trained parameter SHA-256: `{trained_hash}`
- Locked test evaluated: `NO`

Weights began with local seeded He-normal random initialization and changed only through our own forward propagation, cross-entropy, backpropagation, and plain gradient-descent update on synthetic TRAIN data. VALIDATION controlled early stopping and best-checkpoint selection. No pretrained model, external dataset, external AI service, or baseline weight was used.

The synthetic dataset has documented shortcut risks. These results do not establish real-hospital validity, clinical safety, forensic proof, calibration, or production readiness.
"""


def run_phase9(config_path: str | Path) -> dict[str, object]:
    """Execute the frozen main run, an identical reproduction, and artifact creation."""
    config_file = Path(config_path).resolve()
    root = Path(__file__).resolve().parents[2]
    config = load_training_config(config_file)
    config_hash = sha256_file(config_file)
    processed_manifest, source_hashes = _verify_processed_inputs(root)
    architecture = load_canonical_architecture(root)
    data = load_train_validation_data(
        root,
        feature_count=architecture.input_features,
        class_count=architecture.output_classes,
    )

    candidate_root = root / "models/model_v1_candidate"
    checkpoint_root = root / "checkpoints/phase9"
    experiment_root = root / "experiments/phase9"
    metrics_root = root / "metrics/training_v1"
    network = MFAINetwork.from_canonical(seed=config.initialization_seed, self_ai_root=root)
    initial_hash = write_parameter_file(
        experiment_root / "initial_parameters.npz", network.parameters
    )
    main_result = train_network(
        network,
        data,
        config,
        training_config_hash=config_hash,
        checkpoint_directory=checkpoint_root,
    )
    trained_hash = write_parameter_file(candidate_root / "weights.npz", network.parameters)

    repeated_network = MFAINetwork.from_canonical(
        seed=config.initialization_seed, self_ai_root=root
    )
    repeated_initial_parameters = copy_parameters(repeated_network.parameters)
    repeated_result = train_network(
        repeated_network,
        data,
        config,
        training_config_hash=config_hash,
        checkpoint_directory=None,
    )
    repeated_weights_hash = write_parameter_file(
        experiment_root / "reproducibility_weights.npz", repeated_network.parameters
    )

    history_payload = {
        "experiment_id": config.experiment_id,
        "records": main_result.history.as_list(),
        "test_evaluated": False,
    }
    repeated_history_payload = {
        "experiment_id": config.experiment_id,
        "records": repeated_result.history.as_list(),
        "test_evaluated": False,
    }
    metrics_payload = {
        "initial_training_loss": main_result.initial_training.loss,
        "initial_validation_loss": main_result.initial_validation.loss,
        "training": main_result.restored_training.metrics,
        "training_loss": main_result.restored_training.loss,
        "validation": main_result.restored_validation.metrics,
        "validation_loss": main_result.restored_validation.loss,
        "test_evaluated": False,
    }
    repeated_metrics_payload = {
        "initial_training_loss": repeated_result.initial_training.loss,
        "initial_validation_loss": repeated_result.initial_validation.loss,
        "training": repeated_result.restored_training.metrics,
        "training_loss": repeated_result.restored_training.loss,
        "validation": repeated_result.restored_validation.metrics,
        "validation_loss": repeated_result.restored_validation.loss,
        "test_evaluated": False,
    }
    history_hash = write_json_verified(candidate_root / "training_history.json", history_payload)
    metrics_hash = write_json_verified(candidate_root / "validation_metrics.json", metrics_payload)
    repeated_history_hash = write_json_verified(
        experiment_root / "reproducibility_history.json", repeated_history_payload
    )
    repeated_metrics_hash = write_json_verified(
        experiment_root / "reproducibility_validation_metrics.json",
        repeated_metrics_payload,
    )

    reproducibility = {
        "initial_parameters_identical": _parameters_identical(
            main_result.initial_parameters, repeated_initial_parameters
        ),
        "batch_order_identical": [
            item.batch_order_hash for item in main_result.history.records
        ]
        == [item.batch_order_hash for item in repeated_result.history.records],
        "epoch_history_identical": history_payload == repeated_history_payload,
        "best_epoch_identical": main_result.best_epoch == repeated_result.best_epoch,
        "stopping_epoch_identical": (
            main_result.stopping_epoch == repeated_result.stopping_epoch
        ),
        "final_weights_identical": _parameters_identical(
            network.parameters, repeated_network.parameters
        ),
        "validation_predictions_identical": np.array_equal(
            main_result.restored_validation.predictions,
            repeated_result.restored_validation.predictions,
        ),
        "validation_metrics_identical": metrics_payload == repeated_metrics_payload,
        "trained_weights_artifact_hash_identical": trained_hash == repeated_weights_hash,
        "training_history_artifact_hash_identical": history_hash == repeated_history_hash,
        "validation_metrics_artifact_hash_identical": metrics_hash == repeated_metrics_hash,
    }
    if not all(reproducibility.values()):
        raise RuntimeError(f"Phase 9 reproducibility verification failed: {reproducibility}")

    model_config = {
        "model_name": config.model_name,
        "candidate_version": config.candidate_version,
        "candidate_status": "trained Phase 9 candidate; not production release",
        "architecture_version": architecture.version,
        "input_features": architecture.input_features,
        "hidden_widths": list(architecture.hidden_widths),
        "output_classes": architecture.output_classes,
        "layers": [
            {
                "name": layer.name,
                "input_size": layer.input_size,
                "output_size": layer.output_size,
                "activation": layer.activation,
            }
            for layer in architecture.layers
        ],
        "training_config_hash": config_hash,
        "trained": True,
        "test_evaluated": False,
    }
    write_json_verified(candidate_root / "model_config.json", model_config)

    majority = json.loads(
        (root / "baselines/majority_v1/validation_metrics.json").read_text(encoding="utf-8")
    )["validation"]
    linear = json.loads(
        (root / "baselines/linear_softmax_v1/validation_metrics.json").read_text(
            encoding="utf-8"
        )
    )["validation"]
    baseline_comparison = {
        "partition": "validation only",
        "majority": {key: majority[key] for key in ("accuracy", "macro_precision", "macro_recall", "macro_f1", "weighted_f1")},
        "linear_softmax": {key: linear[key] for key in ("accuracy", "macro_precision", "macro_recall", "macro_f1", "weighted_f1")},
        "mfai_core_candidate": {
            key: main_result.restored_validation.metrics[key]
            for key in ("accuracy", "macro_precision", "macro_recall", "macro_f1", "weighted_f1")
        },
    }
    checkpoint_hashes = {
        "best_checkpoint.npz": sha256_file(checkpoint_root / "best_checkpoint.npz"),
        "best_checkpoint_metadata.json": sha256_file(
            checkpoint_root / "best_checkpoint_metadata.json"
        ),
    }
    counts = count_parameters(architecture)
    training_manifest = {
        "model_name": config.model_name,
        "candidate_version": config.candidate_version,
        "architecture_version": architecture.version,
        "dataset_version": config.dataset_version,
        "processed_dataset_manifest_hash": sha256_file(
            root / "data/processed/processed_manifest_v1.json"
        ),
        "train_matrix_hash": source_hashes["train_matrix"],
        "validation_matrix_hash": source_hashes["validation_matrix"],
        "preprocessing_state_hash": source_hashes["preprocessing_state"],
        "feature_order_hash": source_hashes["feature_order"],
        "feature_schema_version": architecture.feature_schema_version,
        "feature_order_version": "1.0.0",
        "label_map_version": architecture.label_map_version,
        "initialization_method": config.initialization_method,
        "initialization_seed": config.initialization_seed,
        "initial_parameter_hash": initial_hash,
        "shuffle_seed": config.shuffle_seed,
        "shuffle_policy": config.shuffle_policy,
        "batch_size": config.batch_size,
        "batches_per_epoch": main_result.batches_per_epoch,
        "learning_rate": config.learning_rate,
        "maximum_epochs": config.maximum_epochs,
        "epochs_completed": main_result.epochs_completed,
        "early_stopping": config.early_stopping,
        "patience": config.patience,
        "minimum_delta": config.minimum_delta,
        "selection_metric": config.selection_metric,
        "best_epoch": main_result.best_epoch,
        "best_validation_loss": main_result.best_validation_loss,
        "stopping_epoch": main_result.stopping_epoch,
        "stopped_due_to_patience": main_result.stopped_due_to_patience,
        "best_checkpoint_restored": main_result.best_checkpoint_restored,
        "initial_training_loss": main_result.initial_training.loss,
        "initial_validation_loss": main_result.initial_validation.loss,
        "final_training_loss": main_result.restored_training.loss,
        "final_validation_loss": main_result.restored_validation.loss,
        "final_training_accuracy": main_result.restored_training.metrics["accuracy"],
        "final_validation_accuracy": main_result.restored_validation.metrics["accuracy"],
        "final_validation_macro_f1": main_result.restored_validation.metrics["macro_f1"],
        "trained_parameter_hash": trained_hash,
        "weight_change_norms": main_result.weight_change_norms,
        "bias_change_norms": main_result.bias_change_norms,
        "train_sample_count": int(data.X_train.shape[0]),
        "validation_sample_count": int(data.X_validation.shape[0]),
        "total_trainable_parameters": counts.total,
        "all_gradients_finite": main_result.all_gradients_finite,
        "all_parameters_finite": main_result.all_parameters_finite,
        "gradient_clipping_used": False,
        "training_duration_seconds": main_result.duration_seconds,
        "reproducibility_run_duration_seconds": repeated_result.duration_seconds,
        "reproducibility": reproducibility,
        "checkpoint_hashes": checkpoint_hashes,
        "baseline_comparison": baseline_comparison,
        "training_config_hash": config_hash,
        "test_evaluated": False,
        "test_labels_read": False,
        "test_used_for_training": False,
        "test_used_for_tuning": False,
        "pretrained_model_used": False,
        "pretrained_weights_used": False,
        "external_AI_used": False,
        "external_dataset_used": False,
        "real_patient_data_used": False,
        "baseline_weights_loaded": False,
        "Python_version": platform.python_version(),
        "NumPy_version": np.__version__,
        "platform": platform.platform(),
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_code_revision": "unavailable; workspace is not a Git worktree",
        "training_command": (
            ".\\.venv\\Scripts\\python.exe -m self_ai.src.training.trainer "
            "--config self_ai/config/training_config_v1.json"
        ),
    }
    write_json_verified(candidate_root / "training_manifest.json", training_manifest)
    write_text_verified(
        candidate_root / "README.md",
        _candidate_readme(main_result, trained_hash, initial_hash),
    )
    artifact_manifest = write_candidate_hash_manifest(
        candidate_root,
        [
            "weights.npz",
            "model_config.json",
            "training_manifest.json",
            "training_history.json",
            "validation_metrics.json",
            "README.md",
        ],
    )
    verify_candidate_hash_manifest(candidate_root)
    plot_paths = write_training_plots(history_payload["records"], metrics_root)
    summary = {
        "status": "PASS",
        "candidate_root": str(candidate_root),
        "initial_parameter_hash": initial_hash,
        "trained_parameter_hash": trained_hash,
        "epochs_completed": main_result.epochs_completed,
        "best_epoch": main_result.best_epoch,
        "stopping_epoch": main_result.stopping_epoch,
        "training_loss": main_result.restored_training.loss,
        "validation_loss": main_result.restored_validation.loss,
        "training_accuracy": main_result.restored_training.metrics["accuracy"],
        "validation_accuracy": main_result.restored_validation.metrics["accuracy"],
        "validation_macro_f1": main_result.restored_validation.metrics["macro_f1"],
        "reproducibility": reproducibility,
        "candidate_artifact_hashes": artifact_manifest["sha256"],
        "plots": [str(path) for path in plot_paths],
        "test_evaluated": False,
    }
    write_json_verified(metrics_root / "training_summary_v1.json", summary)
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Train the Phase 9 MFAI-Core candidate")
    parser.add_argument("--config", required=True, help="Frozen Phase 9 JSON configuration")
    args = parser.parse_args(argv)
    summary = run_phase9(args.config)
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
