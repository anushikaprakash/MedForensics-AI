"""One-time post-freeze internal and external evaluation for MFAI-Core v4.1."""

from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path
from typing import Any

import numpy as np

from .dataset import V41Partition, combine, load_final_external
from .inference import DomainGeneralizedInferenceEngine
from .models import DomainGeneralizedGRU
from .training import evaluate


def _sha256(path: Path) -> str:
    digest = sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _internal_locked(root: Path) -> V41Partition:
    public = np.load(root / "self_ai" / "v4_1" / "dataset" / "internal_locked_v4_1.npz")
    truth = np.load(root / "self_ai" / "v4_1" / "dataset" / "protected" / "internal_locked_v4_1_truth.npz")
    return V41Partition(
        public["features"], public["raw_features"], public["mask"],
        truth["labels"], truth["correlation"], truth["membership"],
        public["domains"], public["sequence_ids"],
    )


def _evaluate_partition(model: DomainGeneralizedGRU, metadata: dict[str, Any], data: V41Partition) -> dict[str, Any]:
    return evaluate(
        model,
        data,
        temperature=metadata["temperature"],
        normal_threshold=metadata["normal_threshold"],
        correlation_threshold=metadata["correlation_threshold"],
        membership_threshold=metadata["membership_threshold"],
    )


def _uncertainty(engine: DomainGeneralizedInferenceEngine, data: V41Partition) -> dict[str, Any]:
    predictions = engine.predict(data.features, data.mask)
    states = [row["model_assessment"] for row in predictions]
    scores = np.asarray([row["ood_score"] for row in predictions], dtype=np.float64)
    return {
        "state_counts": {name: states.count(name) for name in ("IN_DISTRIBUTION", "LOW_CONFIDENCE", "OUT_OF_DISTRIBUTION")},
        "score_percentiles": {str(key): float(np.percentile(scores, key)) for key in (50, 90, 95, 99)},
    }


def evaluate_final_holdouts_once(project_root: str | Path) -> dict[str, Any]:
    """Consume sealed holdouts once; never perform selection or tuning here."""
    root = Path(project_root)
    v41 = root / "self_ai" / "v4_1"
    release = v41 / "release_candidate"
    governance_path = v41 / "dataset" / "final_holdout_governance.json"
    governance = json.loads(governance_path.read_text(encoding="utf-8"))
    if governance["access_count"] != 0 or governance["evaluation_count"] != 0:
        raise RuntimeError("MFAI V4.1 final holdouts have already been consumed")
    freeze = json.loads((release / "FREEZE_MANIFEST.json").read_text(encoding="utf-8"))
    if freeze["final_holdout_access_before_freeze"] != 0 or freeze["final_holdout_evaluation_before_freeze"]:
        raise RuntimeError("freeze manifest does not prove pre-holdout isolation")

    model, metadata = DomainGeneralizedGRU.load(release)
    engine = DomainGeneralizedInferenceEngine(release)
    internal = _internal_locked(root)
    lanl, juice = load_final_external(root)
    external = combine((lanl, juice))
    internal_metrics = _evaluate_partition(model, metadata, internal)
    lanl_metrics = _evaluate_partition(model, metadata, lanl)
    juice_metrics = _evaluate_partition(model, metadata, juice)
    external_metrics = _evaluate_partition(model, metadata, external)
    juice_attack = juice.labels != 0
    juice_predictions = engine.predict(juice.features, juice.mask)
    attack_recall = float(np.mean([
        juice_predictions[index]["predicted_incident_class"] != "NORMAL"
        for index in np.flatnonzero(juice_attack)
    ])) if np.any(juice_attack) else None
    report = {
        "status": "IMMUTABLE ONE-TIME POST-FREEZE RESULT",
        "model_hash": freeze["model_hash"],
        "used_for_model_selection": False,
        "post_holdout_tuning": "NONE",
        "holdout_access_before_freeze": 0,
        "partitions": {
            "MERIDIAN_INTERNAL_LOCKED": {"metrics": internal_metrics, "uncertainty": _uncertainty(engine, internal)},
            "LANL_EXT_FINAL_HOLDOUT": {"metrics": lanl_metrics, "uncertainty": _uncertainty(engine, lanl)},
            "JUICE_EXT_FINAL_HOLDOUT": {
                "metrics": juice_metrics,
                "supported_attack_recall": attack_recall,
                "uncertainty": _uncertainty(engine, juice),
            },
        },
        "external_combined": {"metrics": external_metrics, "uncertainty": _uncertainty(engine, external)},
        "controlled_ood_validation": metadata["validation_metrics"]["ood"],
        "limitations": [
            "LANL final contains enterprise-normal authentication telemetry, not labelled attacks.",
            "Juice Shop is an authorized local web-security training domain, not healthcare telemetry.",
            "No third fully unseen external dataset was added in this bounded pass.",
        ],
    }
    report_path = release / "FINAL_EXTERNAL_HOLDOUT_REPORT.json"
    _write_json(report_path, report)
    governance.update(
        {
            "status": "CONSUMED ONCE",
            "access_count": 1,
            "evaluation_count": 1,
            "used_for_selection": False,
            "model_hash": freeze["model_hash"],
            "report_sha256": _sha256(report_path),
            "post_holdout_tuning": "NONE",
        }
    )
    _write_json(governance_path, governance)
    return report
