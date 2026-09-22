"""Single-use LOCKED_TEST evaluator. Never import this module from training."""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
from typing import Any

import numpy as np

from self_ai.src.baselines.metrics import classification_metrics
from self_ai.v3.calibration import ece
from self_ai.v3.feature_contract import LABELS, build_feature_records
from self_ai.v3.inference import MFAICoreV3


V3 = Path(__file__).resolve().parent
DATASET = V3 / "release_candidate"
PHASE5 = V3 / "phase5"
RELEASE = V3.parent / "release" / "mfai_core_v3"
LEDGER = PHASE5 / "locked_test_ledger.json"
FREEZE = PHASE5 / "FINAL_CANDIDATE_FREEZE.json"
REPORT = PHASE5 / "LOCKED_TEST_FINAL_REPORT.json"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def atomic_json(path: Path, value: Any) -> None:
    temp = path.with_suffix(path.suffix + ".tmp"); temp.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8"); os.replace(temp, path)


def jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def preflight() -> dict[str, Any]:
    freeze = read_json(FREEZE); ledger = read_json(LEDGER); manifest = read_json(RELEASE / "MODEL_BUNDLE_MANIFEST.json")
    failures = []
    if not all(freeze["frozen"].values()): failures.append("freeze flags")
    if ledger.get("access_count") != 0 or ledger.get("evaluation_count") != 0 or ledger.get("evaluation_performed"): failures.append("ledger not pristine")
    if REPORT.exists(): failures.append("locked report already exists")
    for name, expected in freeze["files"].items():
        path = RELEASE / name
        if not path.is_file() or sha(path) != expected: failures.append(f"release hash: {name}")
    for name, expected in freeze.get("runtime_source_hashes", {}).items():
        if sha(V3 / name) != expected: failures.append(f"runtime source hash: {name}")
    if sha(Path(__file__)) != freeze["evaluator_source_sha256"]: failures.append("evaluator hash")
    if manifest["model_identity_sha256"] != ledger["candidate_hash"]: failures.append("candidate hash")
    dataset_manifest = DATASET / "manifests" / "dataset_manifest_v3.json"
    if sha(dataset_manifest) != freeze["dataset_manifest_sha256"]: failures.append("dataset manifest hash")
    metadata = read_json(dataset_manifest); expected = metadata["partition_hashes"]["locked_test"]
    feature_path = DATASET / "dataset" / "locked_test" / "features_v3.jsonl"; label_path = DATASET / "manifests" / "protected" / "locked_test_labels_v3.jsonl"
    if sha(feature_path) != expected["features"] or sha(label_path) != expected["protected_labels"]: failures.append("locked partition file hash")
    return {"passed": not failures, "failures": failures, "candidate": manifest["model_identity_sha256"], "expected_rows": metadata["partition_counts"]["locked_test"]}


def evaluate_once() -> dict[str, Any]:
    check = preflight()
    if not check["passed"]: raise PermissionError(f"LOCKED_TEST preflight failed: {check['failures']}")
    ledger = read_json(LEDGER); timestamp = datetime.now(timezone.utc).isoformat()
    ledger.update({"status": "EVALUATION_IN_PROGRESS_ACCESS_CONSUMED", "access_count": 1, "evaluation_count": 1})
    ledger["history"].append({"event": "single_evaluation_authorized", "timestamp": timestamp, "candidate_hash": ledger["candidate_hash"], "evaluation_protocol_hash": ledger["evaluation_protocol_hash"]})
    atomic_json(LEDGER, ledger)  # Access is consumed before any row is opened; failures cannot be retried.
    feature_path = DATASET / "dataset" / "locked_test" / "features_v3.jsonl"; label_path = DATASET / "manifests" / "protected" / "locked_test_labels_v3.jsonl"
    rows = jsonl(feature_path); labels = jsonl(label_path)
    if len(rows) != check["expected_rows"] or len(labels) != len(rows): raise ValueError("locked row count mismatch after access was consumed")
    if any(a["sample_id"] != b["sample_id"] for a, b in zip(rows, labels)): raise ValueError("locked row ordering mismatch after access was consumed")
    records = build_feature_records(rows, [item["group_key"] for item in labels]); y = np.asarray([int(item["label_id"]) for item in labels], dtype=np.int64)
    engine = MFAICoreV3(RELEASE); predictions = engine.predict_feature_records(records)
    probabilities = np.asarray([[result["class_scores"][name] for name in LABELS] for result in predictions]); predicted = probabilities.argmax(axis=1)
    score = classification_metrics(y, predicted, LABELS); matrix = np.asarray(score["confusion_matrix"]); support = int(matrix[0].sum())
    score["balanced_accuracy"] = score["macro_recall"]; score["normal_false_positive_rate"] = (support - int(matrix[0, 0])) / support
    confidence = probabilities.max(axis=1); threshold = float(predictions[0]["confidence_threshold"])
    report = {"status": "IMMUTABLE ONE-TIME RESULT", "dataset_version": "3.0.0", "partition": "LOCKED_TEST", "evaluated_at": timestamp, "sample_count": len(y), "candidate_hash": ledger["candidate_hash"], "evaluation_protocol_hash": ledger["evaluation_protocol_hash"], "metrics": score, "calibration": {"ece": ece(probabilities, y)}, "confidence_distribution": {"minimum": float(confidence.min()), "median": float(np.median(confidence)), "mean": float(confidence.mean()), "maximum": float(confidence.max()), "high_confidence_count": int((confidence >= threshold).sum()), "low_confidence_count": int((confidence < threshold).sum()), "threshold": threshold}, "used_for_further_model_selection": False, "post_test_tuning": "NONE"}
    atomic_json(REPORT, report); report_hash = sha(REPORT)
    ledger = read_json(LEDGER); ledger.update({"status": "EVALUATED_AND_PERMANENTLY_LOCKED", "evaluation_performed": True, "report": str(REPORT.relative_to(V3.parent)), "report_sha256": report_hash, "completed_at": datetime.now(timezone.utc).isoformat(), "used_for_model_selection": False, "post_test_tuning": "NONE"})
    ledger["history"].append({"event": "evaluation_completed_and_locked", "timestamp": ledger["completed_at"], "report_sha256": report_hash})
    atomic_json(LEDGER, ledger)
    return {"report": str(REPORT), "report_sha256": report_hash, "access_count": 1, "evaluation_count": 1, "metrics": score}


if __name__ == "__main__":
    print(json.dumps(evaluate_once(), sort_keys=True))
