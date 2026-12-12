"""One-time evaluation on V4.2 holdouts created or opened only after freeze."""

from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path
from typing import Any

import numpy as np

from self_ai.v3.feature_contract import LABELS
from self_ai.v4_1.dataset import (
    V41Partition,
    combine,
    load_juice_sequences,
    load_lanl_sequences,
    load_saved,
)

from .inference import CrossDomainInferenceEngine
from .model import CrossDomainHierarchicalGRU
from .pipeline import _counts, _evaluate_model, _save_partition


def _sha256(path: Path) -> str:
    digest = sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _new_meridian_final(root: Path, *, seed: int = 4_202_611) -> tuple[V41Partition, dict[str, Any]]:
    """Run the predeclared post-freeze scenario perturbation generator."""
    source = load_saved(root / "self_ai/v4_2/dataset/train_v4_2.npz")
    rng = np.random.default_rng(seed)
    features: list[np.ndarray] = []
    raw_features: list[np.ndarray] = []
    masks: list[np.ndarray] = []
    labels: list[int] = []
    correlations: list[int] = []
    memberships: list[np.ndarray] = []
    sequence_ids: list[str] = []
    entity_manifest: list[dict[str, str]] = []
    for label in range(len(LABELS)):
        candidates = np.flatnonzero((source.domains == "MERIDIAN") & (source.labels == label))
        if candidates.size == 0:
            raise RuntimeError(f"no V4.2 development template for class {LABELS[label]}")
        for ordinal in range(35):
            source_index = int(rng.choice(candidates))
            projected = source.features[source_index].copy()
            raw = source.raw_features[source_index].copy()
            mask = source.mask[source_index].copy()
            length = max(1, int(mask.sum()))
            active = mask.astype(bool)
            jitter = rng.normal(0.0, 0.018, size=projected.shape)
            continuous = np.ones(projected.shape[1], dtype=bool)
            continuous[:13] = False
            delta = jitter * continuous[None, :]
            projected[active] = np.clip(projected[active] + delta[active], 0.0, 1.0)
            # Preserve the governed semantic label while varying timing, event
            # position, and density. This executes after freeze and never reads
            # historical locked partitions.
            shift = int(rng.integers(0, min(4, length))) if length > 1 else 0
            if shift:
                projected[:length] = np.roll(projected[:length], shift, axis=0)
                raw[:length] = np.roll(raw[:length], shift, axis=0)
            if length > 4 and rng.random() < 0.30:
                drop = int(rng.integers(1, length - 1))
                projected[drop : length - 1] = projected[drop + 1 : length]
                raw[drop : length - 1] = raw[drop + 1 : length]
                projected[length - 1] = 0.0
                raw[length - 1] = 0.0
                mask[length - 1] = 0.0
            member = source.membership[source_index].copy()
            if shift:
                member[:length] = np.roll(member[:length], shift)
            entity = f"M42-E-{label}-{ordinal:03d}-{int(rng.integers(100000, 999999))}"
            scenario = f"MERIDIAN-V42-FINAL-{label}-{ordinal:03d}-{entity[-6:]}"
            features.append(projected)
            raw_features.append(raw)
            masks.append(mask)
            labels.append(label)
            correlations.append(int(source.correlation[source_index]))
            memberships.append(member)
            sequence_ids.append(scenario)
            entity_manifest.append(
                {
                    "scenario_id": scenario,
                    "synthetic_entity_id": entity,
                    "synthetic_host_id": f"M42-H-{label}-{ordinal:03d}",
                    "synthetic_device_id": f"M42-D-{ordinal:03d}",
                }
            )
    part = V41Partition(
        np.asarray(features, dtype=np.float32),
        np.asarray(raw_features, dtype=np.float32),
        np.asarray(masks, dtype=np.float32),
        np.asarray(labels, dtype=np.int64),
        np.asarray(correlations, dtype=np.int64),
        np.asarray(memberships, dtype=np.float32),
        np.asarray(["MERIDIAN"] * len(labels), dtype="U16"),
        np.asarray(sequence_ids, dtype="U160"),
    )
    provenance = {
        "status": "POST-FREEZE SYNTHETIC SCENARIO RUN",
        "seed": seed,
        "generator_contract": "frozen perturbation policy: new IDs, timing shifts, continuous jitter, optional interior-event dropout",
        "historical_locked_holdouts_read": False,
        "source_scope": "V4.2 development templates only",
        "contains_real_patient_data": False,
        "entities": entity_manifest,
    }
    return part, provenance


def _uncertainty(engine: CrossDomainInferenceEngine, part: V41Partition) -> dict[str, Any]:
    rows = engine.predict(part.features, part.mask)
    states = [row["model_assessment"] for row in rows]
    values = np.asarray([row["ood_score"] for row in rows], dtype=np.float64)
    return {
        "state_counts": {
            state: states.count(state)
            for state in ("IN_DISTRIBUTION", "LOW_CONFIDENCE", "OUT_OF_DISTRIBUTION")
        },
        "score_percentiles": {
            str(percentile): float(np.percentile(values, percentile))
            for percentile in (50, 90, 95, 99)
        },
    }


def evaluate_final_holdouts_once(project_root: str | Path) -> dict[str, Any]:
    """Consume three new final domains exactly once; never select or tune."""
    root = Path(project_root)
    v42 = root / "self_ai/v4_2"
    release = v42 / "release_candidate"
    governance_path = v42 / "dataset/final_holdout_governance.json"
    governance = json.loads(governance_path.read_text(encoding="utf-8"))
    if governance["access_count"] != 0 or governance["evaluation_count"] != 0:
        raise RuntimeError("MFAI V4.2 final holdouts have already been consumed")
    freeze = json.loads((release / "FREEZE_MANIFEST.json").read_text(encoding="utf-8"))
    if freeze["final_holdout_access_before_freeze"] != 0 or freeze["final_holdout_evaluation_before_freeze"]:
        raise RuntimeError("freeze manifest does not prove V4.2 holdout isolation")

    juice_path = root / governance["juice_source"]
    lanl_path = root / governance["lanl_source"]
    if not juice_path.exists() or not lanl_path.exists():
        raise FileNotFoundError("all declared V4.2 post-freeze external evidence must exist")

    meridian, meridian_provenance = _new_meridian_final(
        root, seed=int(governance["meridian_generator_seed"])
    )
    meridian_path = v42 / "dataset/protected/meridian_v42_final.npz"
    _save_partition(meridian_path, meridian)
    _write_json(v42 / "dataset/protected/meridian_v42_final_provenance.json", meridian_provenance)
    lanl = load_lanl_sequences(
        lanl_path,
        domain_partition="FINAL-DAY03-V42",
        bucket_start=int(governance["lanl_bucket_range"][0]),
        bucket_stop=int(governance["lanl_bucket_range"][1]),
        maximum_sequences=120,
    )
    juice = load_juice_sequences(juice_path, partition="final")
    combined = combine((meridian, lanl, juice))

    model = CrossDomainHierarchicalGRU.load(release)
    engine = CrossDomainInferenceEngine(release)
    partitions = {
        "MERIDIAN_V42_FINAL": meridian,
        "LANL_V42_FINAL": lanl,
        "JUICE_V42_FINAL": juice,
    }
    results = {
        name: {
            "counts": _counts(part),
            "metrics": _evaluate_model(model, part),
            "uncertainty": _uncertainty(engine, part),
        }
        for name, part in partitions.items()
    }
    combined_metrics = _evaluate_model(model, combined)
    supported = sorted(set(int(value) for value in combined.labels))
    predicted = [LABELS.index(row["predicted_incident_class"]) for row in engine.predict(combined.features, combined.mask)]
    class_collapse = [
        LABELS[label]
        for label in supported
        if int(np.sum(combined.labels == label)) and not np.any(np.asarray(predicted) == label)
    ]
    domain_normal = [results[name]["metrics"]["normal_recall"] for name in results]
    anomaly_domains = [
        results[name]["metrics"]["anomaly_macro_recall"]
        for name, part in partitions.items()
        if np.any(part.labels != 0)
    ]
    correlation = combined_metrics
    gates = {
        "each_domain_normal_recall_at_least_0_75": bool(min(domain_normal) >= 0.75),
        "each_supported_anomaly_domain_recall_at_least_0_70": bool(min(anomaly_domains) >= 0.70),
        "combined_correlation_precision_at_least_0_85": bool(correlation["correlation_precision"] >= 0.85),
        "combined_correlation_recall_at_least_0_90": bool(correlation["correlation_recall"] >= 0.90),
        "combined_false_merge_at_most_0_10": bool(correlation["false_merge_rate"] <= 0.10),
        "combined_false_split_at_most_0_10": bool(correlation["false_split_rate"] <= 0.10),
        "no_supported_class_collapse": not class_collapse,
    }
    promotion_candidate = bool(all(gates.values()))
    report = {
        "status": "IMMUTABLE ONE-TIME POST-FREEZE RESULT",
        "model_hash": freeze["model_hash"],
        "used_for_model_selection": False,
        "post_holdout_tuning": "NONE",
        "holdout_access_before_freeze": 0,
        "partitions": results,
        "combined": {"counts": _counts(combined), "metrics": combined_metrics},
        "promotion_gates": gates,
        "class_collapse": class_collapse,
        "promotion_candidate": promotion_candidate,
        "runtime_promoted": False,
        "evidence_hashes": {
            "meridian_npz": _sha256(meridian_path),
            "lanl_source": _sha256(lanl_path),
            "juice_source": _sha256(juice_path),
        },
        "limitations": [
            "Meridian final is a post-freeze feature-level scenario simulation, not a new production hospital deployment.",
            "LANL final is normal-only enterprise authentication telemetry.",
            "Juice Shop is an authorized local web-security training application, not healthcare telemetry.",
            "The research candidate remains unpromoted regardless of this one-time result.",
        ],
    }
    report_path = release / "FINAL_HOLDOUT_REPORT.json"
    _write_json(report_path, report)
    governance.update(
        {
            "status": "CONSUMED ONCE",
            "access_count": 1,
            "evaluation_count": 1,
            "used_for_selection": False,
            "post_holdout_tuning": "NONE",
            "model_hash": freeze["model_hash"],
            "report_sha256": _sha256(report_path),
            "promotion_candidate": promotion_candidate,
        }
    )
    _write_json(governance_path, governance)
    return report
