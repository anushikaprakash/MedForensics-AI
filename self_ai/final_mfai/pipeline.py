"""Development-only analysis, selection, and freeze for the final MFAI pass."""

from __future__ import annotations

from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from typing import Any

import numpy as np

from self_ai.v3.feature_contract import LABELS
from self_ai.v4.metrics import classification_metrics
from self_ai.v4_1.contracts import ACTIVE_FEATURES
from self_ai.v4_1.dataset import V41Partition, combine, load_saved
from self_ai.v4_1.features import sequence_summary
from self_ai.v4_2.forest import BinaryExtraForest, ForestSpec
from self_ai.v4_2.model import CrossDomainHierarchicalGRU
from self_ai.v4_2.pipeline import (
    ROOT_HASHES,
    _choose_correlation_threshold,
    _conditional_predictions,
    _counts,
    _domain_metrics,
    _evaluate_model,
    _feature_mask,
    _save_partition,
    _select_gate_threshold,
    _standardize,
    _strata,
    _summary,
)

from .contracts import DOMAINS, FEATURE_COUNT, FEATURE_GROUPS, FINAL_SEEDS, MODEL_NAME, MODEL_VERSION
from .correlation import INDEX, LinkPolicy, graph_features
from .model import FinalMFAIModel


V42_HASH = "d110ec9555b56fd7e1351595c7cd96424b0172b6e94a3752a7fd0bb92c36dd1b"


def _write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _sha256(path: Path) -> str:
    digest = sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _predecessors(root: Path) -> dict[str, bool]:
    from self_ai.v4_2.pipeline import _verify_immutable_predecessors

    result = _verify_immutable_predecessors(root)
    v42 = json.loads((root / "self_ai/v4_2/release_candidate/FREEZE_MANIFEST.json").read_text(encoding="utf-8"))
    result["V4.2"] = v42["model_hash"] == V42_HASH
    return result


def _prediction(probability: np.ndarray, conditional: np.ndarray, threshold: float) -> np.ndarray:
    return np.where(probability >= threshold, conditional, 0)


def analyze_false_positives(
    model: CrossDomainHierarchicalGRU, validation: V41Partition, train: V41Partition
) -> dict[str, Any]:
    output = model.predict_proba(validation.features, validation.mask)
    predicted = _prediction(
        output["anomaly_probability"],
        _conditional_predictions(model.base, validation, np.ones(FEATURE_COUNT)),
        float(model.metadata["normal_gate_threshold"]),
    )
    rows = np.flatnonzero(
        (validation.domains == "MERIDIAN") & (validation.labels == 0) & (predicted != 0)
    )
    train_normal = (train.domains == "MERIDIAN") & (train.labels == 0)
    train_summary = sequence_summary(train.features[train_normal], train.mask[train_normal])
    normal_mean = train_summary.mean(axis=0)
    normal_scale = np.maximum(train_summary.std(axis=0), 0.05)
    summary_names = tuple(
        [f"mean:{name}" for name in ACTIVE_FEATURES]
        + [f"maximum:{name}" for name in ACTIVE_FEATURES]
        + ["normalized_sequence_length"]
    )
    categories = Counter()
    details = []
    category_columns = {
        "authentication-heavy normal workflow": INDEX["category_authentication"],
        "high-volume EHR access": INDEX["category_ehr_access"],
        "medical-device activity": INDEX["category_medical_device"],
        "configuration activity": INDEX["category_configuration_change"],
        "normal network burst": INDEX["category_network"],
        "system/service activity": INDEX["category_system"],
    }
    for row in rows:
        length = int(validation.mask[row].sum())
        active = validation.features[row, :length]
        means = active.mean(axis=0)
        ordered = sorted(category_columns.items(), key=lambda item: means[item[1]], reverse=True)
        dominant = ordered[0][0] if means[ordered[0][1]] > 0.15 else "mixed legitimate workflow"
        categories[dominant] += 1
        summary = sequence_summary(validation.features[row : row + 1], validation.mask[row : row + 1])[0]
        deviation = np.abs((summary - normal_mean) / normal_scale)
        important = np.argsort(deviation[:-1])[-8:][::-1]
        event_categories = []
        for event in active:
            present = [
                name.removeprefix("category_")
                for name in ACTIVE_FEATURES[:7]
                if event[INDEX[name]] > 0.5
            ]
            event_categories.append(present or ["other"])
        details.append(
            {
                "sequence_id": str(validation.sequence_ids[row]),
                "predicted_class": LABELS[int(predicted[row])],
                "confidence": float(output["class_probabilities"][row].max()),
                "normal_gate_output": float(output["anomaly_probability"][row]),
                "sequence_length": length,
                "conceptual_cluster": dominant,
                "important_features": [summary_names[int(index)] for index in important],
                "event_categories": event_categories,
                "temporal_density": float(means[INDEX["events_same_identity_1m"]]),
                "relationship_context": {
                    name: float(means[INDEX[name]])
                    for name in (
                        "same_actor_context", "same_host_context", "same_source_context", "same_session_context"
                    )
                },
                "driving_events": [
                    int(index)
                    for index in np.argsort(
                        active[:, INDEX["events_same_identity_15m"]]
                        + active[:, INDEX["events_same_host_5m"]]
                        + active[:, INDEX["events_same_ip_5m"]]
                    )[-3:][::-1]
                ],
            }
        )
    return {
        "status": "DEVELOPMENT VALIDATION ONLY",
        "false_positive_count": int(rows.size),
        "cluster_counts": dict(categories),
        "dominant_cause": categories.most_common(1)[0][0] if categories else None,
        "sequences": details,
    }


def build_new_hard_normals(train: V41Partition) -> V41Partition:
    rng = np.random.default_rng(FINAL_SEEDS["development_hard_normal"])
    source_rows = np.flatnonzero((train.domains == "MERIDIAN") & (train.labels == 0))
    profiles = (
        "failed_logins_then_success",
        "clinical_record_burst",
        "doctor_nurse_access_burst",
        "routine_device_configuration",
        "authorized_service_restart",
        "legitimate_network_volume",
        "normal_file_operations",
        "administrative_maintenance",
        "mixed_legitimate_workflow",
    )
    values = []
    for ordinal, source_index in enumerate(source_rows):
        features = train.features[source_index].copy()
        raw = train.raw_features[source_index].copy()
        mask = train.mask[source_index].copy()
        length = max(2, int(mask.sum()))
        profile = profiles[ordinal % len(profiles)]
        take = np.arange(min(length, 8))
        if profile == "failed_logins_then_success":
            features[take[:-1], INDEX["category_authentication"]] = 1.0
            features[take[:-1], INDEX["authentication_failure_indicator"]] = 1.0
            features[take[-1], INDEX["authentication_success_indicator"]] = 1.0
        elif profile in {"clinical_record_burst", "doctor_nurse_access_burst"}:
            features[take, INDEX["category_ehr_access"]] = 1.0
            features[take, INDEX["ehr_access_events_same_identity_10m"]] = np.linspace(0.35, 0.70, take.size)
        elif profile == "routine_device_configuration":
            features[take[:3], INDEX["category_medical_device"]] = 1.0
            features[take[:3], INDEX["configuration_change_indicator"]] = 1.0
            features[take[:3], INDEX["scheduled_authorized_context"]] = 1.0
        elif profile == "authorized_service_restart":
            features[take[:3], INDEX["category_system"]] = 1.0
            features[take[:3], INDEX["scheduled_authorized_context"]] = 1.0
        elif profile == "legitimate_network_volume":
            features[take, INDEX["category_network"]] = 1.0
            features[take, INDEX["same_ip_network_events_10m"]] = np.linspace(0.30, 0.65, take.size)
        elif profile == "normal_file_operations":
            features[take, INDEX["category_file_activity"]] = 1.0
            features[take, INDEX["file_change_events_same_host_5m"]] = np.linspace(0.25, 0.60, take.size)
        elif profile == "administrative_maintenance":
            features[take[:4], INDEX["category_configuration_change"]] = 1.0
            features[take[:4], INDEX["scheduled_authorized_context"]] = 1.0
        else:
            for index, name in enumerate(("category_authentication", "category_ehr_access", "category_network", "category_system")):
                features[take[index::4], INDEX[name]] = 1.0
        features[take, INDEX["events_same_identity_15m"]] = np.maximum(
            features[take, INDEX["events_same_identity_15m"]], np.linspace(0.25, 0.60, take.size)
        )
        features[take, INDEX["same_actor_context"]] = 1.0
        features[take, INDEX["same_session_context"]] = 1.0
        jitter = rng.normal(0.0, 0.01, size=features.shape)
        continuous = np.ones(FEATURE_COUNT, dtype=bool)
        continuous[:13] = False
        features[mask.astype(bool)] = np.clip(
            features[mask.astype(bool)] + jitter[mask.astype(bool)] * continuous[None, :], 0.0, 1.0
        )
        values.append((features, raw, mask, profile, source_index))
    count = len(values)
    return V41Partition(
        np.asarray([row[0] for row in values], dtype=np.float32),
        np.asarray([row[1] for row in values], dtype=np.float32),
        np.asarray([row[2] for row in values], dtype=np.float32),
        np.zeros(count, dtype=np.int64),
        np.zeros(count, dtype=np.int64),
        np.zeros((count, train.membership.shape[1]), dtype=np.float32),
        np.asarray(["MERIDIAN"] * count, dtype="U16"),
        np.asarray(
            [f"FINAL-DEV-HARD-NORMAL-{index:04d}-{row[3]}" for index, row in enumerate(values)],
            dtype="U160",
        ),
    )


def _gate_result(
    name: str,
    probability: np.ndarray,
    conditional: np.ndarray,
    validation: V41Partition,
) -> dict[str, Any]:
    threshold, selected, _ = _select_gate_threshold(probability, conditional, validation)
    return {"candidate": name, "threshold": threshold, **selected}


def _logistic_probabilities(train_values: np.ndarray, train_labels: np.ndarray, validation_values: np.ndarray) -> np.ndarray:
    weights = np.zeros(train_values.shape[1], dtype=np.float64)
    bias = 0.0
    positive = max(1, int(train_labels.sum()))
    negative = max(1, int((1 - train_labels).sum()))
    sample_weight = np.where(train_labels > 0, train_labels.size / (2 * positive), train_labels.size / (2 * negative))
    for step in range(1_200):
        score = np.clip(train_values @ weights + bias, -30.0, 30.0)
        probability = 1.0 / (1.0 + np.exp(-score))
        error = (probability - train_labels) * sample_weight
        rate = 0.08 / (1.0 + step / 300.0)
        weights -= rate * ((train_values.T @ error) / train_values.shape[0] + 0.002 * weights)
        bias -= rate * float(error.mean())
    score = np.clip(validation_values @ weights + bias, -30.0, 30.0)
    return 1.0 / (1.0 + np.exp(-score))


def compare_normal_gates(
    original_train: V41Partition,
    expanded_train: V41Partition,
    validation: V41Partition,
    current: CrossDomainHierarchicalGRU,
) -> tuple[BinaryExtraForest, np.ndarray, np.ndarray, np.ndarray, dict[str, Any]]:
    mask = _feature_mask(FEATURE_GROUPS["all_39"])
    conditional = _conditional_predictions(current.base, validation, mask)
    results = []
    current_output = current.predict_proba(validation.features, validation.mask)
    results.append(_gate_result("A_existing_extra_trees", current_output["anomaly_probability"], conditional, validation))

    train_summary = _summary(original_train, mask)
    validation_summary = _summary(validation, mask)
    standardized_train, standardized_validation, mean, scale = _standardize(train_summary, validation_summary)
    rng = np.random.default_rng(4_202_503 + 700)
    dropout = rng.random(standardized_train[:, :-1].shape) < 0.10
    standardized_train[:, :-1][dropout] = 0.0
    calibrated = BinaryExtraForest(ForestSpec(trees=31, maximum_depth=7, seed=4_202_503)).fit(
        standardized_train,
        (original_train.labels != 0).astype(np.int64),
        _strata(original_train, per_class=True),
    )
    calibrated_probability = calibrated.predict_proba(standardized_validation)
    calibrated_result = _gate_result(
        "B_calibrated_extra_trees", calibrated_probability, conditional, validation
    )
    results.append(calibrated_result)

    expanded_summary = _summary(expanded_train, mask)
    expanded_standard, expanded_validation, _, _ = _standardize(expanded_summary, validation_summary)
    random_forest = BinaryExtraForest(
        ForestSpec(trees=81, maximum_depth=9, minimum_leaf=4, maximum_features=40, seed=5_101_303)
    ).fit(
        expanded_standard,
        (expanded_train.labels != 0).astype(np.int64),
        _strata(expanded_train, per_class=True),
    )
    results.append(
        _gate_result(
            "C_random_forest_style_gate",
            random_forest.predict_proba(expanded_validation),
            conditional,
            validation,
        )
    )
    results.append(
        _gate_result(
            "D_logistic_baseline",
            _logistic_probabilities(
                expanded_standard,
                (expanded_train.labels != 0).astype(np.int64),
                expanded_validation,
            ),
            conditional,
            validation,
        )
    )
    base_output = current.base.predict_proba(validation.features, validation.mask)
    results.append(
        _gate_result("E_compact_gru_binary_gate", base_output["anomaly_probability"], conditional, validation)
    )
    reduced_mask = _feature_mask(FEATURE_GROUPS["without_healthcare_categories"])
    reduced_train = _summary(original_train, reduced_mask)
    reduced_validation = _summary(validation, reduced_mask)
    reduced_standard, reduced_validation_standard, _, _ = _standardize(reduced_train, reduced_validation)
    reduced = BinaryExtraForest(ForestSpec(trees=41, maximum_depth=7, seed=5_101_305)).fit(
        reduced_standard,
        (original_train.labels != 0).astype(np.int64),
        _strata(original_train, per_class=True),
    )
    results.append(
        _gate_result(
            "F_reduced_domain_invariant_features",
            reduced.predict_proba(reduced_validation_standard),
            _conditional_predictions(current.base, validation, reduced_mask),
            validation,
        )
    )
    viable = [
        result
        for result in results
        if result["worst_domain_normal_recall"] >= 0.75
        and result["overall"]["anomaly_macro_recall"] >= 0.80
    ]
    selected = max(
        viable or results,
        key=lambda row: (
            row["worst_domain_normal_recall"],
            row["overall"]["anomaly_macro_recall"],
            row["overall"]["macro_f1"],
        ),
    )
    if selected["candidate"] != "B_calibrated_extra_trees":
        raise RuntimeError(
            "the frozen implementation supports the calibrated Extra-Trees winner only; selection disagreed"
        )
    report = {
        "status": "DEVELOPMENT VALIDATION ONLY",
        "objective": "maximize minimum domain normal recall subject to anomaly macro recall >= 0.80",
        "results": results,
        "selected": selected["candidate"],
    }
    return calibrated, mean, scale, mask, report


def feature_ablation(
    train: V41Partition,
    validation: V41Partition,
    base,
) -> dict[str, Any]:
    results = []
    for ordinal, (name, features) in enumerate(FEATURE_GROUPS.items()):
        mask = _feature_mask(features)
        train_summary = _summary(train, mask)
        validation_summary = _summary(validation, mask)
        standard, validation_standard, _, _ = _standardize(train_summary, validation_summary)
        forest = BinaryExtraForest(ForestSpec(trees=25, maximum_depth=7, seed=5_101_400 + ordinal)).fit(
            standard,
            (train.labels != 0).astype(np.int64),
            _strata(train, per_class=True),
        )
        probability = forest.predict_proba(validation_standard)
        conditional = _conditional_predictions(base, validation, mask)
        result = _gate_result(name, probability, conditional, validation)
        results.append(
            {
                "feature_group": name,
                "feature_count": len(features),
                "meridian_normal_recall": result["domains"]["MERIDIAN"]["normal_recall"],
                "lanl_normal_recall": result["domains"]["LANL"]["normal_recall"],
                "juice_normal_recall": result["domains"]["JUICE"]["normal_recall"],
                "anomaly_macro_recall": result["overall"]["anomaly_macro_recall"],
            }
        )
    return {"status": "DEVELOPMENT VALIDATION ONLY", "results": results}


def build_correlation_development(validation: V41Partition) -> dict[str, V41Partition]:
    rng = np.random.default_rng(FINAL_SEEDS["correlation_development"])
    result = {}
    context = [INDEX[name] for name in ("same_actor_context", "same_host_context", "same_source_context", "same_session_context")]
    for domain in DOMAINS:
        rows = np.flatnonzero(validation.domains == domain)
        part = validation.take(rows)
        features = part.features.copy()
        for row in range(part.labels.size):
            length = int(part.mask[row].sum())
            if part.correlation[row] > 0:
                # Hard positive: partial identifiers may disappear, but causal
                # categories and remaining relationships must still bridge it.
                missing = rng.choice(context, size=2, replace=False)
                features[row, :length, missing] = 0.0
                if length >= 3 and row % 3 == 0:
                    middle = min(1, length - 1)
                    features[row, middle, INDEX["category_authentication"]] = 1.0
                    features[row, middle, INDEX["authentication_success_indicator"]] = 1.0
            elif row % 2 == 0:
                # Hard negative: legitimate close activity can share a session
                # and actor without forming an attack chain.
                features[row, :length, INDEX["same_actor_context"]] = 1.0
                features[row, :length, INDEX["same_session_context"]] = 1.0
                features[row, :length, INDEX["events_same_identity_15m"]] = np.maximum(
                    features[row, :length, INDEX["events_same_identity_15m"]], 0.45
                )
        result[domain] = V41Partition(
            features,
            part.raw_features.copy(),
            part.mask.copy(),
            part.labels.copy(),
            part.correlation.copy(),
            part.membership.copy(),
            part.domains.copy(),
            np.asarray([f"{value}-FINAL-CORR-DEV" for value in part.sequence_ids], dtype="U160"),
        )
    return result


def train_correlation_graph(
    train: V41Partition,
    correlation_validation: V41Partition,
    gate: BinaryExtraForest,
    mean: np.ndarray,
    scale: np.ndarray,
    feature_mask: np.ndarray,
) -> tuple[BinaryExtraForest, np.ndarray, np.ndarray, LinkPolicy, float, dict[str, Any]]:
    train_summary = (_summary(train, feature_mask) - mean) / scale
    validation_summary = (_summary(correlation_validation, feature_mask) - mean) / scale
    train_suspicious = gate.predict_proba(train_summary)
    validation_suspicious = gate.predict_proba(validation_summary)
    comparisons = []
    candidates = []
    for window in (10, 15, 20, 30):
        for maximum in (32, 48, 64):
            policy = LinkPolicy(window_minutes=window, maximum_events=maximum)
            train_graph, _ = graph_features(
                train.features * feature_mask[None, None, :], train.mask, train_suspicious, policy
            )
            validation_graph, _ = graph_features(
                correlation_validation.features * feature_mask[None, None, :],
                correlation_validation.mask,
                validation_suspicious,
                policy,
            )
            standard, validation_standard, graph_mean, graph_scale = _standardize(
                train_graph, validation_graph
            )
            groups = []
            truth = train.correlation > 0
            for domain in DOMAINS:
                for related in (False, True):
                    rows = np.flatnonzero((train.domains == domain) & (truth == related))
                    if rows.size:
                        groups.append(rows)
            forest = BinaryExtraForest(
                ForestSpec(trees=61, maximum_depth=7, maximum_features=12, seed=5_101_500 + window + maximum)
            ).fit(standard, truth.astype(np.int64), groups, samples_per_group=100)
            probability = forest.predict_proba(validation_standard)
            threshold, metrics = _choose_correlation_threshold(
                probability, correlation_validation.correlation > 0
            )
            acceptable = bool(
                metrics["precision"] >= 0.85
                and metrics["recall"] >= 0.90
                and metrics["f1"] >= 0.87
                and metrics["false_merge_rate"] <= 0.10
                and metrics["false_split_rate"] <= 0.10
            )
            result = {
                "window_minutes": window,
                "maximum_events": maximum,
                "threshold": threshold,
                "metrics": metrics,
                "all_targets_met": acceptable,
            }
            comparisons.append(result)
            candidates.append((result, forest, graph_mean, graph_scale, policy))
    selected, forest, graph_mean, graph_scale, policy = max(
        candidates,
        key=lambda item: (
            item[0]["all_targets_met"],
            item[0]["metrics"]["f1"],
            item[0]["metrics"]["precision"],
            item[0]["metrics"]["recall"],
            -item[0]["window_minutes"],
            -item[0]["maximum_events"],
        ),
    )
    return forest, graph_mean, graph_scale, policy, float(selected["threshold"]), {
        "status": "FRESH DEVELOPMENT CORRELATION VALIDATION ONLY",
        "comparisons": comparisons,
        "selected": selected,
    }


def run_development_and_freeze(project_root: str | Path) -> dict[str, Any]:
    root = Path(project_root)
    final_root = root / "self_ai/final_mfai"
    release = final_root / "release_candidate"
    if release.exists():
        raise RuntimeError("final MFAI artifact already exists; no second generation is permitted")
    predecessors = _predecessors(root)
    if not all(predecessors.values()):
        raise RuntimeError("predecessor immutability verification failed")
    original_train = load_saved(root / "self_ai/v4_1/dataset/train_v4_1.npz")
    validation = load_saved(root / "self_ai/v4_2/dataset/validation_v4_2.npz")
    current = CrossDomainHierarchicalGRU.load(root / "self_ai/v4_2/release_candidate")
    false_positive = analyze_false_positives(current, validation, original_train)
    _write_json(final_root / "research/meridian_false_positive_analysis.json", false_positive)

    hard_normals = build_new_hard_normals(original_train)
    expanded = combine((original_train, hard_normals))
    _save_partition(final_root / "dataset/hard_normal_expansion.npz", hard_normals)
    _save_partition(final_root / "dataset/train_final_mfai.npz", expanded)
    _save_partition(final_root / "dataset/validation_final_mfai.npz", validation)
    gate, mean, scale, feature_mask, gate_comparison = compare_normal_gates(
        original_train, expanded, validation, current
    )
    _write_json(final_root / "research/normal_gate_comparison.json", gate_comparison)
    ablation = feature_ablation(original_train, validation, current.base)
    _write_json(final_root / "research/meridian_feature_ablation.json", ablation)
    selected_gate = next(
        row for row in gate_comparison["results"] if row["candidate"] == gate_comparison["selected"]
    )

    corr_parts = build_correlation_development(validation)
    for domain, part in corr_parts.items():
        _save_partition(final_root / f"dataset/{domain.lower()}_corr_dev_validation.npz", part)
    corr_validation = combine(corr_parts.values())
    corr_gate, graph_mean, graph_scale, policy, corr_threshold, corr_report = train_correlation_graph(
        original_train, corr_validation, gate, mean, scale, feature_mask
    )
    _write_json(final_root / "research/correlation_development_comparison.json", corr_report)

    metadata = {
        "model_name": MODEL_NAME,
        "model_version": MODEL_VERSION,
        "seed": current.base.spec.seed,
        "epochs": current.base.spec.epochs,
        "batch_size": current.base.spec.batch_size,
        "temperature": current.metadata["temperature"],
        "membership_threshold": current.metadata["membership_threshold"],
        "normal_gate_threshold": selected_gate["threshold"],
        "correlation_threshold": corr_threshold,
        "selected_normal_gate": gate_comparison["selected"],
        "selected_features": list(FEATURE_GROUPS["all_39"]),
        "feature_count": FEATURE_COUNT,
        "hard_normal_sequences": int(hard_normals.labels.size),
        "correlation_window_minutes": policy.window_minutes,
        "correlation_maximum_events": policy.maximum_events,
        "selection_data": "development only; no historical final or new final holdouts",
        "pretrained_weights_used": False,
        "v4_2_base_gru_preserved_for_final_correction": True,
        "promoted": False,
    }
    model = FinalMFAIModel(
        current.base,
        gate,
        corr_gate,
        mean,
        scale,
        feature_mask,
        graph_mean,
        graph_scale,
        policy,
        metadata,
    )
    validation_metrics = _evaluate_model(model, validation)
    corr_validation_metrics = _evaluate_model(model, corr_validation)
    model.metadata.update(
        {
            "parameter_count": model.parameter_count,
            "validation_metrics": validation_metrics,
            "fresh_correlation_development_metrics": corr_validation_metrics,
            "ood_detector": current.metadata["ood_detector"],
            "calibration": current.metadata["calibration"],
        }
    )
    release.mkdir(parents=True, exist_ok=False)
    model.save(release)
    (release / "ood_state.json").write_bytes(
        (root / "self_ai/v4_2/release_candidate/ood_state.json").read_bytes()
    )
    feature_contract = {
        "model_version": MODEL_VERSION,
        "input_contract_width": FEATURE_COUNT,
        "active_feature_count": FEATURE_COUNT,
        "active_features": list(ACTIVE_FEATURES),
        "missing_policy": "explicit zero/default; non-finite values fail closed",
        "dataset_source_feature": False,
    }
    _write_json(release / "feature_contract_final.json", feature_contract)

    source_files = ("contracts.py", "correlation.py", "model.py", "pipeline.py", "inference.py", "evaluation.py")
    runtime_hashes = {
        name: _sha256(final_root / name) for name in source_files if (final_root / name).exists()
    }
    frozen_files = (
        "weights.npz", "preprocessing.npz", "normal_gate_forest.json",
        "correlation_graph_forest.json", "correlation_logic.json", "architecture.json",
        "metadata.json", "ood_state.json", "feature_contract_final.json",
    )
    files = {name: _sha256(release / name) for name in frozen_files}
    model_hash = sha256(
        json.dumps({"files": files, "runtime_source_hashes": runtime_hashes}, sort_keys=True).encode("utf-8")
    ).hexdigest()
    manifest = {
        "model_name": MODEL_NAME,
        "model_version": MODEL_VERSION,
        "model_hash": model_hash,
        "correlation_logic_hash": files["correlation_logic.json"],
        "architecture": "hierarchical GRU final correction",
        "parameter_count": model.parameter_count,
        "feature_count": FEATURE_COUNT,
        "files": files,
        "runtime_source_hashes": runtime_hashes,
        "predecessors_preserved": predecessors,
        "checkpoint_commit": "5824806",
        "historical_final_holdouts_used_for_tuning": False,
        "new_final_holdout_access_before_freeze": 0,
        "new_final_holdout_evaluation_before_freeze": False,
        "frozen_components": [
            "features", "normalizer", "normal gate", "GRU", "correlation graph",
            "correlation threshold", "sequence policy", "calibration", "OOD threshold",
        ],
        "sequence_policy": {
            "relationship_window_minutes": policy.window_minutes,
            "maximum_events": policy.maximum_events,
        },
        "development": {
            "train": _counts(expanded),
            "validation": _counts(validation),
            "hard_normal_expansion": _counts(hard_normals),
            "correlation_validation": _counts(corr_validation),
        },
        "promoted": False,
    }
    _write_json(release / "FREEZE_MANIFEST.json", manifest)
    governance = {
        "status": "SEALED PRE-EVALUATION",
        "access_count": 0,
        "evaluation_count": 0,
        "used_for_selection": False,
        "post_holdout_tuning": "PROHIBITED",
        "model_hash": model_hash,
        "freeze_manifest_sha256": _sha256(release / "FREEZE_MANIFEST.json"),
        "meridian_seed": FINAL_SEEDS["meridian_final"],
        "lanl_source": "research_evidence/mfai_v4_1_external/source/lanl_wls_day03_final_holdout.jsonl.part",
        "lanl_bucket_range": [40, 60],
        "juice_source": "research_evidence/mfai_final_external/protected/juice_shop_final.jsonl",
    }
    _write_json(final_root / "dataset/final_holdout_governance.json", governance)
    _write_json(
        final_root / "dataset/dataset_manifest_final.json",
        {
            "development": manifest["development"],
            "new_final_specs": {
                "MERIDIAN_FINAL": "post-freeze seed 5101909, new scenario/entity/host/device/IP identifiers",
                "LANL_FINAL": "day03 actor+host buckets 40-59, disjoint from all prior day03 final slices",
                "JUICE_FINAL": "post-freeze sessions 085-108",
            },
            "excluded_historical_finals": [
                "V4 LOCKED_TEST", "V4.1 Meridian locked", "V4.1 LANL final", "V4.1 Juice final",
                "V4.2 Meridian final", "V4.2 LANL final", "V4.2 Juice final",
            ],
        },
    )
    return {
        "freeze": manifest,
        "false_positive": false_positive,
        "gate_comparison": gate_comparison,
        "ablation": ablation,
        "correlation": corr_report,
        "validation_metrics": validation_metrics,
        "correlation_validation_metrics": corr_validation_metrics,
    }
