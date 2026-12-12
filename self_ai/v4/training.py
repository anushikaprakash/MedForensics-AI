"""Validation-led MFAI-Core v4 candidate comparison, freeze, and one-time test."""

from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path
import shutil
import time
from typing import Any

import numpy as np

from .contracts import CORRELATION_STATES, LABELS, MODEL_NAME, MODEL_VERSION, SEQUENCE_LENGTH
from .dataset import SequencePartition, audit_no_leakage, build_dataset, load_development
from .metrics import binary_metrics, classification_metrics, membership_f1
from .models import CANDIDATES, CandidateSpec, SequenceCandidate, cross_entropy, spsa_encoder_step, train_head_step


def _write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _sha256(path: Path) -> str:
    digest = sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _temperature_scale(probabilities: np.ndarray, temperature: float) -> np.ndarray:
    logits = np.log(np.clip(probabilities, 1e-12, 1.0)) / temperature
    logits -= logits.max(axis=1, keepdims=True)
    exponential = np.exp(logits)
    return exponential / exponential.sum(axis=1, keepdims=True)


def choose_temperature(probabilities: np.ndarray, labels: np.ndarray) -> float:
    candidates = np.linspace(0.65, 2.0, 28)
    return float(min(candidates, key=lambda value: cross_entropy(_temperature_scale(probabilities, float(value)), labels)))


def _class_predictions(probabilities: np.ndarray, normal_threshold: float) -> np.ndarray:
    anomalies = 1 + np.argmax(probabilities[:, 1:], axis=1)
    return np.where(probabilities[:, 0] >= normal_threshold, 0, anomalies).astype(np.int64)


def choose_normal_threshold(probabilities: np.ndarray, labels: np.ndarray) -> tuple[float, dict[str, Any]]:
    evaluated = []
    for threshold in np.linspace(0.10, 0.75, 66):
        metrics = classification_metrics(labels, _class_predictions(probabilities, float(threshold)), LABELS)
        evaluated.append((float(threshold), metrics))
    viable = [item for item in evaluated if item[1]["normal_recall"] >= 0.80 and item[1]["anomaly_macro_recall"] >= 0.75]
    pool = viable or [item for item in evaluated if item[1]["normal_recall"] >= 0.75] or evaluated
    return max(
        pool,
        key=lambda item: (
            item[1]["macro_f1"],
            item[1]["balanced_accuracy"],
            item[1]["normal_recall"],
            item[1]["anomaly_macro_recall"],
        ),
    )


def choose_correlation_threshold(probabilities: np.ndarray, labels: np.ndarray) -> tuple[float, dict[str, float]]:
    attack_probability = probabilities[:, 1:].sum(axis=1)
    truth = labels > 0
    choices = []
    for threshold in np.linspace(0.20, 0.80, 61):
        metrics = binary_metrics(truth, attack_probability >= threshold)
        choices.append((float(threshold), metrics))
    return max(choices, key=lambda item: (item[1]["f1"], item[1]["recall"], -item[1]["false_merge_rate"]))


def choose_membership_threshold(probability: np.ndarray, labels: np.ndarray, mask: np.ndarray) -> tuple[float, float]:
    choices = [(float(threshold), membership_f1(labels, probability, mask, float(threshold))) for threshold in np.linspace(0.25, 0.75, 51)]
    return max(choices, key=lambda item: item[1])


def evaluate(
    model: SequenceCandidate,
    data: SequencePartition,
    *,
    temperature: float,
    normal_threshold: float,
    correlation_threshold: float,
    membership_threshold: float,
) -> dict[str, Any]:
    start = time.perf_counter()
    output = model.predict_proba(data.features, data.mask)
    duration = time.perf_counter() - start
    class_probabilities = _temperature_scale(output["class_probabilities"], temperature)
    class_prediction = _class_predictions(class_probabilities, normal_threshold)
    correlation_probability = output["correlation_probabilities"]
    attack_probability = correlation_probability[:, 1:].sum(axis=1)
    correlation_binary = attack_probability >= correlation_threshold
    metrics = classification_metrics(data.labels, class_prediction, LABELS)
    correlation = binary_metrics(data.correlation > 0, correlation_binary)
    metrics.update(
        {
            "classification_loss": cross_entropy(class_probabilities, data.labels),
            "correlation_precision": correlation["precision"],
            "correlation_recall": correlation["recall"],
            "correlation_f1": correlation["f1"],
            "false_merge_rate": correlation["false_merge_rate"],
            "false_split_rate": correlation["false_split_rate"],
            "event_membership_f1": membership_f1(
                data.membership, output["membership_probability"], data.mask, membership_threshold
            ),
            "inference_latency_ms_per_sequence": 1000.0 * duration / max(1, data.labels.size),
            "sequence_count": int(data.labels.size),
            "event_count": int(data.mask.sum()),
        }
    )
    return metrics


def _time_to_detection(
    model: SequenceCandidate,
    data: SequencePartition,
    *,
    temperature: float,
    normal_threshold: float,
    correlation_threshold: float,
) -> dict[str, float]:
    detections = []
    eligible = np.flatnonzero(data.correlation > 0)[:120]
    for index in eligible:
        length = int(data.mask[index].sum())
        detected = length
        for prefix in range(2, length + 1):
            features = data.features[index:index + 1].copy()
            mask = data.mask[index:index + 1].copy()
            features[:, prefix:] = 0.0
            mask[:, prefix:] = 0.0
            output = model.predict_proba(features, mask)
            class_probabilities = _temperature_scale(output["class_probabilities"], temperature)
            predicted = int(_class_predictions(class_probabilities, normal_threshold)[0])
            attack = float(output["correlation_probabilities"][0, 1:].sum()) >= correlation_threshold
            if predicted != 0 and attack:
                detected = prefix
                break
        detections.append(detected)
    if not detections:
        return {"median_events": 0.0, "mean_events": 0.0, "median_seconds_estimate": 0.0}
    return {
        "median_events": float(np.median(detections)),
        "mean_events": float(np.mean(detections)),
        "median_seconds_estimate": float(np.median(detections) * 20.0),
    }


def train_candidate(spec: CandidateSpec, train: SequencePartition, validation: SequencePartition) -> tuple[SequenceCandidate, dict[str, Any]]:
    model = SequenceCandidate(spec)
    rng = np.random.default_rng(spec.seed + 77)
    initial_encoder = {name: value.copy() for name, value in model.parameters.items() if name in model.encoder_names}
    history = []
    for epoch in range(1, spec.epochs + 1):
        order = rng.permutation(train.labels.size)
        losses = []
        for start in range(0, train.labels.size, spec.batch_size):
            take = order[start:start + spec.batch_size]
            losses.append(
                train_head_step(
                    model,
                    train.features[take],
                    train.mask[take],
                    train.labels[take],
                    train.correlation[take],
                    train.membership[take],
                    spec.head_learning_rate,
                )
            )
        spsa_take = order[: min(160, order.size)]
        positive, negative = spsa_encoder_step(
            model,
            train.features[spsa_take],
            train.mask[spsa_take],
            train.labels[spsa_take],
            train.correlation[spsa_take],
            train.membership[spsa_take],
            spec.encoder_learning_rate,
            spec.perturbation,
            rng,
        )
        validation_output = model.predict_proba(validation.features, validation.mask)
        history.append(
            {
                "epoch": epoch,
                "training_combined_loss": float(np.mean(losses)),
                "spsa_positive_loss": positive,
                "spsa_negative_loss": negative,
                "validation_classification_loss": cross_entropy(validation_output["class_probabilities"], validation.labels),
            }
        )

    output = model.predict_proba(validation.features, validation.mask)
    temperature = choose_temperature(output["class_probabilities"], validation.labels)
    calibrated = _temperature_scale(output["class_probabilities"], temperature)
    normal_threshold, threshold_metrics = choose_normal_threshold(calibrated, validation.labels)
    correlation_threshold, _ = choose_correlation_threshold(output["correlation_probabilities"], validation.correlation)
    membership_threshold, _ = choose_membership_threshold(output["membership_probability"], validation.membership, validation.mask)
    metrics = evaluate(
        model,
        validation,
        temperature=temperature,
        normal_threshold=normal_threshold,
        correlation_threshold=correlation_threshold,
        membership_threshold=membership_threshold,
    )
    changed = {
        name: float(np.linalg.norm(model.parameters[name] - initial_encoder[name]))
        for name in initial_encoder
    }
    metadata = {
        "family": spec.family,
        "seed": spec.seed,
        "epochs_requested": spec.epochs,
        "epochs_completed": len(history),
        "batch_size": spec.batch_size,
        "head_learning_rate": spec.head_learning_rate,
        "encoder_learning_rate": spec.encoder_learning_rate,
        "spsa_perturbation": spec.perturbation,
        "temperature": temperature,
        "normal_threshold": normal_threshold,
        "correlation_threshold": correlation_threshold,
        "membership_threshold": membership_threshold,
        "parameter_count": model.parameter_count,
        "encoder_parameter_change_norms": changed,
        "all_encoder_parameters_updated": all(value > 0.0 for value in changed.values()),
        "history": history,
        "validation_metrics": metrics,
        "threshold_selection_metrics": threshold_metrics,
        "pretrained_model_used": False,
        "pretrained_weights_used": False,
        "selection_partition": "VALIDATION_V4 only",
    }
    return model, metadata


def _selection_key(item: dict[str, Any]) -> tuple[float, ...]:
    metrics = item["validation_metrics"]
    normal_gate = 1.0 if metrics["normal_recall"] >= 0.80 else (0.5 if metrics["normal_recall"] >= 0.75 else 0.0)
    catastrophic = min(row["recall"] for row in metrics["per_class"][1:]) < 0.50
    return (
        0.0 if catastrophic else normal_gate,
        metrics["macro_f1"],
        metrics["balanced_accuracy"],
        metrics["anomaly_macro_recall"],
        metrics["correlation_f1"],
        -float(item["parameter_count"]),
    )


def _freeze_candidate(
    project_root: Path,
    candidate_root: Path,
    selected: dict[str, Any],
    dataset_manifest: dict[str, Any],
) -> dict[str, Any]:
    release = project_root / "self_ai" / "v4" / "release_candidate"
    if release.exists():
        shutil.rmtree(release)
    shutil.copytree(candidate_root, release)
    source_names = ("contracts.py", "dataset.py", "metrics.py", "models.py", "training.py", "inference.py", "adapters.py", "correlation.py")
    source_hashes = {
        name: _sha256(project_root / "self_ai" / "v4" / name)
        for name in source_names
        if (project_root / "self_ai" / "v4" / name).exists()
    }
    files = {
        "architecture.json": _sha256(release / "architecture.json"),
        "metadata.json": _sha256(release / "metadata.json"),
        "weights.npz": _sha256(release / "weights.npz"),
    }
    identity_material = json.dumps({"files": files, "source_hashes": source_hashes}, sort_keys=True).encode("utf-8")
    model_hash = sha256(identity_material).hexdigest()
    freeze = {
        "model_name": MODEL_NAME,
        "model_version": MODEL_VERSION,
        "winning_architecture": selected["family"],
        "why_selected": "validation-only multi-objective ranking: NORMAL recall gate, macro F1, balanced accuracy, anomaly recall, correlation F1, then simplicity",
        "model_hash": model_hash,
        "files": files,
        "runtime_source_hashes": source_hashes,
        "dataset_manifest_hash": _sha256(project_root / "self_ai" / "v4" / "dataset" / "dataset_manifest_v4.json"),
        "dataset_counts": {key: value["sequence_count"] for key, value in dataset_manifest["partitions"].items()},
        "sequence_policy": {
            "window_seconds": 900,
            "maximum_events": SEQUENCE_LENGTH,
            "ordering": "ascending timestamp; stable event ID tie-break",
            "eligible_relationship": "any shared actor/account, source, destination/host, device, session, evidence source, or case plus temporal proximity",
        },
        "thresholds": {
            "normal": selected["normal_threshold"],
            "correlation": selected["correlation_threshold"],
            "membership": selected["membership_threshold"],
            "temperature": selected["temperature"],
        },
        "locked_test_access_before_freeze": 0,
        "external_blind_evaluation_before_freeze": False,
        "pretrained": False,
        "promoted": False,
    }
    _write_json(release / "FREEZE_MANIFEST.json", freeze)
    return freeze


def run_development(project_root: str | Path) -> dict[str, Any]:
    root = Path(project_root)
    v4_root = root / "self_ai" / "v4"
    dataset_root = v4_root / "dataset"
    manifest = build_dataset(dataset_root)
    leakage = audit_no_leakage(dataset_root)
    if not leakage["passed"] or leakage["source_identity_feature_present"]:
        raise RuntimeError(f"v4 leakage audit failed: {leakage}")
    _write_json(v4_root / "research" / "leakage_audit.json", leakage)
    train = load_development(dataset_root, "train_v4")
    validation = load_development(dataset_root, "validation_v4")
    robustness = load_development(dataset_root, "robustness_v4")

    candidates_root = v4_root / "candidates"
    results = []
    for spec in CANDIDATES:
        model, metadata = train_candidate(spec, train, validation)
        robustness_metrics = evaluate(
            model,
            robustness,
            temperature=metadata["temperature"],
            normal_threshold=metadata["normal_threshold"],
            correlation_threshold=metadata["correlation_threshold"],
            membership_threshold=metadata["membership_threshold"],
        )
        metadata["robustness_metrics_diagnostic_only"] = robustness_metrics
        candidate_path = candidates_root / spec.family.lower()
        model.save(candidate_path, metadata)
        results.append(metadata)

    selected = max(results, key=_selection_key)
    selected_root = candidates_root / selected["family"].lower()
    freeze = _freeze_candidate(root, selected_root, selected, manifest)
    comparison = {
        "selection_partition": "VALIDATION_V4 only",
        "robustness_used_for_selection": False,
        "locked_test_used_for_selection": False,
        "external_data_used_for_selection": False,
        "candidates": results,
        "winner": selected["family"],
        "winner_model_hash": freeze["model_hash"],
    }
    _write_json(v4_root / "research" / "candidate_comparison.json", comparison)
    return comparison


def evaluate_locked_once(project_root: str | Path) -> dict[str, Any]:
    root = Path(project_root)
    dataset_root = root / "self_ai" / "v4" / "dataset"
    release = root / "self_ai" / "v4" / "release_candidate"
    governance_path = dataset_root / "locked_test_governance.json"
    governance = json.loads(governance_path.read_text(encoding="utf-8"))
    if governance["access_count"] != 0 or governance["evaluation_count"] != 0:
        raise RuntimeError("LOCKED_TEST_V4 has already been consumed")
    freeze = json.loads((release / "FREEZE_MANIFEST.json").read_text(encoding="utf-8"))
    model, metadata = SequenceCandidate.load(release)

    public = np.load(dataset_root / "locked_test_v4.npz")
    truth = np.load(dataset_root / "protected" / "locked_test_v4_truth.npz")
    locked = SequencePartition(
        public["features"], public["mask"], truth["labels"], truth["correlation"], truth["membership"], []
    )
    metrics = evaluate(
        model,
        locked,
        temperature=metadata["temperature"],
        normal_threshold=metadata["normal_threshold"],
        correlation_threshold=metadata["correlation_threshold"],
        membership_threshold=metadata["membership_threshold"],
    )
    metrics["time_to_detection"] = _time_to_detection(
        model,
        locked,
        temperature=metadata["temperature"],
        normal_threshold=metadata["normal_threshold"],
        correlation_threshold=metadata["correlation_threshold"],
    )
    report = {
        "status": "IMMUTABLE ONE-TIME RESULT",
        "partition": "LOCKED_TEST_V4",
        "model_hash": freeze["model_hash"],
        "post_test_tuning": "NONE",
        "used_for_model_selection": False,
        "metrics": metrics,
    }
    report_path = release / "LOCKED_TEST_V4_FINAL_REPORT.json"
    _write_json(report_path, report)
    governance.update(
        {
            "status": "CONSUMED ONCE",
            "access_count": 1,
            "evaluation_count": 1,
            "used_for_selection": False,
            "model_hash": freeze["model_hash"],
            "report_sha256": _sha256(report_path),
            "post_test_tuning": "NONE",
        }
    )
    _write_json(governance_path, governance)
    return report


def run_full_research(project_root: str | Path) -> dict[str, Any]:
    comparison = run_development(project_root)
    locked = evaluate_locked_once(project_root)
    return {"comparison": comparison, "locked_test": locked}
