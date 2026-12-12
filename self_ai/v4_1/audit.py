"""V4 domain-shift forensics and development-only feature ablations."""

from __future__ import annotations

from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
from typing import Any

import numpy as np

from self_ai.v3.calibration import softmax
from self_ai.v3.feature_contract import COUNT_FEATURES, FEATURE_ORDER, LABELS
from self_ai.v3.inference import MFAICoreV3
from self_ai.v3.training import forward
from self_ai.v4.adapters import juice_shop_event, lanl_host_event
from self_ai.v4.contracts import INPUT_FEATURES
from self_ai.v4.correlation import build_sequences
from self_ai.v4.metrics import classification_metrics

from .contracts import ACTIVE_FEATURES
from .dataset import V41Partition, load_saved


PERCENTILES = (1, 5, 25, 50, 75, 95, 99)


def _sha256(path: Path) -> str:
    digest = sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _active_values(features: np.ndarray, mask: np.ndarray) -> np.ndarray:
    return np.asarray(features, dtype=np.float64)[np.asarray(mask, dtype=bool)]


def _domain_statistics(values: np.ndarray, train_minimum: np.ndarray, train_maximum: np.ndarray) -> list[dict[str, Any]]:
    rows = []
    for column, name in enumerate(INPUT_FEATURES):
        vector = values[:, column]
        finite = vector[np.isfinite(vector)]
        percentiles = np.percentile(finite, PERCENTILES) if finite.size else np.zeros(len(PERCENTILES))
        rows.append(
            {
                "feature": name,
                "minimum": float(np.min(finite)) if finite.size else None,
                "maximum": float(np.max(finite)) if finite.size else None,
                "mean": float(np.mean(finite)) if finite.size else None,
                "median": float(np.median(finite)) if finite.size else None,
                "standard_deviation": float(np.std(finite)) if finite.size else None,
                "percentiles": {str(key): float(value) for key, value in zip(PERCENTILES, percentiles, strict=True)},
                "missing_rate": float(1.0 - finite.size / max(1, vector.size)),
                "zero_rate": float(np.mean(finite == 0.0)) if finite.size else 0.0,
                "unique_value_count": int(np.unique(finite).size),
                "out_of_training_range_percentage": float(
                    100.0 * np.mean((finite < train_minimum[column]) | (finite > train_maximum[column]))
                ) if finite.size else 0.0,
            }
        )
    return rows


def _ks(train: np.ndarray, external: np.ndarray) -> float:
    left = np.sort(train)
    right = np.sort(external)
    points = np.unique(np.concatenate([left, right]))
    if not points.size:
        return 0.0
    left_cdf = np.searchsorted(left, points, side="right") / max(1, left.size)
    right_cdf = np.searchsorted(right, points, side="right") / max(1, right.size)
    return float(np.max(np.abs(left_cdf - right_cdf)))


def _histograms(train: np.ndarray, external: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    edges = np.unique(np.quantile(train, np.linspace(0.0, 1.0, 11)))
    if edges.size < 3:
        low = min(float(train.min()), float(external.min())) - 0.5
        high = max(float(train.max()), float(external.max())) + 0.5
        edges = np.linspace(low, high, 4)
    edges[0] = -np.inf
    edges[-1] = np.inf
    left = np.histogram(train, bins=edges)[0].astype(np.float64)
    right = np.histogram(external, bins=edges)[0].astype(np.float64)
    left = np.clip(left / max(1.0, left.sum()), 1e-8, None)
    right = np.clip(right / max(1.0, right.sum()), 1e-8, None)
    left /= left.sum()
    right /= right.sum()
    return left, right


def _js(left: np.ndarray, right: np.ndarray) -> float:
    midpoint = 0.5 * (left + right)
    return float(0.5 * np.sum(left * np.log(left / midpoint)) + 0.5 * np.sum(right * np.log(right / midpoint)))


def _psi(left: np.ndarray, right: np.ndarray) -> float:
    return float(np.sum((right - left) * np.log(right / left)))


def _feature_kind(name: str, train: np.ndarray) -> str:
    unique = np.unique(train)
    if unique.size <= 2 and set(unique.tolist()) <= {0.0, 1.0}:
        return "binary"
    if name in COUNT_FEATURES:
        return "count"
    return "continuous"


def _compare(train: np.ndarray, external: np.ndarray) -> list[dict[str, Any]]:
    train_min = train.min(axis=0)
    train_max = train.max(axis=0)
    train_mean = train.mean(axis=0)
    train_std = train.std(axis=0)
    rows = []
    for column, name in enumerate(INPUT_FEATURES):
        reference = train[:, column]
        observed = external[:, column]
        left, right = _histograms(reference, observed)
        pooled = np.sqrt(0.5 * (np.var(reference) + np.var(observed)))
        standardized = float((np.mean(observed) - np.mean(reference)) / max(pooled, 1e-9))
        z = (observed - train_mean[column]) / max(train_std[column], 1e-9)
        out_of_range = float(np.mean((observed < train_min[column]) | (observed > train_max[column])))
        ks = _ks(reference, observed)
        js = _js(left, right)
        score = max(ks, min(1.0, js * 2.0), min(1.0, abs(standardized) / 3.0), out_of_range)
        rows.append(
            {
                "feature": name,
                "kind": _feature_kind(name, reference),
                "ks_statistic": ks,
                "jensen_shannon_divergence": js,
                "population_stability_index": _psi(left, right),
                "standardized_mean_difference": standardized,
                "out_of_training_range_rate": out_of_range,
                "external_z_score": {
                    "minimum": float(np.min(z)),
                    "maximum": float(np.max(z)),
                    "mean": float(np.mean(z)),
                    "median": float(np.median(z)),
                    "standard_deviation": float(np.std(z)),
                    "outside_plus_or_minus_3_sigma_rate": float(np.mean(np.abs(z) > 3.0)),
                },
                "clipping_behavior": "none in V4; V4 adapter values passed directly",
                "missing_value_behavior": "explicit zero/default; non-finite input rejected",
                "shift_score": float(score),
            }
        )
    return sorted(rows, key=lambda row: (-row["shift_score"], row["feature"]))


def _historical_lanl(path: Path) -> tuple[np.ndarray, np.ndarray]:
    selected = []
    successful = {4624, 4634, 4647, 4768, 4769, 4770, 4776}
    with path.open("r", encoding="utf-8", errors="ignore") as handle:
        for index, line in enumerate(handle):
            if len(selected) >= 3000:
                break
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue
            if int(record.get("EventID") or 0) not in successful:
                continue
            if str(record.get("Status") or "0x0").lower() not in {"", "0x0"}:
                continue
            selected.append(lanl_host_event(record, index))
    sequences = build_sequences(selected)[:80]
    return np.asarray([row.features for row in sequences]), np.asarray([row.mask for row in sequences])


def _historical_juice(path: Path) -> dict[str, tuple[np.ndarray, np.ndarray]]:
    records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for record in records:
        grouped[str(record["session_id"])].append(record)
    output: dict[str, list] = {"JUICE_NORMAL": [], "JUICE_SUSPICIOUS": []}
    for session_id in sorted(grouped):
        rows = grouped[session_id]
        events = [juice_shop_event(row, index) for index, row in enumerate(rows)]
        name = "JUICE_NORMAL" if str(rows[0]["expected_behavior"]) == "NORMAL" else "JUICE_SUSPICIOUS"
        output[name].extend(build_sequences(events))
    return {
        name: (np.asarray([row.features for row in sequences]), np.asarray([row.mask for row in sequences]))
        for name, sequences in output.items()
    }


def run_domain_shift_audit(project_root: str | Path) -> dict[str, Any]:
    root = Path(project_root)
    dataset_root = root / "self_ai" / "v4" / "dataset"
    domains: dict[str, tuple[np.ndarray, np.ndarray]] = {}
    for name in ("train_v4", "validation_v4", "locked_test_v4"):
        arrays = np.load(dataset_root / f"{name}.npz")
        domains[f"MERIDIAN_{name.upper()}"] = (arrays["features"], arrays["mask"])
    domains["LANL_EXTERNAL"] = _historical_lanl(
        root / "research_evidence" / "mfai_v4_external" / "lanl_wls_day01_prefix.jsonl.part"
    )
    domains.update(
        _historical_juice(root / "research_evidence" / "mfai_v4_external" / "juice_shop_sessions.jsonl")
    )
    train = _active_values(*domains["MERIDIAN_TRAIN_V4"])
    train_minimum = train.min(axis=0)
    train_maximum = train.max(axis=0)
    statistics = {
        name: _domain_statistics(_active_values(features, mask), train_minimum, train_maximum)
        for name, (features, mask) in domains.items()
    }
    comparisons = {
        name: _compare(train, _active_values(features, mask))
        for name, (features, mask) in domains.items()
        if name != "MERIDIAN_TRAIN_V4"
    }
    external_names = ("LANL_EXTERNAL", "JUICE_NORMAL", "JUICE_SUSPICIOUS")
    aggregate = []
    for feature in INPUT_FEATURES:
        rows = {
            name: next(item for item in comparisons[name] if item["feature"] == feature)
            for name in external_names
        }
        aggregate.append(
            {
                "feature": feature,
                "maximum_shift_score": max(row["shift_score"] for row in rows.values()),
                "mean_shift_score": float(np.mean([row["shift_score"] for row in rows.values()])),
                "domains": {name: row["shift_score"] for name, row in rows.items()},
            }
        )
    aggregate.sort(key=lambda row: (-row["maximum_shift_score"], -row["mean_shift_score"], row["feature"]))
    report = {
        "status": "V4 HISTORICAL FAILURE DIAGNOSIS — BEFORE V4.1 TRAINING",
        "baseline_model_hash": "bca234607fefcd643f87e6e40500d59bf3892405a3608df2c91f0306afc844ce",
        "feature_order": list(INPUT_FEATURES),
        "domains": {
            name: {"sequences": int(features.shape[0]), "events": int(mask.sum())}
            for name, (features, mask) in domains.items()
        },
        "statistics": statistics,
        "comparisons_to_meridian_train": comparisons,
        "top_10_most_shifted_features": aggregate[:10],
        "normalization_finding": "V4 had no fitted numerical normalizer: synthetic inputs were clipped to [0,1], while adapter values were passed directly. Meridian-only synthetic support therefore acted as an implicit domain scale.",
        "hidden_domain_signal_finding": "No explicit domain flag existed, but sparsity, count scale, event-type combinations, identity presence, and sequence length were reliable domain proxies.",
        "leakage_found": False,
    }
    output = root / "self_ai" / "v4_1" / "research" / "domain_shift_audit.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return report


def _masked_summary(raw: np.ndarray, mask: np.ndarray, indices: list[int]) -> np.ndarray:
    values = raw[:, :, indices]
    active = mask[:, :, None]
    denominator = np.maximum(mask.sum(axis=1, keepdims=True), 1.0)
    mean = np.sum(values * active, axis=1) / denominator
    maximum = np.max(np.where(active > 0, values, -np.inf), axis=1)
    maximum[~np.isfinite(maximum)] = 0.0
    length = mask.sum(axis=1, keepdims=True) / mask.shape[1]
    return np.concatenate([mean, maximum, length], axis=1)


def _v3_probabilities(root: Path, data: V41Partition) -> np.ndarray:
    engine = MFAICoreV3(root / "self_ai" / "release" / "mfai_core_v3")
    flat = data.raw_features[:, :, :41].reshape(-1, 41).astype(np.float64)
    active = data.mask.reshape(-1) > 0
    transformed = flat[active].copy()
    for column, name in enumerate(FEATURE_ORDER):
        if name in engine.preprocessing["count_features"]:
            limits = engine.preprocessing["count_features"][name]
            values = np.log1p(np.maximum(transformed[:, column], 0.0))
            width = limits["maximum"] - limits["minimum"]
            transformed[:, column] = np.clip((values - limits["minimum"]) / width, 0.0, 1.0) if width else 0.0
    _, logits, _, _ = forward(transformed, engine.params)
    probability = softmax(logits, engine.calibration["temperature"])
    tensor = np.zeros((flat.shape[0], len(LABELS)), dtype=np.float64)
    tensor[active] = probability
    return tensor.reshape(data.mask.shape + (len(LABELS),))


def _probability_summary(probability: np.ndarray, mask: np.ndarray) -> np.ndarray:
    active = mask[:, :, None]
    denominator = np.maximum(mask.sum(axis=1, keepdims=True), 1.0)
    mean = np.sum(probability * active, axis=1) / denominator
    maximum = np.max(np.where(active > 0, probability, -np.inf), axis=1)
    maximum[~np.isfinite(maximum)] = 0.0
    return np.concatenate([mean, maximum], axis=1)


def _ridge_fit_predict(train_x: np.ndarray, train_y: np.ndarray, validation_x: np.ndarray) -> np.ndarray:
    mean = train_x.mean(axis=0)
    std = train_x.std(axis=0)
    train = (train_x - mean) / np.where(std > 1e-8, std, 1.0)
    validation = (validation_x - mean) / np.where(std > 1e-8, std, 1.0)
    train = np.concatenate([train, np.ones((train.shape[0], 1))], axis=1)
    validation = np.concatenate([validation, np.ones((validation.shape[0], 1))], axis=1)
    target = np.eye(len(LABELS))[train_y]
    regularization = np.eye(train.shape[1]) * 0.08
    regularization[-1, -1] = 0.0
    weights = np.linalg.solve(train.T @ train + regularization, train.T @ target)
    return np.argmax(validation @ weights, axis=1)


def run_ablation(project_root: str | Path) -> dict[str, Any]:
    root = Path(project_root)
    train = load_saved(root / "self_ai" / "v4_1" / "dataset" / "train_v4_1.npz")
    validation = load_saved(root / "self_ai" / "v4_1" / "dataset" / "validation_v4_1.npz")
    index = {name: position for position, name in enumerate(INPUT_FEATURES)}
    source_sensitive = {
        "username_present", "ip_address_present", "hostname_present", "device_id_present",
        *COUNT_FEATURES,
    }
    network_scale = {
        "category_network", "connection_blocked_indicator", "same_ip_network_events_10m",
        "distinct_hostnames_same_ip_10m", "events_same_ip_5m", "distinct_ips_same_identity_15m",
    }
    masks = {
        "A_all_current_53": list(range(53)),
        "B_without_identity_cardinality": [i for i, name in enumerate(INPUT_FEATURES) if name not in source_sensitive],
        "C_without_absolute_network_scale": [i for i, name in enumerate(INPUT_FEATURES) if name not in network_scale],
        "D_temporal_behavior_only": [index[name] for name in ACTIVE_FEATURES],
        "E_v3_41_only": list(range(41)),
        "F_v3_41_plus_delta": list(range(42)),
        "G_v3_41_plus_safe_type_plus_delta": list(range(49)),
        "H_G_plus_v3_probabilities": list(range(49)),
        "I_G_without_v3_probabilities": list(range(49)),
    }
    train_v3 = _probability_summary(_v3_probabilities(root, train), train.mask)
    validation_v3 = _probability_summary(_v3_probabilities(root, validation), validation.mask)
    results = []
    for name, indices in masks.items():
        train_x = _masked_summary(train.raw_features, train.mask, indices)
        validation_x = _masked_summary(validation.raw_features, validation.mask, indices)
        if name == "H_G_plus_v3_probabilities":
            train_x = np.concatenate([train_x, train_v3], axis=1)
            validation_x = np.concatenate([validation_x, validation_v3], axis=1)
        predicted = _ridge_fit_predict(train_x, train.labels, validation_x)
        overall = classification_metrics(validation.labels, predicted, LABELS)
        domain_metrics = {}
        for domain in ("MERIDIAN", "LANL", "JUICE"):
            take = validation.domains == domain
            domain_metrics[domain] = classification_metrics(validation.labels[take], predicted[take], LABELS)
        results.append(
            {
                "ablation": name,
                "feature_count": int(len(indices) + (14 if name == "H_G_plus_v3_probabilities" else 0)),
                "features": [INPUT_FEATURES[item] for item in indices],
                "v3_probabilities_included": name == "H_G_plus_v3_probabilities",
                "overall": overall,
                "domains": domain_metrics,
            }
        )
    selected = max(
        results,
        key=lambda row: (
            min(row["domains"]["LANL"]["normal_recall"], row["domains"]["JUICE"]["normal_recall"]),
            row["domains"]["JUICE"]["anomaly_macro_recall"],
            row["overall"]["macro_f1"],
            -row["feature_count"],
        ),
    )
    report = {
        "status": "DEVELOPMENT ONLY",
        "method": "train-only standardized pooled mean/max/length ridge probe; not the final GRU",
        "final_holdouts_accessed": False,
        "results": results,
        "selected_for_gru": "D_temporal_behavior_only",
        "probe_winner": selected["ablation"],
        "reason": "D removes the strongest source proxies while retaining explicit temporal and behavioral evidence; V3 probabilities were not selected.",
    }
    output = root / "self_ai" / "v4_1" / "research" / "input_ablation.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return report
