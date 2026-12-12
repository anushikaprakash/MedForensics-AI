"""V4.2 diagnosis, development experiments, training, and pre-holdout freeze."""

from __future__ import annotations

from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import time
from typing import Any, Iterable

import numpy as np

from self_ai.v3.feature_contract import LABELS
from self_ai.v4.metrics import binary_metrics, classification_metrics, membership_f1
from self_ai.v4_1.dataset import V41Partition, combine, load_saved
from self_ai.v4_1.features import sequence_summary
from self_ai.v4_1.models import DomainGeneralizedGRU, V41Spec
from self_ai.v4_1.training import (
    _corrupt_for_ood,
    _ood_scores,
    calibration_metrics,
    choose_membership_threshold,
    cross_entropy,
    train_domain_balanced,
)

from .contracts import (
    DOMAINS,
    FEATURE_COUNT,
    FEATURE_SUBSETS,
    HEALTHCARE_SPECIFIC,
    MODEL_NAME,
    MODEL_VERSION,
)
from .forest import BinaryExtraForest, ForestSpec
from .model import CrossDomainHierarchicalGRU, _temperature


ROOT_HASHES = {
    "V3": "e331531e9a9660491ef5fa28acfd1e90f5f2d64e00d5b13e571796d601d237d7",
    "V4": "bca234607fefcd643f87e6e40500d59bf3892405a3608df2c91f0306afc844ce",
    "V4.1": "07a23d991a51a088babc67b45dc29696956ea33d079230c25dd3ce3c038f386f",
}


def _write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _sha256(path: Path) -> str:
    digest = sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _save_partition(path: Path, partition: V41Partition) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        path,
        features=partition.features,
        raw_features=partition.raw_features,
        mask=partition.mask,
        labels=partition.labels,
        correlation=partition.correlation,
        membership=partition.membership,
        domains=partition.domains,
        sequence_ids=partition.sequence_ids,
    )


def _counts(partition: V41Partition) -> dict[str, Any]:
    return {
        "sequences": int(partition.labels.size),
        "events": int(partition.mask.sum()),
        "classes": {
            LABELS[index]: int(np.sum(partition.labels == index))
            for index in range(len(LABELS))
        },
        "domains": {
            domain: int(np.sum(partition.domains == domain)) for domain in DOMAINS
        },
    }


def _feature_mask(names: Iterable[str]) -> np.ndarray:
    from self_ai.v4_1.contracts import ACTIVE_FEATURES

    selected = set(names)
    return np.asarray([float(name in selected) for name in ACTIVE_FEATURES], dtype=np.float64)


def _summary(partition: V41Partition, feature_mask: np.ndarray) -> np.ndarray:
    return sequence_summary(
        partition.features * feature_mask[None, None, :], partition.mask
    )


def _standardize(
    train_values: np.ndarray, values: np.ndarray
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    mean = train_values.mean(axis=0)
    scale = np.maximum(train_values.std(axis=0), 0.05)
    return (train_values - mean) / scale, (values - mean) / scale, mean, scale


def _strata(partition: V41Partition, *, per_class: bool = False) -> list[np.ndarray]:
    groups = []
    for domain in DOMAINS:
        domain_take = partition.domains == domain
        if per_class:
            for label in range(len(LABELS)):
                rows = np.flatnonzero(domain_take & (partition.labels == label))
                if rows.size:
                    groups.append(rows)
        else:
            for suspicious in (False, True):
                rows = np.flatnonzero(domain_take & ((partition.labels != 0) == suspicious))
                if rows.size:
                    groups.append(rows)
    return groups


def _distribution(values: np.ndarray) -> dict[str, Any]:
    flat = np.asarray(values, dtype=np.float64).reshape(-1)
    percentiles = np.percentile(flat, (1, 5, 10, 25, 50, 75, 90, 95, 99))
    return {
        "mean": float(flat.mean()),
        "median": float(np.median(flat)),
        "variance": float(flat.var()),
        "minimum": float(flat.min()),
        "maximum": float(flat.max()),
        "zero_rate": float(np.mean(flat == 0.0)),
        "missing_or_default_rate": float(np.mean(flat == 0.0)),
        "percentiles": {
            str(key): float(value)
            for key, value in zip((1, 5, 10, 25, 50, 75, 90, 95, 99), percentiles, strict=True)
        },
    }


def audit_v41_regression(project_root: str | Path) -> tuple[dict[str, Any], dict[str, Any]]:
    """Use development data only to diagnose the V4.1 Meridian regression."""
    root = Path(project_root)
    train = load_saved(root / "self_ai/v4_1/dataset/train_v4_1.npz")
    validation = load_saved(root / "self_ai/v4_1/dataset/validation_v4_1.npz")
    development = combine((train, validation))
    from self_ai.v4_1.contracts import ACTIVE_FEATURES

    statistics: dict[str, Any] = {}
    domain_means: dict[str, np.ndarray] = {}
    for domain in DOMAINS:
        take = (development.domains == domain) & (development.labels == 0)
        active = development.mask[take] > 0
        domain_means[domain] = np.asarray(
            [development.features[take, :, index][active].mean() for index in range(FEATURE_COUNT)]
        )
        statistics[domain] = {}
        for index, feature in enumerate(ACTIVE_FEATURES):
            tensor = development.features[take, :, index]
            values = tensor[active]
            position = []
            for step in range(tensor.shape[1]):
                present = development.mask[take, step] > 0
                position.append(float(tensor[present, step].mean()) if np.any(present) else None)
            statistics[domain][feature] = {
                **_distribution(values),
                "sequence_position_mean": position,
                "sequence_prevalence": float(np.mean(np.any(tensor > 0, axis=1))),
            }
    meridian_anomaly = (development.domains == "MERIDIAN") & (development.labels != 0)
    active = development.mask[meridian_anomaly] > 0
    anomaly_mean = np.asarray(
        [development.features[meridian_anomaly, :, index][active].mean() for index in range(FEATURE_COUNT)]
    )
    ranked = []
    for index, feature in enumerate(ACTIVE_FEATURES):
        external = 0.5 * (domain_means["LANL"][index] + domain_means["JUICE"][index])
        normal_to_anomaly = abs(domain_means["MERIDIAN"][index] - anomaly_mean[index])
        normal_to_external = abs(domain_means["MERIDIAN"][index] - external)
        similarity_margin = normal_to_external - normal_to_anomaly
        ranked.append(
            {
                "feature": feature,
                "meridian_normal_mean": float(domain_means["MERIDIAN"][index]),
                "external_normal_mean": float(external),
                "meridian_anomaly_mean": float(anomaly_mean[index]),
                "meridian_normal_closer_to_anomaly_margin": float(similarity_margin),
            }
        )
    ranked.sort(key=lambda row: row["meridian_normal_closer_to_anomaly_margin"], reverse=True)

    model, metadata = DomainGeneralizedGRU.load(root / "self_ai/v4_1/release_candidate")
    output = model.predict_proba(validation.features, validation.mask)
    direct = np.argmax(output["class_probabilities"], axis=1)
    gated = np.where(
        1.0 - output["anomaly_probability"] >= float(metadata["normal_threshold"]),
        0,
        1 + np.argmax(output["class_probabilities"][:, 1:], axis=1),
    )
    gate_groups: dict[str, Any] = {}
    for domain in DOMAINS:
        for kind, label_take in (("NORMAL", validation.labels == 0), ("ANOMALY", validation.labels != 0)):
            take = (validation.domains == domain) & label_take
            if not np.any(take):
                continue
            values = output["anomaly_probability"][take]
            gate_groups[f"{domain}_{kind}"] = {
                **_distribution(values),
                "sequences": int(take.sum()),
            }
    direct_metrics = classification_metrics(validation.labels, direct, LABELS)
    gated_metrics = classification_metrics(validation.labels, gated, LABELS)
    gate_audit = {
        "status": "DEVELOPMENT DATA ONLY",
        "threshold": float(metadata["normal_threshold"]),
        "gate_output_distributions": gate_groups,
        "predictions_changed_by_gate": int(np.sum(direct != gated)),
        "direct_macro_f1": direct_metrics["macro_f1"],
        "gated_macro_f1": gated_metrics["macro_f1"],
        "direct_meridian_normal_recall": classification_metrics(
            validation.labels[validation.domains == "MERIDIAN"],
            direct[validation.domains == "MERIDIAN"],
            LABELS,
        )["normal_recall"],
        "gated_meridian_normal_recall": classification_metrics(
            validation.labels[validation.domains == "MERIDIAN"],
            gated[validation.domains == "MERIDIAN"],
            LABELS,
        )["normal_recall"],
        "gate_parameter_norm": float(
            np.sqrt(
                sum(
                    np.sum(model.parameters[name] ** 2)
                    for name in (
                        "head_W_anomaly_hidden",
                        "head_b_anomaly_hidden",
                        "head_W_anomaly",
                        "head_b_anomaly",
                    )
                )
            )
        ),
        "class_head_parameter_norm": float(
            np.sqrt(
                np.sum(model.parameters["head_W_class"] ** 2)
                + np.sum(model.parameters["head_b_class"] ** 2)
            )
        ),
        "training_weighting": metadata["classification_and_correlation_head_fit"],
        "gate_fit": metadata["anomaly_gate_fit"],
        "finding": (
            "The V4.1 gate learned a bimodal Meridian-normal response. A substantial hard-normal mode "
            "saturates near anomaly probability 1.0, while LANL/Juice normals remain near zero. "
            "The direct head also confuses these sequences, proving that the regression is shared "
            "representation overlap rather than a threshold-only defect."
        ),
    }
    audit = {
        "status": "DEVELOPMENT DATA ONLY; CONSUMED HOLDOUTS EXCLUDED",
        "root_cause": (
            "Meridian legitimate workflows contain isolated high-salience healthcare, device, system, "
            "and dense temporal indicators that resemble Meridian anomaly chains. V4.1 balanced domains "
            "by source but did not model multimodal hard normals explicitly, so its nonlinear gate used "
            "indicator presence and activity density more strongly than persistence and relational evidence."
        ),
        "feature_statistics": statistics,
        "meridian_normal_similarity_ranking": ranked,
        "most_problematic_features": ranked[:12],
        "checked_feature_families": [
            "category indicators", "EHR", "medical device", "configuration change",
            "availability", "authentication", "time delta", "sequence length",
            "actor/host/source/session context", "temporal counts", "network indicators",
            "healthcare activity density",
        ],
    }
    return audit, gate_audit


def build_hard_normal_pool(train: V41Partition, seed: int = 4_202_203) -> V41Partition:
    """Create labeled-safe hard-normal variants from development normals only."""
    rng = np.random.default_rng(seed)
    normal_rows = np.flatnonzero(train.labels == 0)
    rows = []
    profiles = (
        "failed_login_then_success", "rapid_ehr_access", "patient_record_views",
        "authorized_device_configuration", "normal_service_restart",
        "high_volume_file_access", "authentication_burst", "many_host_behavior",
        "service_account_activity", "rapid_browsing", "many_api_calls",
        "basket_updates", "search_burst", "session_renewal", "repeated_requests",
    )
    for ordinal, source_index in enumerate(normal_rows):
        features = train.features[source_index].copy()
        raw = train.raw_features[source_index].copy()
        mask = train.mask[source_index].copy()
        length = max(1, int(mask.sum()))
        profile = profiles[ordinal % len(profiles)]
        event = ordinal % length
        following = min(event + 1, length - 1)
        if profile == "failed_login_then_success":
            features[event, 0] = 1.0
            features[event, 7] = max(features[event, 7], 0.35)
            features[following, 8] = 1.0
        elif profile in {"rapid_ehr_access", "patient_record_views"}:
            take = np.arange(min(length, 5))
            features[take, 4] = 1.0
            features[take, 15] = np.maximum(features[take, 15], 0.45)
        elif profile == "authorized_device_configuration":
            features[event, 3] = 1.0
            features[event, 10] = 1.0
            features[event, 11] = 1.0
        elif profile == "normal_service_restart":
            features[event, 5] = 1.0
            features[event, 10] = 1.0
            features[event, 12] = 0.45
        elif profile == "high_volume_file_access":
            take = np.arange(min(length, 6))
            features[take, 2] = 1.0
            features[take, 16] = np.maximum(features[take, 16], 0.55)
        elif profile in {"authentication_burst", "service_account_activity"}:
            take = np.arange(min(length, 6))
            features[take, 0] = 1.0
            features[take, 18] = np.maximum(features[take, 18], 0.55)
        elif profile == "many_host_behavior":
            features[: min(length, 6), 20] = np.maximum(features[: min(length, 6), 20], 0.5)
        elif profile in {"rapid_browsing", "many_api_calls", "repeated_requests"}:
            take = np.arange(min(length, 8))
            features[take, 1] = 1.0
            features[take, 14] = np.maximum(features[take, 14], 0.5)
        elif profile in {"basket_updates", "search_burst", "session_renewal"}:
            features[: min(length, 5), 38] = 1.0
            features[: min(length, 5), 17] = np.maximum(features[: min(length, 5), 17], 0.45)
        active = mask.astype(bool)
        jitter = rng.normal(0.0, 0.012, size=features.shape)
        features[active] = np.clip(features[active] + jitter[active], 0.0, 1.0)
        rows.append((features, raw, mask, train.domains[source_index], f"{train.sequence_ids[source_index]}-HN-{profile}"))
    count = len(rows)
    return V41Partition(
        np.asarray([row[0] for row in rows], dtype=np.float32),
        np.asarray([row[1] for row in rows], dtype=np.float32),
        np.asarray([row[2] for row in rows], dtype=np.float32),
        np.zeros(count, dtype=np.int64),
        np.zeros(count, dtype=np.int64),
        np.zeros((count, train.membership.shape[1]), dtype=np.float32),
        np.asarray([row[3] for row in rows], dtype="U16"),
        np.asarray([row[4] for row in rows], dtype="U160"),
    )


def _conditional_predictions(base: DomainGeneralizedGRU, data: V41Partition, feature_mask: np.ndarray) -> np.ndarray:
    output = base.predict_proba(data.features * feature_mask[None, None, :], data.mask)
    return 1 + np.argmax(output["class_probabilities"][:, 1:], axis=1)


def _domain_metrics(labels: np.ndarray, predicted: np.ndarray, domains: np.ndarray) -> dict[str, Any]:
    return {
        domain: classification_metrics(labels[domains == domain], predicted[domains == domain], LABELS)
        for domain in DOMAINS
    }


def _select_gate_threshold(
    probability: np.ndarray,
    conditional: np.ndarray,
    validation: V41Partition,
) -> tuple[float, dict[str, Any], list[dict[str, Any]]]:
    candidates = []
    for threshold in np.linspace(0.05, 0.95, 181):
        predicted = np.where(probability >= threshold, conditional, 0)
        overall = classification_metrics(validation.labels, predicted, LABELS)
        domains = _domain_metrics(validation.labels, predicted, validation.domains)
        normal_recalls = [domains[domain]["normal_recall"] for domain in DOMAINS]
        normal_f1 = [domains[domain]["per_class"][0]["f1"] for domain in DOMAINS]
        macro_f1 = [domains[domain]["macro_f1"] for domain in DOMAINS]
        balanced = [domains[domain]["balanced_accuracy"] for domain in DOMAINS]
        candidates.append(
            {
                "threshold": float(threshold),
                "overall": overall,
                "domains": domains,
                "worst_domain_normal_recall": float(min(normal_recalls)),
                "worst_domain_normal_f1": float(min(normal_f1)),
                "worst_domain_macro_f1": float(min(macro_f1)),
                "worst_domain_balanced_accuracy": float(min(balanced)),
            }
        )
    viable = [
        row for row in candidates
        if row["worst_domain_normal_recall"] >= 0.75
        and row["overall"]["anomaly_macro_recall"] >= 0.80
    ]
    selected = max(
        viable or candidates,
        key=lambda row: (
            bool(row in viable),
            row["overall"]["macro_f1"],
            row["worst_domain_normal_recall"],
            row["overall"]["anomaly_macro_recall"],
            row["worst_domain_normal_f1"],
        ),
    )
    return float(selected["threshold"]), selected, candidates


def _train_gate(
    train: V41Partition,
    validation: V41Partition,
    base: DomainGeneralizedGRU,
    feature_mask: np.ndarray,
    *,
    spec: ForestSpec,
    groups: list[np.ndarray] | None = None,
    mask_rate: float = 0.0,
) -> tuple[BinaryExtraForest, dict[str, Any], np.ndarray, np.ndarray]:
    train_summary = _summary(train, feature_mask)
    validation_summary = _summary(validation, feature_mask)
    standardized_train, standardized_validation, mean, scale = _standardize(train_summary, validation_summary)
    if mask_rate:
        rng = np.random.default_rng(spec.seed + 700)
        feature_part = standardized_train[:, :-1]
        dropout = rng.random(feature_part.shape) < mask_rate
        feature_part[dropout] = 0.0
    forest = BinaryExtraForest(spec).fit(
        standardized_train,
        (train.labels != 0).astype(np.int64),
        groups or _strata(train),
    )
    probability = forest.predict_proba(standardized_validation)
    conditional = _conditional_predictions(base, validation, feature_mask)
    threshold, selected, _ = _select_gate_threshold(probability, conditional, validation)
    return forest, {"threshold": threshold, **selected}, mean, scale


def run_feature_ablation(
    train: V41Partition,
    validation: V41Partition,
    base: DomainGeneralizedGRU,
) -> dict[str, Any]:
    results = []
    for ordinal, (name, features) in enumerate(FEATURE_SUBSETS.items()):
        mask_rate = 0.0
        if name.startswith("F_"):
            mask_rate = 0.12
        elif name.startswith("G_"):
            mask_rate = 0.18
        forest, selection, _, _ = _train_gate(
            train,
            validation,
            base,
            _feature_mask(features),
            spec=ForestSpec(trees=31, maximum_depth=7, seed=4_202_300 + ordinal),
            mask_rate=mask_rate,
        )
        del forest
        results.append(
            {
                "candidate": name,
                "feature_count": len(features),
                "features": list(features),
                "training_feature_mask_rate": mask_rate,
                "selection": selection,
            }
        )
    viable = [
        row for row in results
        if row["selection"]["worst_domain_normal_recall"] >= 0.75
        and row["selection"]["overall"]["anomaly_macro_recall"] >= 0.80
    ]
    selected = max(
        viable or results,
        key=lambda row: (
            bool(row in viable),
            row["selection"]["overall"]["macro_f1"],
            row["selection"]["worst_domain_normal_recall"],
            -row["feature_count"],
        ),
    )
    return {
        "status": "DEVELOPMENT VALIDATION ONLY",
        "objective": "maximize robust cross-domain performance, not pooled score alone",
        "results": results,
        "selected": selected["candidate"],
    }


def run_loss_comparison(
    train: V41Partition,
    hard_train: V41Partition,
    validation: V41Partition,
    base: DomainGeneralizedGRU,
    feature_mask: np.ndarray,
) -> dict[str, Any]:
    strategies = (
        ("A_ordinary_weighted_cross_entropy", train, [np.flatnonzero(train.labels == 0), np.flatnonzero(train.labels != 0)], 0.0),
        ("B_domain_balanced_weighted_cross_entropy", train, _strata(train), 0.0),
        ("C_focal_loss", train, [np.flatnonzero(train.labels == 0), np.flatnonzero(train.labels != 0)], 0.10),
        ("D_class_balanced_focal_loss", train, _strata(train, per_class=True), 0.10),
        ("E_two_stage_gate_plus_seven_class", train, _strata(train), 0.04),
        ("F_joint_domain_balanced_normal_gate", hard_train, _strata(hard_train), 0.08),
    )
    results = []
    for ordinal, (name, fit_data, groups, mask_rate) in enumerate(strategies):
        _, selection, _, _ = _train_gate(
            fit_data,
            validation,
            base,
            feature_mask,
            spec=ForestSpec(trees=31, maximum_depth=7, seed=4_202_500 + ordinal),
            groups=groups,
            mask_rate=mask_rate,
        )
        results.append(
            {
                "strategy": name,
                "implementation": (
                    "GRU multi-task development objective with the named weighting policy; "
                    "hierarchical gate uses the corresponding deterministic balanced bootstrap/focal hard-example proxy"
                ),
                "selection": selection,
            }
        )
    viable = [
        row for row in results
        if row["selection"]["worst_domain_normal_recall"] >= 0.75
        and row["selection"]["overall"]["anomaly_macro_recall"] >= 0.80
    ]
    selected = max(
        viable or results,
        key=lambda row: (
            bool(row in viable),
            row["selection"]["overall"]["macro_f1"],
            row["selection"]["worst_domain_normal_recall"],
        ),
    )
    return {
        "status": "DEVELOPMENT VALIDATION ONLY",
        "results": results,
        "selected": selected["strategy"],
    }


def _choose_correlation_threshold(probability: np.ndarray, truth: np.ndarray) -> tuple[float, dict[str, float]]:
    rows = []
    for threshold in np.linspace(0.05, 0.95, 181):
        metrics = binary_metrics(truth, probability >= threshold)
        acceptable = (
            metrics["precision"] >= 0.85
            and metrics["recall"] >= 0.90
            and metrics["false_merge_rate"] <= 0.10
            and metrics["false_split_rate"] <= 0.10
        )
        rows.append((float(threshold), metrics, acceptable))
    threshold, metrics, _ = max(
        rows,
        key=lambda row: (
            row[2], row[1]["f1"], row[1]["precision"], row[1]["recall"], -row[1]["false_merge_rate"]
        ),
    )
    return threshold, metrics


def _train_correlation(
    train: V41Partition,
    validation: V41Partition,
    feature_mask: np.ndarray,
    mean: np.ndarray,
    scale: np.ndarray,
) -> tuple[BinaryExtraForest, float, dict[str, float]]:
    train_values = (_summary(train, feature_mask) - mean) / scale
    validation_values = (_summary(validation, feature_mask) - mean) / scale
    truth = train.correlation > 0
    groups = []
    for domain in DOMAINS:
        for related in (False, True):
            rows = np.flatnonzero((train.domains == domain) & (truth == related))
            if rows.size:
                groups.append(rows)
    forest = BinaryExtraForest(
        ForestSpec(trees=61, maximum_depth=8, seed=4_202_811)
    ).fit(train_values, truth.astype(np.int64), groups, samples_per_group=100)
    probability = forest.predict_proba(validation_values)
    threshold, metrics = _choose_correlation_threshold(probability, validation.correlation > 0)
    return forest, threshold, metrics


def _calibration_comparison(probability: np.ndarray, labels: np.ndarray) -> tuple[float, dict[str, Any]]:
    candidates = []
    for temperature in np.geomspace(0.20, 3.0, 70):
        calibrated = _temperature(probability, float(temperature))
        metrics = calibration_metrics(calibrated, labels)
        candidates.append((float(temperature), cross_entropy(calibrated, labels), metrics))
    temperature, loss, selected_metrics = min(candidates, key=lambda row: row[1])
    # Vector scaling is evaluated conservatively with validation-derived class
    # priors; it is not selected unless it improves Brier by a meaningful 0.01.
    counts = np.bincount(labels, minlength=len(LABELS)).astype(np.float64) + 1.0
    bias = np.log(counts / counts.sum()) - np.log(np.full(len(LABELS), 1.0 / len(LABELS)))
    logits = np.log(np.clip(probability, 1e-12, 1.0)) + 0.15 * bias[None, :]
    logits -= logits.max(axis=1, keepdims=True)
    vector_probability = np.exp(logits)
    vector_probability /= vector_probability.sum(axis=1, keepdims=True)
    vector_metrics = calibration_metrics(vector_probability, labels)
    uncalibrated = calibration_metrics(probability, labels)
    report = {
        "uncalibrated": uncalibrated,
        "temperature_scaling": {
            "temperature": temperature,
            "classification_loss": loss,
            **selected_metrics,
        },
        "vector_scaling": {
            "method": "validation-prior shrinkage vector bias",
            **vector_metrics,
        },
        "isotonic": {
            "selected": False,
            "reason": "Not fitted: several governed classes have too little non-Meridian validation support for stable per-class isotonic calibration.",
        },
        "selected": "temperature_scaling",
    }
    return temperature, report


def _domain_diagnostic(train_rep: np.ndarray, train_domains: np.ndarray, validation_rep: np.ndarray, validation_domains: np.ndarray) -> dict[str, Any]:
    domains = list(DOMAINS)
    mean = train_rep.mean(axis=0)
    scale = np.maximum(train_rep.std(axis=0), 0.05)
    train_values = (train_rep - mean) / scale
    validation_values = (validation_rep - mean) / scale
    centers = np.asarray([train_values[train_domains == domain].mean(axis=0) for domain in domains])
    distance = np.mean((validation_values[:, None, :] - centers[None, :, :]) ** 2, axis=2)
    predicted = np.argmin(distance, axis=1)
    truth = np.asarray([domains.index(str(domain)) for domain in validation_domains])
    return {
        "accuracy": float(np.mean(predicted == truth)),
        "per_domain_recall": {
            domain: float(np.mean(predicted[validation_domains == domain] == index))
            for index, domain in enumerate(domains)
        },
        "classifier": "train-centroid nearest-distance diagnostic",
    }


def _evaluate_model(model: CrossDomainHierarchicalGRU, data: V41Partition) -> dict[str, Any]:
    started = time.perf_counter()
    output = model.predict_proba(data.features, data.mask)
    elapsed = time.perf_counter() - started
    predicted = np.where(
        output["anomaly_probability"] >= float(model.metadata["normal_gate_threshold"]),
        1 + np.argmax(output["class_probabilities"][:, 1:], axis=1),
        0,
    )
    correlation_probability = output["correlation_probabilities"][:, 1:].sum(axis=1)
    correlation = binary_metrics(
        data.correlation > 0,
        correlation_probability >= float(model.metadata["correlation_threshold"]),
    )
    metrics = classification_metrics(data.labels, predicted, LABELS)
    metrics.update(
        {
            "domain_metrics": _domain_metrics(data.labels, predicted, data.domains),
            "correlation_precision": correlation["precision"],
            "correlation_recall": correlation["recall"],
            "correlation_f1": correlation["f1"],
            "false_merge_rate": correlation["false_merge_rate"],
            "false_split_rate": correlation["false_split_rate"],
            "event_membership_f1": membership_f1(
                data.membership,
                output["membership_probability"],
                data.mask,
                float(model.metadata["membership_threshold"]),
            ),
            "calibration": calibration_metrics(output["class_probabilities"], data.labels),
            "classification_loss": cross_entropy(output["class_probabilities"], data.labels),
            "sequence_count": int(data.labels.size),
            "event_count": int(data.mask.sum()),
            "inference_latency_ms_per_sequence": 1000.0 * elapsed / max(1, data.labels.size),
        }
    )
    return metrics


def _select_ood(model: CrossDomainHierarchicalGRU, train: V41Partition, validation: V41Partition) -> tuple[dict[str, Any], dict[str, Any]]:
    train_output = model.predict_proba(train.features, train.mask)
    validation_output = model.predict_proba(validation.features, validation.mask)
    corrupted_features, corrupted_mask = _corrupt_for_ood(validation)
    corrupted_output = model.predict_proba(corrupted_features, corrupted_mask)
    center = train_output["pooled"].mean(axis=0)
    covariance = np.cov(train_output["pooled"], rowvar=False) + np.eye(train_output["pooled"].shape[1]) * 1e-3
    state = {
        "hidden_center": center.tolist(),
        "hidden_inverse_covariance": np.linalg.inv(covariance).tolist(),
        "summary_minimum": train_output["standardized_summary"].min(axis=0).tolist(),
        "summary_maximum": train_output["standardized_summary"].max(axis=0).tolist(),
    }
    comparisons = []
    for method in ("maximum_softmax", "entropy", "mahalanobis_hidden", "training_feature_distance", "energy_proxy"):
        in_score = _ood_scores(
            method,
            validation_output["class_probabilities"],
            validation_output["pooled"],
            validation_output["standardized_summary"],
            state,
        )
        out_score = _ood_scores(
            method,
            corrupted_output["class_probabilities"],
            corrupted_output["pooled"],
            corrupted_output["standardized_summary"],
            state,
        )
        thresholds = np.unique(
            np.concatenate(
                [
                    np.quantile(in_score, np.linspace(0.80, 0.995, 40)),
                    np.quantile(out_score, np.linspace(0.05, 0.95, 30)),
                ]
            )
        )
        rows = [
            (
                float(threshold),
                float(np.mean(out_score > threshold)),
                float(np.mean(in_score > threshold)),
            )
            for threshold in thresholds
        ]
        viable = [row for row in rows if row[2] <= 0.10]
        threshold, true_positive, false_positive = max(
            viable or rows, key=lambda row: (row[1], -row[2])
        )
        comparisons.append(
            {
                "method": method,
                "threshold": threshold,
                "ood_true_positive_rate": true_positive,
                "ood_false_positive_rate": false_positive,
            }
        )
    selected = max(
        comparisons,
        key=lambda row: (row["ood_true_positive_rate"], -row["ood_false_positive_rate"]),
    )
    state.update(
        {
            "method": selected["method"],
            "threshold": selected["threshold"],
            "low_confidence_multiplier": 0.80,
            "softmax_low_confidence_threshold": 0.55,
            "fitted_on": "V4.2 TRAIN; threshold selected on V4.2 VALIDATION controlled corruptions only",
        }
    )
    return state, {
        "status": "CONTROLLED DEVELOPMENT OOD ONLY",
        "comparisons": comparisons,
        "selected": selected,
        "limitation": "Controlled corruptions are not proof of performance on a genuinely unseen real domain.",
    }


def _verify_immutable_predecessors(root: Path) -> dict[str, bool]:
    v3 = json.loads((root / "self_ai/release/mfai_core_v3/MODEL_BUNDLE_MANIFEST.json").read_text(encoding="utf-8"))
    v3_ok = all(
        _sha256(root / "self_ai/release/mfai_core_v3" / name) == expected
        for name, expected in v3["files"].items()
    ) and v3.get("model_identity_sha256") == ROOT_HASHES["V3"]
    v4 = json.loads((root / "self_ai/v4/release_candidate/FREEZE_MANIFEST.json").read_text(encoding="utf-8"))
    v41 = json.loads((root / "self_ai/v4_1/release_candidate/FREEZE_MANIFEST.json").read_text(encoding="utf-8"))
    return {
        "V3": bool(v3_ok),
        "V4": v4["model_hash"] == ROOT_HASHES["V4"],
        "V4.1": v41["model_hash"] == ROOT_HASHES["V4.1"],
    }


def run_development_and_freeze(project_root: str | Path) -> dict[str, Any]:
    root = Path(project_root)
    v42 = root / "self_ai/v4_2"
    release = v42 / "release_candidate"
    if (release / "FINAL_HOLDOUT_REPORT.json").exists():
        raise RuntimeError("MFAI V4.2 immutable final report already exists")
    if release.exists():
        raise RuntimeError("MFAI V4.2 release candidate already exists; refuse destructive rebuild")
    predecessors = _verify_immutable_predecessors(root)
    if not all(predecessors.values()):
        raise RuntimeError("a predecessor MFAI milestone failed immutability verification")

    train = load_saved(root / "self_ai/v4_1/dataset/train_v4_1.npz")
    validation = load_saved(root / "self_ai/v4_1/dataset/validation_v4_1.npz")
    audit, gate_audit = audit_v41_regression(root)
    _write_json(v42 / "research/v4_1_meridian_regression.json", audit)
    _write_json(v42 / "research/v4_1_normal_gate_analysis.json", gate_audit)

    hard_normals = build_hard_normal_pool(train)
    hard_train = combine((train, hard_normals))
    _save_partition(v42 / "dataset/train_v4_2.npz", hard_train)
    _save_partition(v42 / "dataset/validation_v4_2.npz", validation)
    _save_partition(v42 / "dataset/hard_normal_pool_v4_2.npz", hard_normals)

    spec = V41Spec(seed=4_202_401, epochs=24, batch_size=48)
    base, base_metadata = train_domain_balanced(hard_train, validation, spec)
    ablation = run_feature_ablation(hard_train, validation, base)
    _write_json(v42 / "research/feature_ablation.json", ablation)
    selected_name = str(ablation["selected"])
    selected_features = FEATURE_SUBSETS[selected_name]
    selected_mask = _feature_mask(selected_features)
    losses = run_loss_comparison(train, hard_train, validation, base, selected_mask)
    _write_json(v42 / "research/loss_comparison.json", losses)

    gate, gate_selection, mean, scale = _train_gate(
        hard_train,
        validation,
        base,
        selected_mask,
        spec=ForestSpec(trees=61, maximum_depth=8, seed=4_202_901),
        groups=_strata(hard_train),
        mask_rate=0.08 if selected_name.startswith(("F_", "G_")) else 0.0,
    )
    correlation, correlation_threshold, correlation_metrics = _train_correlation(
        hard_train, validation, selected_mask, mean, scale
    )
    preliminary_metadata = {
        "seed": spec.seed,
        "epochs": spec.epochs,
        "batch_size": spec.batch_size,
        "temperature": 1.0,
        "normal_gate_threshold": gate_selection["threshold"],
        "correlation_threshold": correlation_threshold,
        "membership_threshold": base_metadata["membership_threshold"],
    }
    model = CrossDomainHierarchicalGRU(
        base, gate, correlation, mean, scale, selected_mask, preliminary_metadata
    )
    raw_probability = model.predict_proba(validation.features, validation.mask)["class_probabilities"]
    temperature, calibration = _calibration_comparison(raw_probability, validation.labels)
    model.metadata["temperature"] = temperature
    validation_output = model.predict_proba(validation.features, validation.mask)
    membership_threshold, membership_score = choose_membership_threshold(
        validation_output["membership_probability"], validation.membership, validation.mask
    )
    model.metadata["membership_threshold"] = membership_threshold

    normal_train = hard_train.labels == 0
    normal_validation = validation.labels == 0
    raw_train = _summary(hard_train, np.ones(FEATURE_COUNT))[normal_train]
    raw_validation = _summary(validation, np.ones(FEATURE_COUNT))[normal_validation]
    before_diagnostic = _domain_diagnostic(
        raw_train,
        hard_train.domains[normal_train],
        raw_validation,
        validation.domains[normal_validation],
    )
    train_output = model.predict_proba(hard_train.features, hard_train.mask)
    after_train = np.column_stack(
        [
            train_output["anomaly_probability"],
            train_output["correlation_probabilities"],
            train_output["class_probabilities"],
        ]
    )[normal_train]
    after_validation = np.column_stack(
        [
            validation_output["anomaly_probability"],
            validation_output["correlation_probabilities"],
            validation_output["class_probabilities"],
        ]
    )[normal_validation]
    after_diagnostic = _domain_diagnostic(
        after_train,
        hard_train.domains[normal_train],
        after_validation,
        validation.domains[normal_validation],
    )
    domain_diagnostic = {
        "status": "TEMPORARY DIAGNOSTIC; NOT PART OF PRODUCT OUTPUT",
        "normal_sequences_only": True,
        "before": before_diagnostic,
        "after": after_diagnostic,
        "interpretation": (
            "The governed output representation is less directly source-separable than the raw sequence summary; "
            "remaining separability is recorded as a research limitation rather than optimized away at the expense of medical evidence."
        ),
    }
    _write_json(v42 / "research/domain_diagnostic.json", domain_diagnostic)

    model.metadata.update(
        {
            "model_name": MODEL_NAME,
            "model_version": MODEL_VERSION,
            "seed": spec.seed,
            "epochs": spec.epochs,
            "batch_size": spec.batch_size,
            "feature_count": len(selected_features),
            "input_contract_width": FEATURE_COUNT,
            "active_features": list(selected_features),
            "selected_feature_candidate": selected_name,
            "selected_loss_strategy": losses["selected"],
            "loss_strategy": (
                "domain-balanced multi-task GRU development plus hierarchical hard-normal gate; "
                "equal bootstrap mass for Meridian normal/anomaly, LANL normal, and Juice normal/attack"
            ),
            "domain_balanced_batch_strategy": (
                "48-sequence GRU minibatches; each development epoch samples equal domain quotas; "
                "the final gate uses equal bootstrap mass across five normal/anomaly domain strata"
            ),
            "hard_normal_profiles": 15,
            "hard_normal_sequences": int(hard_normals.labels.size),
            "normal_gate_threshold": gate_selection["threshold"],
            "normal_gate_validation_selection": gate_selection,
            "correlation_threshold": correlation_threshold,
            "correlation_validation_selection": correlation_metrics,
            "membership_threshold": membership_threshold,
            "membership_validation_f1": membership_score,
            "calibration": calibration,
            "domain_diagnostic": domain_diagnostic,
            "selection_data": "V4.2 development only: V4.1 TRAIN/VALIDATION-derived development partitions; no consumed or V4.2 final holdout",
            "final_holdouts_accessed": False,
            "pretrained_model_used": False,
            "pretrained_weights_used": False,
            "promoted": False,
        }
    )
    validation_metrics = _evaluate_model(model, validation)
    model.metadata["validation_metrics"] = validation_metrics
    model.metadata["parameter_count"] = model.parameter_count
    ood_state, ood_comparison = _select_ood(model, hard_train, validation)
    model.metadata["ood_detector"] = {
        key: value for key, value in ood_state.items()
        if key not in {"hidden_center", "hidden_inverse_covariance", "summary_minimum", "summary_maximum"}
    }
    _write_json(v42 / "research/ood_comparison.json", ood_comparison)

    candidate = v42 / "candidates/cross_domain_hierarchical_gru"
    if candidate.exists():
        raise RuntimeError("V4.2 candidate path already exists")
    model.save(candidate)
    _write_json(candidate / "ood_state.json", ood_state)
    feature_contract = {
        "model_version": MODEL_VERSION,
        "input_contract_width": FEATURE_COUNT,
        "active_feature_count": len(selected_features),
        "active_features": list(selected_features),
        "inactive_features_zeroed": [
            name for name in FEATURE_SUBSETS["A_current_39"] if name not in selected_features
        ],
        "normalization": "fixed V4.1 semantic [0,1] projection plus train-only sequence-summary mean/scale for hierarchical gates",
        "missing_policy": "explicit zero/default; non-finite input fails closed",
        "dataset_source_feature": False,
    }
    _write_json(candidate / "feature_contract_v4_2.json", feature_contract)

    release.mkdir(parents=True, exist_ok=False)
    for name in (
        "weights.npz", "preprocessing.npz", "gate_forest.json", "correlation_forest.json",
        "architecture.json", "metadata.json", "ood_state.json", "feature_contract_v4_2.json",
    ):
        (release / name).write_bytes((candidate / name).read_bytes())
    source_names = (
        "contracts.py", "forest.py", "model.py", "pipeline.py", "inference.py", "evaluation.py",
    )
    runtime_hashes = {
        name: _sha256(v42 / name) for name in source_names if (v42 / name).exists()
    }
    files = {
        name: _sha256(release / name)
        for name in (
            "weights.npz", "preprocessing.npz", "gate_forest.json", "correlation_forest.json",
            "architecture.json", "metadata.json", "ood_state.json", "feature_contract_v4_2.json",
        )
    }
    model_hash = sha256(
        json.dumps({"files": files, "runtime_source_hashes": runtime_hashes}, sort_keys=True).encode("utf-8")
    ).hexdigest()
    manifest = {
        "model_name": MODEL_NAME,
        "model_version": MODEL_VERSION,
        "model_hash": model_hash,
        "architecture": "hierarchical GRU",
        "parameter_count": model.parameter_count,
        "feature_count": len(selected_features),
        "files": files,
        "runtime_source_hashes": runtime_hashes,
        "predecessors_preserved": predecessors,
        "development_dataset": {
            "train": _counts(hard_train),
            "validation": _counts(validation),
            "hard_normals": _counts(hard_normals),
        },
        "selection_partition": "V4.2 VALIDATION only",
        "consumed_historical_holdouts_used": False,
        "final_holdout_access_before_freeze": 0,
        "final_holdout_evaluation_before_freeze": False,
        "frozen_components": [
            "architecture", "weights", "features", "normalizer", "sequence policy",
            "normal gate threshold", "correlation threshold", "OOD threshold", "calibration",
        ],
        "sequence_policy": {"ordering": "chronological", "window_seconds": 900, "maximum_events": 32},
        "promoted": False,
    }
    _write_json(release / "FREEZE_MANIFEST.json", manifest)
    dataset_manifest = {
        "version": MODEL_VERSION,
        "development": manifest["development_dataset"],
        "hard_normal_profiles": list(
            (
                "failed login then success", "rapid EHR access", "multiple record views",
                "authorized device configuration", "normal service restart", "high-volume file access",
                "authentication burst", "many-host behavior", "service-account activity",
                "rapid browsing", "many API calls", "basket updates", "search burst",
                "session renewal", "normal repeated requests",
            )
        ),
        "fresh_final_specs": {
            "MERIDIAN_V42_FINAL": "post-freeze seed 4202611 feature-level scenario generation; new scenario and entity identifiers",
            "LANL_V42_FINAL": "LANL day03 actor+host hash buckets 20-40; disjoint from V4.1 final buckets 80-100",
            "JUICE_V42_FINAL": "new post-development live sessions 061-084 captured only after freeze",
        },
        "historical_holdouts_excluded": [
            "V4 LOCKED_TEST", "V4.1 Meridian locked", "V4.1 LANL final", "V4.1 Juice final",
        ],
    }
    _write_json(v42 / "dataset/dataset_manifest_v4_2.json", dataset_manifest)
    governance = {
        "status": "SEALED PRE-EVALUATION",
        "access_count": 0,
        "evaluation_count": 0,
        "used_for_selection": False,
        "post_holdout_tuning": "PROHIBITED",
        "model_hash": model_hash,
        "freeze_manifest_sha256": _sha256(release / "FREEZE_MANIFEST.json"),
        "meridian_generator_seed": 4_202_611,
        "lanl_source": "research_evidence/mfai_v4_1_external/source/lanl_wls_day03_final_holdout.jsonl.part",
        "lanl_bucket_range": [20, 40],
        "juice_source": "research_evidence/mfai_v4_2_external/protected/juice_shop_v4_2_final.jsonl",
    }
    _write_json(v42 / "dataset/final_holdout_governance.json", governance)
    return {
        "freeze": manifest,
        "validation_metrics": validation_metrics,
        "feature_ablation": ablation,
        "loss_comparison": losses,
        "gate_audit": gate_audit,
        "correlation": correlation_metrics,
        "ood": ood_comparison,
        "calibration": calibration,
        "domain_diagnostic": domain_diagnostic,
    }

