"""Domain-balanced V4.1 development, OOD selection, calibration, and freeze."""

from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path
import shutil
import time
from typing import Any

import numpy as np

from self_ai.v3.feature_contract import LABELS
from self_ai.v4.metrics import binary_metrics, classification_metrics, membership_f1

from .contracts import ACTIVE_FEATURES, CORRELATION_STATES, MODEL_NAME, MODEL_VERSION
from .dataset import V41Partition, build_development, load_saved
from .features import contract as feature_contract, sequence_summary
from .models import (
    DomainGeneralizedGRU,
    V41Spec,
    cross_entropy,
    spsa_encoder_step,
    train_head_step,
)


def _write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _sha256(path: Path) -> str:
    digest = sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def temperature_scale(probabilities: np.ndarray, temperature: float) -> np.ndarray:
    logits = np.log(np.clip(probabilities, 1e-12, 1.0)) / temperature
    logits -= logits.max(axis=1, keepdims=True)
    exponential = np.exp(logits)
    return exponential / exponential.sum(axis=1, keepdims=True)


def choose_temperature(probabilities: np.ndarray, labels: np.ndarray) -> float:
    choices = np.geomspace(0.05, 3.0, 80)
    return float(min(choices, key=lambda value: cross_entropy(temperature_scale(probabilities, float(value)), labels)))


def class_predictions(
    probabilities: np.ndarray,
    normal_threshold: float,
    anomaly_probability: np.ndarray | None = None,
) -> np.ndarray:
    anomaly = 1 + np.argmax(probabilities[:, 1:], axis=1)
    normal_score = probabilities[:, 0] if anomaly_probability is None else 1.0 - anomaly_probability
    return np.where(normal_score >= normal_threshold, 0, anomaly).astype(np.int64)


def _domain_summary(labels: np.ndarray, predicted: np.ndarray, domains: np.ndarray) -> dict[str, Any]:
    result = {}
    for domain in sorted(set(domains.tolist())):
        take = domains == domain
        metrics = classification_metrics(labels[take], predicted[take], LABELS)
        anomaly = labels[take] != 0
        metrics["supported_anomaly_recall"] = float(np.mean(predicted[take][anomaly] != 0)) if np.any(anomaly) else None
        result[domain] = metrics
    return result


def choose_normal_threshold(
    probabilities: np.ndarray,
    anomaly_probability: np.ndarray,
    data: V41Partition,
) -> tuple[float, dict[str, Any]]:
    choices = []
    for threshold in np.linspace(0.08, 0.82, 75):
        predicted = class_predictions(probabilities, float(threshold), anomaly_probability)
        overall = classification_metrics(data.labels, predicted, LABELS)
        domains = _domain_summary(data.labels, predicted, data.domains)
        normal_recalls = [
            domains[name]["normal_recall"]
            for name in ("MERIDIAN", "LANL", "JUICE")
            if name in domains and domains[name]["per_class"][0]["support"] > 0
        ]
        juice_attack = domains.get("JUICE", {}).get("supported_anomaly_recall")
        choices.append(
            {
                "threshold": float(threshold),
                "overall": overall,
                "domains": domains,
                "normal_recall_floor": min(normal_recalls) if normal_recalls else 0.0,
                "juice_attack_recall": float(juice_attack or 0.0),
            }
        )
    viable = [
        row for row in choices
        if row["normal_recall_floor"] >= 0.80
        and row["juice_attack_recall"] >= 0.60
        and row["overall"]["anomaly_macro_recall"] >= 0.70
    ]
    pool = viable or [row for row in choices if row["normal_recall_floor"] >= 0.75] or choices
    selected = max(
        pool,
        key=lambda row: (
            row["overall"]["macro_f1"],
            row["normal_recall_floor"],
            row["juice_attack_recall"],
            row["overall"]["balanced_accuracy"],
        ),
    )
    return selected["threshold"], selected


def choose_correlation_threshold(probabilities: np.ndarray, labels: np.ndarray) -> tuple[float, dict[str, float]]:
    attack_probability = probabilities[:, 1:].sum(axis=1)
    truth = labels > 0
    choices = []
    for threshold in np.linspace(0.15, 0.90, 76):
        metrics = binary_metrics(truth, attack_probability >= threshold)
        choices.append((float(threshold), metrics))
    viable = [item for item in choices if item[1]["false_merge_rate"] <= 0.25]
    return max(viable or choices, key=lambda item: (item[1]["f1"], item[1]["recall"], -item[1]["false_merge_rate"]))


def choose_membership_threshold(probability: np.ndarray, labels: np.ndarray, mask: np.ndarray) -> tuple[float, float]:
    choices = [
        (float(threshold), membership_f1(labels, probability, mask, float(threshold)))
        for threshold in np.linspace(0.20, 0.80, 61)
    ]
    return max(choices, key=lambda item: item[1])


def calibration_metrics(probabilities: np.ndarray, labels: np.ndarray, bins: int = 10) -> dict[str, Any]:
    predicted = np.argmax(probabilities, axis=1)
    confidence = probabilities.max(axis=1)
    correct = predicted == labels
    expected_calibration_error = 0.0
    reliability = []
    for index in range(bins):
        low = index / bins
        high = (index + 1) / bins
        take = (confidence > low if index else confidence >= low) & (confidence <= high)
        count = int(take.sum())
        if count:
            accuracy = float(correct[take].mean())
            average_confidence = float(confidence[take].mean())
            expected_calibration_error += count / labels.size * abs(accuracy - average_confidence)
        else:
            accuracy = average_confidence = None
        reliability.append(
            {
                "lower": low,
                "upper": high,
                "count": count,
                "accuracy": accuracy,
                "average_confidence": average_confidence,
            }
        )
    one_hot = np.eye(len(LABELS))[labels]
    brier = float(np.mean(np.sum((probabilities - one_hot) ** 2, axis=1)))
    return {"expected_calibration_error": float(expected_calibration_error), "multiclass_brier_score": brier, "reliability": reliability}


def evaluate(
    model: DomainGeneralizedGRU,
    data: V41Partition,
    *,
    temperature: float,
    normal_threshold: float,
    correlation_threshold: float,
    membership_threshold: float,
) -> dict[str, Any]:
    started = time.perf_counter()
    output = model.predict_proba(data.features, data.mask)
    elapsed = time.perf_counter() - started
    class_probability = temperature_scale(output["class_probabilities"], temperature)
    predicted = class_predictions(class_probability, normal_threshold, output["anomaly_probability"])
    correlation_probability = output["correlation_probabilities"][:, 1:].sum(axis=1)
    correlation = binary_metrics(data.correlation > 0, correlation_probability >= correlation_threshold)
    metrics = classification_metrics(data.labels, predicted, LABELS)
    metrics.update(
        {
            "domain_metrics": _domain_summary(data.labels, predicted, data.domains),
            "correlation_precision": correlation["precision"],
            "correlation_recall": correlation["recall"],
            "correlation_f1": correlation["f1"],
            "false_merge_rate": correlation["false_merge_rate"],
            "false_split_rate": correlation["false_split_rate"],
            "event_membership_f1": membership_f1(
                data.membership, output["membership_probability"], data.mask, membership_threshold
            ),
            "calibration": calibration_metrics(class_probability, data.labels),
            "classification_loss": cross_entropy(class_probability, data.labels),
            "sequence_count": int(data.labels.size),
            "event_count": int(data.mask.sum()),
            "inference_latency_ms_per_sequence": 1000.0 * elapsed / max(1, data.labels.size),
        }
    )
    return metrics


def _balanced_epoch_indices(data: V41Partition, rng: np.random.Generator, per_domain: int = 72) -> np.ndarray:
    selected = []
    for domain in ("MERIDIAN", "LANL", "JUICE"):
        available = np.flatnonzero(data.domains == domain)
        if domain == "MERIDIAN":
            # Half the Meridian quota is intentionally reserved for realistic
            # hard normal sequences; the other half is balanced across the six
            # governed anomaly classes.  This implements hard-normal sampling
            # without allowing Meridian's larger archive to dominate domains.
            normal = available[data.labels[available] == 0]
            take = rng.choice(normal, size=per_domain // 2, replace=normal.size < per_domain // 2).tolist()
            anomaly_quota = (per_domain - len(take)) // (len(LABELS) - 1)
            for label in range(1, len(LABELS)):
                rows = available[data.labels[available] == label]
                take.extend(rng.choice(rows, size=anomaly_quota, replace=rows.size < anomaly_quota).tolist())
            selected.extend(take)
        else:
            replace = available.size < per_domain
            selected.extend(rng.choice(available, size=per_domain, replace=replace).tolist())
    return rng.permutation(np.asarray(selected, dtype=np.int64))


def _class_weights(labels: np.ndarray) -> np.ndarray:
    counts = np.bincount(labels, minlength=len(LABELS)).astype(np.float64)
    inverse = np.sqrt(labels.size / np.maximum(counts, 1.0))
    inverse /= np.mean(inverse[counts > 0])
    return np.clip(inverse[labels], 0.5, 2.5)


def _fit_domain_weighted_ridge_heads(
    model: DomainGeneralizedGRU,
    train: V41Partition,
    regularization: float = 0.08,
) -> None:
    """Fit sequence/correlation heads using equal total weight per domain.

    The GRU remains the temporal encoder and the membership head remains
    sequence-trained.  This exact local solve prevents the largest Meridian
    domain from determining the decision surface merely through row count.
    """
    pooled, _ = model.encode(train.features, train.mask)
    design = np.concatenate([pooled, np.ones((pooled.shape[0], 1))], axis=1)
    sample_weight = np.zeros(train.labels.size, dtype=np.float64)
    for domain in sorted(set(train.domains.tolist())):
        take = train.domains == domain
        normal = take & (train.labels == 0)
        anomaly = take & (train.labels != 0)
        if np.any(normal) and np.any(anomaly):
            sample_weight[normal] = 0.5 / int(normal.sum())
            sample_weight[anomaly] = 0.5 / int(anomaly.sum())
        else:
            sample_weight[take] = 1.0 / max(1, int(take.sum()))
    sample_weight *= train.labels.size / sample_weight.sum()
    weighted = design * np.sqrt(sample_weight[:, None])
    penalty = np.eye(design.shape[1]) * regularization
    penalty[-1, -1] = 0.0

    def solve(target: np.ndarray) -> np.ndarray:
        response = target * np.sqrt(sample_weight[:, None])
        return np.linalg.solve(weighted.T @ weighted + penalty, weighted.T @ response)

    class_weights = solve(np.eye(len(LABELS))[train.labels])
    correlation_weights = solve(np.eye(len(CORRELATION_STATES))[train.correlation])
    model.parameters["head_W_class"] = class_weights[:-1]
    model.parameters["head_b_class"] = class_weights[-1]
    model.parameters["head_W_correlation"] = correlation_weights[:-1]
    model.parameters["head_b_correlation"] = correlation_weights[-1]


def _fit_anomaly_gate(
    model: DomainGeneralizedGRU,
    train: V41Partition,
    *,
    epochs: int = 900,
    learning_rate: float = 0.018,
    regularization: float = 2e-4,
) -> dict[str, float]:
    """Fit a small nonlinear benign/anomaly gate on training data only.

    Normal mass is equal across all three domains; anomaly mass is equal
    across the two domains that contain governed attack examples.  This
    prevents all-normal LANL from overwhelming Juice/Meridian anomaly
    evidence while retaining hard external normals.
    """
    pooled, _ = model.encode(train.features, train.mask)
    truth = (train.labels != 0).astype(np.float64)
    weight = np.zeros(truth.size, dtype=np.float64)
    normal_domains = [name for name in sorted(set(train.domains.tolist())) if np.any((train.domains == name) & (truth == 0))]
    anomaly_domains = [name for name in sorted(set(train.domains.tolist())) if np.any((train.domains == name) & (truth == 1))]
    for domain in normal_domains:
        take = (train.domains == domain) & (truth == 0)
        weight[take] = 0.5 / (len(normal_domains) * int(take.sum()))
    for domain in anomaly_domains:
        take = (train.domains == domain) & (truth == 1)
        weight[take] = 0.5 / (len(anomaly_domains) * int(take.sum()))

    names = ("head_W_anomaly_hidden", "head_b_anomaly_hidden", "head_W_anomaly", "head_b_anomaly")
    first = {name: np.zeros_like(model.parameters[name]) for name in names}
    second = {name: np.zeros_like(model.parameters[name]) for name in names}
    beta1, beta2 = 0.9, 0.999
    loss = 0.0
    for step in range(1, epochs + 1):
        hidden = np.tanh(pooled @ model.parameters["head_W_anomaly_hidden"] + model.parameters["head_b_anomaly_hidden"])
        probability = 1.0 / (1.0 + np.exp(-np.clip(hidden @ model.parameters["head_W_anomaly"] + model.parameters["head_b_anomaly"], -30.0, 30.0)))
        delta = (probability[:, 0] - truth) * weight
        hidden_delta = (delta[:, None] @ model.parameters["head_W_anomaly"].T) * (1.0 - hidden * hidden)
        gradients = {
            "head_W_anomaly": hidden.T @ delta[:, None] + regularization * model.parameters["head_W_anomaly"],
            "head_b_anomaly": np.asarray([delta.sum()]),
            "head_W_anomaly_hidden": pooled.T @ hidden_delta + regularization * model.parameters["head_W_anomaly_hidden"],
            "head_b_anomaly_hidden": hidden_delta.sum(axis=0),
        }
        for name in names:
            first[name] = beta1 * first[name] + (1.0 - beta1) * gradients[name]
            second[name] = beta2 * second[name] + (1.0 - beta2) * gradients[name] ** 2
            corrected_first = first[name] / (1.0 - beta1 ** step)
            corrected_second = second[name] / (1.0 - beta2 ** step)
            model.parameters[name] -= learning_rate * corrected_first / (np.sqrt(corrected_second) + 1e-8)
        if step == epochs:
            clipped = np.clip(probability[:, 0], 1e-8, 1.0 - 1e-8)
            loss = float(-np.sum(weight * (truth * np.log(clipped) + (1.0 - truth) * np.log(1.0 - clipped))))
    return {"epochs": epochs, "learning_rate": learning_rate, "weighted_binary_cross_entropy": loss}


def train_domain_balanced(train: V41Partition, validation: V41Partition, spec: V41Spec) -> tuple[DomainGeneralizedGRU, dict[str, Any]]:
    model = DomainGeneralizedGRU(spec)
    rng = np.random.default_rng(spec.seed + 91)
    initial_encoder = {name: model.parameters[name].copy() for name in model.encoder_names}
    history = []
    for epoch in range(1, spec.epochs + 1):
        epoch_indices = _balanced_epoch_indices(train, rng)
        losses = []
        for start in range(0, epoch_indices.size, spec.batch_size):
            take = epoch_indices[start:start + spec.batch_size]
            losses.append(
                train_head_step(
                    model,
                    train.features[take],
                    train.mask[take],
                    train.labels[take],
                    train.correlation[take],
                    train.membership[take],
                    spec.head_learning_rate,
                    None,
                )
            )
        spsa_take = epoch_indices[: min(144, epoch_indices.size)]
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
                "validation_classification_loss": cross_entropy(
                    validation_output["class_probabilities"], validation.labels
                ),
            }
        )
    _fit_domain_weighted_ridge_heads(model, train)
    anomaly_gate_fit = _fit_anomaly_gate(model, train)
    output = model.predict_proba(validation.features, validation.mask)
    temperature = choose_temperature(output["class_probabilities"], validation.labels)
    calibrated = temperature_scale(output["class_probabilities"], temperature)
    normal_threshold, threshold_selection = choose_normal_threshold(
        calibrated, output["anomaly_probability"], validation
    )
    correlation_threshold, correlation_selection = choose_correlation_threshold(
        output["correlation_probabilities"], validation.correlation
    )
    membership_threshold, membership_validation_f1 = choose_membership_threshold(
        output["membership_probability"], validation.membership, validation.mask
    )
    metrics = evaluate(
        model,
        validation,
        temperature=temperature,
        normal_threshold=normal_threshold,
        correlation_threshold=correlation_threshold,
        membership_threshold=membership_threshold,
    )
    metadata = {
        "family": "GRU",
        "seed": spec.seed,
        "epochs_requested": spec.epochs,
        "epochs_completed": len(history),
        "batch_size": spec.batch_size,
        "domain_balanced_sequences_per_epoch": 216,
        "domain_balanced_sequences_per_domain_per_epoch": 72,
        "classification_and_correlation_head_fit": "domain-weighted ridge after GRU development; separate balanced normal/anomaly gate; equal total weight per domain",
        "anomaly_gate_fit": anomaly_gate_fit,
        "head_learning_rate": spec.head_learning_rate,
        "encoder_learning_rate": spec.encoder_learning_rate,
        "spsa_perturbation": spec.perturbation,
        "temperature": temperature,
        "normal_threshold": normal_threshold,
        "correlation_threshold": correlation_threshold,
        "membership_threshold": membership_threshold,
        "parameter_count": model.parameter_count,
        "active_features": list(ACTIVE_FEATURES),
        "history": history,
        "validation_metrics": metrics,
        "threshold_selection": threshold_selection,
        "correlation_threshold_selection": correlation_selection,
        "membership_validation_f1": membership_validation_f1,
        "encoder_parameter_change_norms": {
            name: float(np.linalg.norm(model.parameters[name] - initial_encoder[name]))
            for name in model.encoder_names
        },
        "pretrained_model_used": False,
        "pretrained_weights_used": False,
        "selection_data": "MERIDIAN train/validation + LANL day01/day02 cohorts + Juice sessions 001-048 only",
        "final_holdouts_accessed": False,
    }
    return model, metadata


def _ood_scores(
    method: str,
    probability: np.ndarray,
    pooled: np.ndarray,
    summaries: np.ndarray,
    state: dict[str, Any],
) -> np.ndarray:
    if method == "maximum_softmax":
        return 1.0 - probability.max(axis=1)
    if method == "entropy":
        return -np.sum(probability * np.log(np.clip(probability, 1e-12, 1.0)), axis=1) / np.log(probability.shape[1])
    if method == "mahalanobis_hidden":
        center = np.asarray(state["hidden_center"])
        inverse = np.asarray(state["hidden_inverse_covariance"])
        delta = pooled - center
        return np.sqrt(np.maximum(np.einsum("bi,ij,bj->b", delta, inverse, delta), 0.0))
    if method == "training_feature_distance":
        low = np.asarray(state["summary_minimum"])
        high = np.asarray(state["summary_maximum"])
        width = np.maximum(high - low, 1e-6)
        below = np.maximum(low - summaries, 0.0) / width
        above = np.maximum(summaries - high, 0.0) / width
        return np.max(below + above, axis=1)
    if method == "energy_proxy":
        return -np.log(np.clip(probability.max(axis=1), 1e-12, 1.0))
    raise ValueError(f"unknown OOD method: {method}")


def _corrupt_for_ood(data: V41Partition, seed: int = 451991) -> tuple[np.ndarray, np.ndarray]:
    rng = np.random.default_rng(seed)
    features = data.features.copy()
    for index in range(features.shape[0]):
        length = int(data.mask[index].sum())
        if not length:
            continue
        features[index, :length] = features[index, :length][:, rng.permutation(features.shape[2])]
        features[index, :length, :7] = rng.integers(0, 2, size=(length, 7))
        features[index, :length, 14:21] = rng.integers(0, 2, size=(length, 7))
    return features, data.mask.copy()


def select_ood_detector(
    model: DomainGeneralizedGRU,
    train: V41Partition,
    validation: V41Partition,
    temperature: float,
) -> tuple[dict[str, Any], dict[str, Any]]:
    train_output = model.predict_proba(train.features, train.mask)
    validation_output = model.predict_proba(validation.features, validation.mask)
    corrupted_features, corrupted_mask = _corrupt_for_ood(validation)
    corrupted_output = model.predict_proba(corrupted_features, corrupted_mask)
    train_probability = temperature_scale(train_output["class_probabilities"], temperature)
    validation_probability = temperature_scale(validation_output["class_probabilities"], temperature)
    corrupted_probability = temperature_scale(corrupted_output["class_probabilities"], temperature)
    train_summary = sequence_summary(train.features, train.mask)
    validation_summary = sequence_summary(validation.features, validation.mask)
    corrupted_summary = sequence_summary(corrupted_features, corrupted_mask)
    center = train_output["pooled"].mean(axis=0)
    covariance = np.cov(train_output["pooled"], rowvar=False) + np.eye(train_output["pooled"].shape[1]) * 1e-3
    state = {
        "hidden_center": center.tolist(),
        "hidden_inverse_covariance": np.linalg.inv(covariance).tolist(),
        "summary_minimum": train_summary.min(axis=0).tolist(),
        "summary_maximum": train_summary.max(axis=0).tolist(),
    }
    comparisons = []
    for method in ("maximum_softmax", "entropy", "mahalanobis_hidden", "training_feature_distance", "energy_proxy"):
        in_score = _ood_scores(method, validation_probability, validation_output["pooled"], validation_summary, state)
        out_score = _ood_scores(method, corrupted_probability, corrupted_output["pooled"], corrupted_summary, state)
        thresholds = np.unique(np.concatenate([np.quantile(in_score, np.linspace(0.80, 0.995, 40)), np.quantile(out_score, np.linspace(0.05, 0.95, 30))]))
        candidates = []
        for threshold in thresholds:
            false_positive_rate = float(np.mean(in_score > threshold))
            true_positive_rate = float(np.mean(out_score > threshold))
            candidates.append((float(threshold), true_positive_rate, false_positive_rate))
        viable = [item for item in candidates if item[2] <= 0.10]
        threshold, true_positive_rate, false_positive_rate = max(
            viable or candidates,
            key=lambda item: (item[1], -item[2]),
        )
        comparisons.append(
            {
                "method": method,
                "threshold": threshold,
                "ood_true_positive_rate": true_positive_rate,
                "ood_false_positive_rate": false_positive_rate,
                "validation_score_percentiles": {
                    str(key): float(value) for key, value in zip((50, 90, 95, 99), np.percentile(in_score, (50, 90, 95, 99)), strict=True)
                },
                "controlled_ood_score_percentiles": {
                    str(key): float(value) for key, value in zip((50, 90, 95, 99), np.percentile(out_score, (50, 90, 95, 99)), strict=True)
                },
            }
        )
    selected = max(comparisons, key=lambda row: (row["ood_true_positive_rate"], -row["ood_false_positive_rate"], row["method"] == "mahalanobis_hidden"))
    state.update(
        {
            "method": selected["method"],
            "threshold": selected["threshold"],
            "low_confidence_multiplier": 0.80,
            "softmax_low_confidence_threshold": 0.55,
            "fitted_on": "V4.1 TRAIN only; threshold selected on V4.1 VALIDATION and controlled corruptions",
        }
    )
    return state, {"comparisons": comparisons, "selected": selected, "controlled_ood_definition": "validation sequences with per-sequence feature permutation and impossible multi-hot category/type patterns"}


def run_development_and_freeze(project_root: str | Path) -> dict[str, Any]:
    root = Path(project_root)
    manifest = build_development(root)
    v41 = root / "self_ai" / "v4_1"
    train = load_saved(v41 / "dataset" / "train_v4_1.npz")
    validation = load_saved(v41 / "dataset" / "validation_v4_1.npz")
    model, metadata = train_domain_balanced(train, validation, V41Spec())
    ood_state, ood_comparison = select_ood_detector(model, train, validation, metadata["temperature"])
    metadata["ood_detector"] = {
        key: value for key, value in ood_state.items()
        if key not in {"hidden_center", "hidden_inverse_covariance", "summary_minimum", "summary_maximum"}
    }
    metadata["validation_metrics"]["ood"] = ood_comparison["selected"]
    candidate = v41 / "candidates" / "domain_balanced_gru"
    if candidate.exists():
        shutil.rmtree(candidate)
    model.save(candidate, metadata)
    _write_json(candidate / "feature_contract_v4_1.json", feature_contract())
    _write_json(candidate / "ood_state.json", ood_state)
    _write_json(v41 / "research" / "ood_comparison.json", ood_comparison)

    release = v41 / "release_candidate"
    if release.exists():
        shutil.rmtree(release)
    shutil.copytree(candidate, release)
    source_names = ("contracts.py", "features.py", "models.py", "dataset.py", "audit.py", "training.py", "inference.py", "evaluation.py")
    source_hashes = {
        name: _sha256(v41 / name)
        for name in source_names
        if (v41 / name).exists()
    }
    files = {
        name: _sha256(release / name)
        for name in ("architecture.json", "metadata.json", "weights.npz", "feature_contract_v4_1.json", "ood_state.json")
    }
    identity = sha256(json.dumps({"files": files, "runtime_source_hashes": source_hashes}, sort_keys=True).encode("utf-8")).hexdigest()
    freeze = {
        "model_name": MODEL_NAME,
        "model_version": MODEL_VERSION,
        "model_hash": identity,
        "architecture": "GRU",
        "parameter_count": model.parameter_count,
        "feature_count": len(ACTIVE_FEATURES),
        "files": files,
        "runtime_source_hashes": source_hashes,
        "dataset_manifest_sha256": _sha256(v41 / "dataset" / "dataset_manifest_v4_1.json"),
        "dataset_counts": manifest,
        "selection_partition": "V4.1 VALIDATION only",
        "final_holdout_access_before_freeze": 0,
        "final_holdout_evaluation_before_freeze": False,
        "pretrained": False,
        "promoted": False,
        "sequence_policy": {"window_seconds": 900, "maximum_events": 32, "ordering": "chronological"},
    }
    _write_json(release / "FREEZE_MANIFEST.json", freeze)
    return {"freeze": freeze, "validation_metrics": metadata["validation_metrics"], "ood": ood_comparison}
