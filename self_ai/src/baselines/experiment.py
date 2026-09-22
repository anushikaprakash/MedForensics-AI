"""Validation-only Phase 5 baseline experiment runner."""

from datetime import datetime, timezone
from importlib.metadata import version as package_version
import json
import platform
from pathlib import Path
import tempfile
import time

import numpy as np

from self_ai.src.data_generation.hashing import sha256_file
from . import BASELINE_SEED, BASELINE_VERSION
from .artifact_io import write_and_verify_json, write_and_verify_weights
from .linear_softmax import LinearSoftmaxClassifier, cross_entropy, numerical_gradient_check
from .majority import MajorityClassPredictor
from .metrics import classification_metrics
from .validators import require_validation_selection, validate_probabilities, validate_training_matrix


def project_root():
    return Path(__file__).resolve().parents[2]


def _load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def verify_processed_artifacts(root=None):
    base = Path(root) if root else project_root()
    processed = base / "data/processed"
    manifest_path = processed / "processed_manifest_v1.json"
    manifest = _load_json(manifest_path)
    expected = {
        "train_matrix_v1.npz": manifest["train_matrix_hash"],
        "validation_matrix_v1.npz": manifest["validation_matrix_hash"],
        "test_matrix_v1.npz": manifest["test_matrix_hash"],
        "preprocessing_state_v1.json": manifest["preprocessing_state_hash"],
        "feature_order_v1.json": manifest["feature_order_hash"],
    }
    actual = {name: sha256_file(processed / name) for name in expected}
    if actual != expected:
        raise ValueError(f"processed dataset hash mismatch: {actual}")
    # Locked-test inspection is deliberately limited to its X shape. Its y array is never read.
    with np.load(processed / "test_matrix_v1.npz", allow_pickle=False) as locked:
        locked_test_X_shape = list(locked["X"].shape)
    if locked_test_X_shape != manifest["test_matrix_shape"]:
        raise ValueError("locked test X shape does not match the processed manifest")
    return {
        "processed_manifest_hash": sha256_file(manifest_path),
        "verified_hashes": actual,
        "locked_test_X_shape": locked_test_X_shape,
        "locked_test_labels_read": False,
        "locked_test_metrics_calculated": False,
        "manifest": manifest,
    }


def load_train_validation(root=None):
    base = Path(root) if root else project_root()
    processed = base / "data/processed"
    arrays = {}
    for split in ("train", "validation"):
        with np.load(processed / f"{split}_matrix_v1.npz", allow_pickle=False) as data:
            arrays[split] = (data["X"].copy(), data["y"].copy())
    return arrays


def select_candidate(results, evaluation_partition="validation", test_artifact=None):
    require_validation_selection(evaluation_partition, test_artifact)
    if not results:
        raise ValueError("at least one completed candidate is required")
    declared_order = {item["candidate_id"]: index for index, item in enumerate(results)}
    return min(
        results,
        key=lambda item: (
            -item["validation_metrics"]["macro_f1"],
            item["validation_loss"],
            item["epochs_completed"],
            declared_order[item["candidate_id"]],
        ),
    )


def _train_candidate(candidate, X_train, y_train, X_validation, y_validation, output_classes):
    model = LinearSoftmaxClassifier(
        X_train.shape[1], output_classes, seed=BASELINE_SEED, initialization_scale=0.01
    )
    started = time.perf_counter()
    history = model.fit(
        X_train,
        y_train,
        X_validation,
        y_validation,
        learning_rate=float(candidate["learning_rate"]),
        epochs=int(candidate["epochs"]),
    )
    training_duration_seconds = time.perf_counter() - started
    train_probabilities = model.predict_proba(X_train)
    validation_probabilities = model.predict_proba(X_validation)
    validate_probabilities(train_probabilities)
    validate_probabilities(validation_probabilities)
    train_predictions = np.argmax(train_probabilities, axis=1).astype(np.int64)
    validation_predictions = np.argmax(validation_probabilities, axis=1).astype(np.int64)
    return {
        "candidate_id": candidate["candidate_id"],
        "learning_rate": float(candidate["learning_rate"]),
        "epochs_requested": int(candidate["epochs"]),
        "epochs_completed": len(history),
        "training_duration_seconds": training_duration_seconds,
        "training_loss": cross_entropy(train_probabilities, y_train),
        "validation_loss": cross_entropy(validation_probabilities, y_validation),
        "training_accuracy": float(np.mean(train_predictions == y_train)),
        "validation_accuracy": float(np.mean(validation_predictions == y_validation)),
        "validation_metrics": None,
        "model": model,
        "history": history,
        "train_predictions": train_predictions,
        "validation_predictions": validation_predictions,
    }


def _public_candidate(result):
    return {
        key: result[key]
        for key in (
            "candidate_id",
            "learning_rate",
            "epochs_requested",
            "epochs_completed",
            "training_duration_seconds",
            "training_loss",
            "validation_loss",
            "training_accuracy",
            "validation_accuracy",
            "validation_metrics",
        )
    }


def _reproducibility(first, candidate, data, class_names):
    second = _train_candidate(candidate, *data, len(class_names))
    second["validation_metrics"] = classification_metrics(
        data[3], second["validation_predictions"], class_names
    )
    with tempfile.TemporaryDirectory(prefix="mfai-baseline-repro-") as directory:
        temp = Path(directory)
        first_hash = write_and_verify_weights(
            temp / "first.npz", first["model"].weights, first["model"].biases
        )
        second_hash = write_and_verify_weights(
            temp / "second.npz", second["model"].weights, second["model"].biases
        )
        first_history_hash = write_and_verify_json(temp / "first_history.json", first["history"])
        second_history_hash = write_and_verify_json(temp / "second_history.json", second["history"])
        first_metrics_hash = write_and_verify_json(
            temp / "first_metrics.json", first["validation_metrics"]
        )
        second_metrics_hash = write_and_verify_json(
            temp / "second_metrics.json", second["validation_metrics"]
        )
    return {
        "weights_identical": bool(np.array_equal(first["model"].weights, second["model"].weights)),
        "biases_identical": bool(np.array_equal(first["model"].biases, second["model"].biases)),
        "training_history_identical": first["history"] == second["history"],
        "validation_predictions_identical": bool(
            np.array_equal(first["validation_predictions"], second["validation_predictions"])
        ),
        "validation_metrics_identical": first["validation_metrics"] == second["validation_metrics"],
        "weights_artifact_hash_identical": first_hash == second_hash,
        "training_history_hash_identical": first_history_hash == second_history_hash,
        "validation_metrics_hash_identical": first_metrics_hash == second_metrics_hash,
        "first_weights_hash": first_hash,
        "second_weights_hash": second_hash,
    }


def _write_plots(metrics_root, history, confusion, class_names):
    import os

    matplotlib_cache = tempfile.TemporaryDirectory(prefix="mfai-matplotlib-")
    os.environ["MPLCONFIGDIR"] = matplotlib_cache.name
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    metrics_root.mkdir(parents=True, exist_ok=True)
    epochs = [row["epoch"] for row in history]
    plot_specs = (
        ("linear_training_loss.png", [row["training_loss"] for row in history], "Training loss", "Cross-entropy"),
        ("linear_validation_loss.png", [row["validation_loss"] for row in history], "Validation loss", "Cross-entropy"),
        ("linear_accuracy.png", None, "Training and validation accuracy", "Accuracy"),
    )
    paths = []
    for filename, values, title, ylabel in plot_specs:
        figure, axis = plt.subplots(figsize=(8, 4.8))
        if values is None:
            axis.plot(epochs, [row["training_accuracy"] for row in history], label="Training")
            axis.plot(epochs, [row["validation_accuracy"] for row in history], label="Validation")
            axis.legend()
        else:
            axis.plot(epochs, values)
        axis.set(title=title, xlabel="Epoch", ylabel=ylabel)
        axis.grid(alpha=0.25)
        figure.tight_layout()
        path = metrics_root / filename
        figure.savefig(path, dpi=150)
        plt.close(figure)
        paths.append(path)
    figure, axis = plt.subplots(figsize=(9, 8))
    image = axis.imshow(np.asarray(confusion), cmap="Blues")
    short_names = [name.replace("_", "\n") for name in class_names]
    axis.set_xticks(range(len(class_names)), labels=short_names, rotation=45, ha="right")
    axis.set_yticks(range(len(class_names)), labels=short_names)
    axis.set(xlabel="Predicted label", ylabel="True label", title="Linear softmax validation confusion matrix")
    for row in range(len(class_names)):
        for column in range(len(class_names)):
            axis.text(column, row, str(confusion[row][column]), ha="center", va="center", fontsize=8)
    figure.colorbar(image, ax=axis)
    figure.tight_layout()
    path = metrics_root / "linear_validation_confusion_matrix.png"
    figure.savefig(path, dpi=150)
    plt.close(figure)
    paths.append(path)
    hashes = {item.name: sha256_file(item) for item in paths}
    matplotlib_cache.cleanup()
    return hashes


def _metric_row(name, majority, linear):
    return f"| {name} | {majority:.6f} | {linear:.6f} |"


def _write_report(path, context):
    majority = context["majority_validation"]
    selected = context["selected"]
    linear = selected["validation_metrics"]
    class_names = context["class_names"]
    experiment_rows = "\n".join(
        f"| `{item['candidate_id']}` | {item['learning_rate']} | {item['epochs_requested']} | {item['epochs_completed']} | {item['training_loss']:.9f} | {item['validation_loss']:.9f} | {item['training_accuracy']:.6f} | {item['validation_accuracy']:.6f} | {item['validation_metrics']['macro_f1']:.6f} |"
        for item in context["experiments"]
    )
    comparison = "\n".join(
        _metric_row(label, majority[key], linear[key])
        for label, key in (
            ("Accuracy", "accuracy"),
            ("Macro precision", "macro_precision"),
            ("Macro recall", "macro_recall"),
            ("Macro F1", "macro_f1"),
            ("Weighted F1", "weighted_f1"),
        )
    )
    confusion_header = "| True \\ Predicted | " + " | ".join(class_names) + " |"
    confusion_rule = "|---|" + "---:|" * len(class_names)
    confusion_rows = "\n".join(
        "| " + class_names[index] + " | " + " | ".join(str(value) for value in row) + " |"
        for index, row in enumerate(linear["confusion_matrix"])
    )
    per_class_rows = "\n".join(
        f"| {item['class_id']} | `{item['class_name']}` | {item['precision']:.6f} | {item['recall']:.6f} | {item['f1']:.6f} | {item['support']} | {item['false_positive_rate']:.6f} | {item['false_negative_rate']:.6f} |"
        for item in linear["per_class"]
    )
    majority_count = context["majority_state"]["training_class_counts"][
        context["majority_state"]["majority_class_name"]
    ]
    content = f"""# MFAI-Core Baseline Benchmark Report v1

## 1. Objective

Establish transparent reference performance before the future nonlinear MFAI-Core neural network. The majority predictor is a trivial reference; the linear-softmax classifier is a trainable, from-scratch linear boundary with no hidden layer.

## 2. Dataset

Dataset v1.0.0 provides 9,850 training rows and 2,090 validation rows, each with 40 features and one of seven canonical labels.

## 3. Locked-test policy

The final test set was not used for baseline fitting, tuning, model selection, or performance evaluation in Phase 5. Its file hash and X shape were verified only; test labels were not read.

## 4. Majority baseline

The majority class is `{context['majority_state']['majority_class_name']}` (ID {context['majority_state']['majority_class_id']}), derived from training labels only: {majority_count} of 9,850 rows ({majority_count / 9850:.6%}). Validation accuracy is {majority['accuracy']:.6f}, macro precision {majority['macro_precision']:.6f}, macro recall {majority['macro_recall']:.6f}, macro F1 {majority['macro_f1']:.6f}, and weighted F1 {majority['weighted_f1']:.6f}.

## 5. Linear softmax baseline

```text
40 inputs -> linear transformation -> 7 logits -> stable softmax
```

There are 280 trainable weights and 7 trainable biases (287 parameters total), with zero hidden layers.

## 6. Mathematics

The implementation explicitly computes `Z = XW + b`; row-wise stabilized softmax; protected multiclass cross-entropy; `dZ = (P - Y) / N`; `dW = X.T @ dZ`; `db = sum(dZ, axis=0)`; and plain gradient descent updates `W -= learning_rate * dW`, `b -= learning_rate * db`.

## 7. Predefined experiments

The complete candidate set was written before execution. All candidates used seed 260816, local `Normal(0, 0.01)` weight initialization, zero biases, full-batch gradient descent, and no early stopping.

| Candidate | LR | Requested epochs | Completed | Training loss | Validation loss | Training accuracy | Validation accuracy | Validation macro F1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
{experiment_rows}

## 8. Selected configuration

Selected `{selected['candidate_id']}`: learning rate {selected['learning_rate']}, {selected['epochs_completed']} completed epochs. The rule fixed before execution was highest validation macro F1, then lowest validation cross-entropy, then fewer epochs, then declaration order.

## 9. Benchmark comparison

| Metric | Majority | Linear Softmax |
|---|---:|---:|
{comparison}

### Linear validation confusion matrix

Rows are true labels; columns are predicted labels.

{confusion_header}
{confusion_rule}
{confusion_rows}

### Linear validation per-class metrics

| ID | Label | Precision | Recall | F1 | Support | FPR | FNR |
|---:|---|---:|---:|---:|---:|---:|---:|
{per_class_rows}

### Gradient and reproducibility checks

The finite-difference check used epsilon {context['gradient_check']['epsilon']} and passed with maximum absolute error {context['gradient_check']['maximum_absolute_error']:.12g} against tolerance {context['gradient_check']['tolerance']}. Repeating the selected run with the same seed reproduced identical weights, biases, history, validation predictions, metrics, and deterministic artifact hashes.

## 10. Limitations

The data are synthetic, templated, and not representative of real prevalence. Phase 3/4 found strong feature-label correlations, so high validation performance may reflect generator shortcuts. A linear boundary cannot model general nonlinear structure, sequence networks are absent, there are no hidden layers, and locked-test performance remains unevaluated. These results do not establish intelligence, real-hospital validity, clinical safety, forensic proof, or legal conclusions.

## 11. Next step

Phase 6 may begin the from-scratch neural-network mathematical foundation only after explicit authorization. Phase 5 does not implement the final MFAI-Core neural network.
"""
    path.write_text(content, encoding="utf-8", newline="\n")


def run():
    root = project_root()
    integrity = verify_processed_artifacts(root)
    experiment_config_path = root / "experiments/baseline_v1_experiments.json"
    experiment_config = _load_json(experiment_config_path)
    if experiment_config.get("candidate_set_finalized_before_execution") is not True:
        raise ValueError("candidate set was not finalized before execution")
    class_names = [
        item["name"]
        for item in sorted(
            _load_json(root / "config/label_map_v1.json")["labels"], key=lambda item: item["id"]
        )
    ]
    data = load_train_validation(root)
    X_train, y_train = data["train"]
    X_validation, y_validation = data["validation"]
    feature_order = _load_json(root / "data/processed/feature_order_v1.json")
    validate_training_matrix(X_train, y_train, 9850, feature_order["feature_count"], len(class_names))
    validate_training_matrix(X_validation, y_validation, 2090, feature_order["feature_count"], len(class_names))

    majority_model = MajorityClassPredictor(class_names).fit(y_train, partition="train")
    majority_train_metrics = classification_metrics(y_train, majority_model.predict(X_train), class_names)
    majority_validation_metrics = classification_metrics(
        y_validation, majority_model.predict(X_validation), class_names
    )

    gradient_check = numerical_gradient_check()
    if not gradient_check["passed"]:
        raise RuntimeError(f"linear-softmax gradient check failed: {gradient_check}")

    completed = []
    for candidate in experiment_config["candidates"]:
        result = _train_candidate(
            candidate, X_train, y_train, X_validation, y_validation, len(class_names)
        )
        result["validation_metrics"] = classification_metrics(
            y_validation, result["validation_predictions"], class_names
        )
        completed.append(result)
    selected = select_candidate(completed, evaluation_partition="validation", test_artifact=None)
    selected_config = next(
        candidate
        for candidate in experiment_config["candidates"]
        if candidate["candidate_id"] == selected["candidate_id"]
    )
    reproducibility = _reproducibility(
        selected,
        selected_config,
        (X_train, y_train, X_validation, y_validation),
        class_names,
    )
    if not all(value for key, value in reproducibility.items() if key.endswith("identical")):
        raise RuntimeError(f"selected baseline was not reproducible: {reproducibility}")

    majority_root = root / "baselines/majority_v1"
    linear_root = root / "baselines/linear_softmax_v1"
    metrics_root = root / "metrics/baseline_v1"
    majority_root.mkdir(parents=True, exist_ok=True)
    linear_root.mkdir(parents=True, exist_ok=True)
    metrics_root.mkdir(parents=True, exist_ok=True)

    majority_state = majority_model.state()
    majority_metrics = {"training": majority_train_metrics, "validation": majority_validation_metrics}
    majority_hashes = {
        "config.json": write_and_verify_json(majority_root / "config.json", majority_state),
        "validation_metrics.json": write_and_verify_json(
            majority_root / "validation_metrics.json", majority_metrics
        ),
    }
    write_and_verify_json(
        majority_root / "artifact_hashes.json",
        {"sha256": majority_hashes, "self_hash": "not stored; avoids circular self-hash"},
    )

    linear_config = {
        "baseline_name": "linear_softmax",
        "baseline_version": BASELINE_VERSION,
        "baseline_parameter_notice": "Baseline parameters only; not final MFAI-Core neural-network weights.",
        "architecture": "single linear transformation followed by stable softmax",
        "input_features": X_train.shape[1],
        "output_classes": len(class_names),
        "hidden_layers": 0,
        "trainable_weights": int(selected["model"].weights.size),
        "trainable_biases": int(selected["model"].biases.size),
        "total_parameters": int(selected["model"].weights.size + selected["model"].biases.size),
        "random_seed": BASELINE_SEED,
        "weight_initialization": "NumPy default_rng(seed).normal(mean=0, standard_deviation=0.01)",
        "bias_initialization": "zeros",
        "weight_origin": "randomly initialized locally",
        "pretrained_weights": False,
        "external_model": False,
        "optimizer": "full-batch plain gradient descent",
        "learning_rate": selected["learning_rate"],
        "epochs_requested": selected["epochs_requested"],
        "epochs_completed": selected["epochs_completed"],
        "training_duration_seconds": selected["training_duration_seconds"],
        "early_stopping_enabled": False,
        "early_stopping_patience": None,
        "loss_epsilon": 1e-12,
        "selected_by": experiment_config["selection_policy"],
    }
    linear_metrics = {
        "training": classification_metrics(y_train, selected["train_predictions"], class_names),
        "validation": selected["validation_metrics"],
        "training_loss_final": selected["training_loss"],
        "validation_loss_final": selected["validation_loss"],
        "validation_loss_best": min(row["validation_loss"] for row in selected["history"]),
        "test_evaluated": False,
    }
    training_manifest = {
        "baseline_name": "linear_softmax",
        "baseline_version": BASELINE_VERSION,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "random_seed": BASELINE_SEED,
        "dataset_version": integrity["manifest"]["dataset_version"],
        "processed_dataset_manifest_hash": integrity["processed_manifest_hash"],
        "processed_artifact_hashes": integrity["verified_hashes"],
        "feature_schema_version": integrity["manifest"]["feature_schema_version"],
        "feature_order_version": feature_order["feature_order_version"],
        "label_map_version": integrity["manifest"]["label_schema_version"],
        "train_sample_count": X_train.shape[0],
        "validation_sample_count": X_validation.shape[0],
        "input_features": X_train.shape[1],
        "output_classes": len(class_names),
        "weight_initialization": linear_config["weight_initialization"],
        "bias_initialization": linear_config["bias_initialization"],
        "weight_origin": "randomly initialized locally",
        "learning_rate": selected["learning_rate"],
        "epochs_requested": selected["epochs_requested"],
        "epochs_completed": selected["epochs_completed"],
        "early_stopping_enabled": False,
        "early_stopping_patience": None,
        "training_loss_final": selected["training_loss"],
        "validation_loss_best": linear_metrics["validation_loss_best"],
        "validation_metrics": selected["validation_metrics"],
        "gradient_check": gradient_check,
        "reproducibility": reproducibility,
        "test_evaluated": False,
        "test_labels_read": False,
        "pretrained_model_used": False,
        "pretrained_weights_used": False,
        "external_AI_used": False,
        "external_dataset_used": False,
        "Python_version": platform.python_version(),
        "NumPy_version": np.__version__,
        "Matplotlib_version": package_version("matplotlib"),
        "platform": platform.platform(),
        "source_code_revision": "unavailable; workspace is not a Git worktree",
    }
    linear_hashes = {
        "weights.npz": write_and_verify_weights(
            linear_root / "weights.npz", selected["model"].weights, selected["model"].biases
        ),
        "config.json": write_and_verify_json(linear_root / "config.json", linear_config),
        "training_history.json": write_and_verify_json(
            linear_root / "training_history.json", selected["history"]
        ),
        "validation_metrics.json": write_and_verify_json(
            linear_root / "validation_metrics.json", linear_metrics
        ),
        "training_manifest.json": write_and_verify_json(
            linear_root / "training_manifest.json", training_manifest
        ),
    }
    write_and_verify_json(
        linear_root / "artifact_hashes.json",
        {"sha256": linear_hashes, "self_hash": "not stored; avoids circular self-hash"},
    )

    plot_hashes = _write_plots(
        metrics_root,
        selected["history"],
        selected["validation_metrics"]["confusion_matrix"],
        class_names,
    )
    public_experiments = [_public_candidate(item) for item in completed]
    experiment_summary = {
        "experiment_set": experiment_config,
        "processed_integrity": {key: value for key, value in integrity.items() if key != "manifest"},
        "gradient_check": gradient_check,
        "majority_state": majority_state,
        "majority_training_metrics": majority_train_metrics,
        "majority_validation_metrics": majority_validation_metrics,
        "experiments": public_experiments,
        "selected_candidate_id": selected["candidate_id"],
        "selection_policy": experiment_config["selection_policy"],
        "reproducibility": reproducibility,
        "visualization_hashes": plot_hashes,
        "test_metrics_calculated": False,
        "test_labels_used_for_tuning": False,
        "test_labels_used_for_model_selection": False,
    }
    experiment_summary_hash = write_and_verify_json(
        metrics_root / "experiment_results.json", experiment_summary
    )
    write_and_verify_json(
        metrics_root / "artifact_hashes.json",
        {
            "sha256": {"experiment_results.json": experiment_summary_hash, **plot_hashes},
            "self_hash": "not stored; avoids circular self-hash",
        },
    )
    report_context = {
        "class_names": class_names,
        "majority_state": majority_state,
        "majority_validation": majority_validation_metrics,
        "experiments": public_experiments,
        "selected": _public_candidate(selected),
        "gradient_check": gradient_check,
        "reproducibility": reproducibility,
        "locked_test": {
            "hash_verified": True,
            "X_shape": integrity["locked_test_X_shape"],
            "labels_read": False,
            "metrics_calculated": False,
        },
    }
    _write_report(root / "docs/BASELINE_BENCHMARK_REPORT_V1.md", report_context)
    return experiment_summary


def main():
    result = run()
    selected = next(
        item for item in result["experiments"] if item["candidate_id"] == result["selected_candidate_id"]
    )
    print(json.dumps({
        "majority_class": result["majority_state"]["majority_class_name"],
        "selected_candidate": result["selected_candidate_id"],
        "validation_accuracy": selected["validation_metrics"]["accuracy"],
        "validation_macro_f1": selected["validation_metrics"]["macro_f1"],
        "test_evaluated": False,
    }, sort_keys=True))


if __name__ == "__main__":
    main()
