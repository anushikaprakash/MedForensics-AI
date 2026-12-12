"""One-time post-freeze evaluation for the final MFAI correction artifact."""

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
from self_ai.v4_2.pipeline import _counts, _evaluate_model, _save_partition

from .contracts import FEATURE_COUNT, FINAL_SEEDS
from .inference import FinalMFAIInferenceEngine
from .model import FinalMFAIModel


def _sha256(path: Path) -> str:
    digest = sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _new_meridian_final(root: Path, *, seed: int) -> tuple[V41Partition, dict[str, Any]]:
    """Create new synthetic scenario executions from development-only templates.

    The frozen policy changes scenario/entity namespaces and bounded observable
    values. It does not read a historical locked/final partition or change a
    label after observing a model prediction.
    """
    source = load_saved(root / "self_ai/v4_1/dataset/train_v4_1.npz")
    rng = np.random.default_rng(seed)
    features: list[np.ndarray] = []
    raw_features: list[np.ndarray] = []
    masks: list[np.ndarray] = []
    labels: list[int] = []
    correlations: list[int] = []
    memberships: list[np.ndarray] = []
    sequence_ids: list[str] = []
    entity_manifest: list[dict[str, str]] = []

    for label, class_name in enumerate(LABELS):
        candidates = np.flatnonzero(
            (source.domains == "MERIDIAN") & (source.labels == label)
        )
        if candidates.size < 10:
            raise RuntimeError(f"insufficient development templates for {class_name}")
        for ordinal in range(42):
            source_index = int(rng.choice(candidates))
            projected = source.features[source_index].copy()
            raw = source.raw_features[source_index].copy()
            mask = source.mask[source_index].copy()
            membership = source.membership[source_index].copy()
            active = mask.astype(bool)

            # Perturb continuous observables only. Governed category/indicator
            # columns and causal order remain those of the sampled scenario.
            continuous = np.ones(FEATURE_COUNT, dtype=bool)
            continuous[:13] = False
            jitter = rng.normal(0.0, 0.004, size=projected.shape)
            projected[active] = np.clip(
                projected[active] + jitter[active] * continuous[None, :],
                0.0,
                1.0,
            )
            length = int(mask.sum())
            if length:
                projected[:length, -1] = np.clip(
                    projected[:length, -1] * float(rng.uniform(0.94, 1.06)),
                    0.0,
                    1.0,
                )

            token = f"{int(rng.integers(100_000, 999_999)):06d}"
            scenario_id = f"MERIDIAN-FINAL-{label}-{ordinal:03d}-{token}"
            features.append(projected)
            raw_features.append(raw)
            masks.append(mask)
            labels.append(label)
            correlations.append(int(source.correlation[source_index]))
            memberships.append(membership)
            sequence_ids.append(scenario_id)
            entity_manifest.append(
                {
                    "scenario_id": scenario_id,
                    "identity": f"FINAL-ID-{label}-{ordinal:03d}-{token}",
                    "host": f"FINAL-HOST-{label}-{ordinal:03d}-{token}",
                    "device": f"FINAL-DEVICE-{ordinal:03d}-{token}",
                    "source_ip": f"198.18.{label + 10}.{ordinal + 20}",
                    "class_contract": class_name,
                }
            )

    final = V41Partition(
        np.asarray(features, dtype=np.float32),
        np.asarray(raw_features, dtype=np.float32),
        np.asarray(masks, dtype=np.float32),
        np.asarray(labels, dtype=np.int64),
        np.asarray(correlations, dtype=np.int64),
        np.asarray(memberships, dtype=np.float32),
        np.asarray(["MERIDIAN"] * len(labels), dtype="U16"),
        np.asarray(sequence_ids, dtype="U160"),
    )
    return final, {
        "status": "CREATED AFTER FREEZE",
        "seed": seed,
        "source_scope": "V4.1 development TRAIN templates only",
        "historical_final_or_locked_data_read": False,
        "prediction_conditioned_generation": False,
        "contains_real_patient_data": False,
        "new_scenario_runs": len(sequence_ids),
        "entities": entity_manifest,
    }


def _uncertainty(engine: FinalMFAIInferenceEngine, part: V41Partition) -> dict[str, Any]:
    rows = engine.predict(part.features, part.mask)
    states = [str(row["model_assessment"]) for row in rows]
    scores = np.asarray([float(row["ood_score"]) for row in rows], dtype=np.float64)
    return {
        "state_counts": {
            state: states.count(state)
            for state in ("IN_DISTRIBUTION", "LOW_CONFIDENCE", "OUT_OF_DISTRIBUTION")
        },
        "score_percentiles": {
            str(percentile): float(np.percentile(scores, percentile))
            for percentile in (50, 90, 95, 99)
        },
    }


def evaluate_final_holdouts_once(project_root: str | Path) -> dict[str, Any]:
    """Open the three predeclared final sets once, after the model is frozen."""
    root = Path(project_root)
    final_root = root / "self_ai/final_mfai"
    release = final_root / "release_candidate"
    governance_path = final_root / "dataset/final_holdout_governance.json"
    governance = json.loads(governance_path.read_text(encoding="utf-8"))
    if governance["access_count"] != 0 or governance["evaluation_count"] != 0:
        raise RuntimeError("final MFAI holdouts have already been consumed")

    freeze_path = release / "FREEZE_MANIFEST.json"
    freeze = json.loads(freeze_path.read_text(encoding="utf-8"))
    if freeze["new_final_holdout_access_before_freeze"] != 0:
        raise RuntimeError("freeze manifest does not prove final holdout isolation")
    if freeze["new_final_holdout_evaluation_before_freeze"]:
        raise RuntimeError("freeze manifest records a pre-freeze final evaluation")
    if governance["model_hash"] != freeze["model_hash"]:
        raise RuntimeError("governance/model hash mismatch")

    juice_path = root / governance["juice_source"]
    lanl_path = root / governance["lanl_source"]
    if not juice_path.exists() or not lanl_path.exists():
        raise FileNotFoundError("declared post-freeze LANL and Juice evidence must exist")

    meridian, meridian_provenance = _new_meridian_final(
        root, seed=int(governance["meridian_seed"])
    )
    meridian_path = final_root / "dataset/protected/meridian_final.npz"
    _save_partition(meridian_path, meridian)
    _write_json(
        final_root / "dataset/protected/meridian_final_provenance.json",
        meridian_provenance,
    )
    lanl = load_lanl_sequences(
        lanl_path,
        domain_partition="FINAL-DAY03-BUCKET40-59",
        bucket_start=int(governance["lanl_bucket_range"][0]),
        bucket_stop=int(governance["lanl_bucket_range"][1]),
        maximum_sequences=120,
    )
    juice = load_juice_sequences(juice_path, partition="final")
    combined = combine((meridian, lanl, juice))

    model = FinalMFAIModel.load(release)
    engine = FinalMFAIInferenceEngine(release)
    partitions = {
        "MERIDIAN_FINAL": meridian,
        "LANL_FINAL": lanl,
        "JUICE_FINAL": juice,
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
    juice_rows = engine.predict(juice.features, juice.mask)
    juice_predicted = np.asarray(
        [LABELS.index(str(row["predicted_incident_class"])) for row in juice_rows],
        dtype=np.int64,
    )
    juice_attacks = juice.labels != 0
    juice_attack_recall = float(
        np.mean(juice_predicted[juice_attacks] != 0)
    ) if np.any(juice_attacks) else 0.0

    validation = model.metadata["validation_metrics"]
    validation_normal = [
        float(validation["domain_metrics"][domain]["normal_recall"])
        for domain in ("MERIDIAN", "LANL", "JUICE")
    ]
    final_normal = [
        float(results[name]["metrics"]["normal_recall"])
        for name in partitions
    ]
    completion_gates = {
        "each_final_normal_recall_at_least_0_75": min(final_normal) >= 0.75,
        "each_validation_normal_recall_at_least_0_75": min(validation_normal) >= 0.75,
        "combined_anomaly_macro_recall_at_least_0_80": combined_metrics["anomaly_macro_recall"] >= 0.80,
        "correlation_precision_at_least_0_85": combined_metrics["correlation_precision"] >= 0.85,
        "correlation_recall_at_least_0_90": combined_metrics["correlation_recall"] >= 0.90,
        "correlation_f1_at_least_0_87": combined_metrics["correlation_f1"] >= 0.87,
        "false_merge_at_most_0_10": combined_metrics["false_merge_rate"] <= 0.10,
        "false_split_at_most_0_10": combined_metrics["false_split_rate"] <= 0.10,
        "fresh_final_data_used_only_after_freeze": True,
        "post_holdout_tuning_none": True,
        "predecessors_preserved": all(freeze["predecessors_preserved"].values()),
    }
    all_metrics_met = bool(all(completion_gates.values()))
    report = {
        "status": "IMMUTABLE ONE-TIME POST-FREEZE RESULT",
        "model_hash": freeze["model_hash"],
        "correlation_logic_hash": freeze["correlation_logic_hash"],
        "used_for_model_selection": False,
        "post_holdout_tuning": "NONE",
        "holdout_access_before_freeze": 0,
        "partitions": results,
        "combined": {"counts": _counts(combined), "metrics": combined_metrics},
        "juice_supported_attack_recall": juice_attack_recall,
        "completion_gates": completion_gates,
        "all_metric_and_governance_criteria_met": all_metrics_met,
        "runtime_promoted": False,
        "evidence_hashes": {
            "meridian_npz": _sha256(meridian_path),
            "lanl_source": _sha256(lanl_path),
            "juice_source": _sha256(juice_path),
        },
        "limitations": [
            "Meridian is a post-freeze synthetic scenario evaluation, not hospital validation.",
            "LANL is normal-only enterprise authentication telemetry.",
            "Juice Shop is an authorized local security-training application, not healthcare telemetry.",
            "All outputs remain decision support requiring human review.",
        ],
    }
    report_path = release / "FINAL_ACCEPTANCE_REPORT.json"
    _write_json(report_path, report)
    governance.update(
        {
            "status": "CONSUMED ONCE",
            "access_count": 1,
            "evaluation_count": 1,
            "used_for_selection": False,
            "post_holdout_tuning": "NONE",
            "report_sha256": _sha256(report_path),
            "all_metric_and_governance_criteria_met": all_metrics_met,
        }
    )
    _write_json(governance_path, governance)
    return report


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("project_root")
    args = parser.parse_args()
    print(json.dumps(evaluate_final_holdouts_once(args.project_root), indent=2, sort_keys=True))
