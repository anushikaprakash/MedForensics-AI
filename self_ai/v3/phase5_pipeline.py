"""Phase 5 development pipeline. This module cannot open LOCKED_TEST."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import shutil
from typing import Any

import numpy as np

from self_ai.v3.calibration import choose_threshold, fit as fit_calibration, softmax
from self_ai.v3.feature_contract import FEATURE_ORDER, LABELS, build_feature_records, contract, write_contract
from self_ai.v3.loaders import load_development_partition, locked_test_status
from self_ai.v3.preprocessing import fit as fit_preprocessing, save as save_preprocessing, transform
from self_ai.v3.training import CANDIDATES, forward, metrics, save_candidate, select, train


ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "phase5"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True); path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def development_split(name: str) -> tuple[list[dict], np.ndarray]:
    rows, protected = load_development_partition(name)
    # group_key is used solely as case boundary; target values never enter extraction.
    features = build_feature_records(rows, [item["group_key"] for item in protected])
    targets = np.asarray([int(item["label_id"]) for item in protected], dtype=np.int64)
    return features, targets


def run(output: Path = OUTPUT) -> dict[str, Any]:
    governance = locked_test_status()
    if governance.get("access_count") != 0 or governance.get("evaluation_performed") is not False:
        raise PermissionError("Phase 5 development requires pristine LOCKED_TEST governance")
    if output.exists(): shutil.rmtree(output)
    (output / "candidates").mkdir(parents=True)
    write_contract(output / "contracts" / "feature_contract_v3.json")
    train_records, y_train = development_split("train")
    validation_records, y_validation = development_split("validation")
    robustness_records, y_robustness = development_split("robustness")
    state = fit_preprocessing(train_records); save_preprocessing(output / "contracts" / "preprocessing_v3.json", state)
    write_json(output / "contracts" / "label_map_v3.json", {"version": "3.0.0", "labels": [{"id": i, "name": name} for i, name in enumerate(LABELS)]})
    X_train = transform(train_records, state); X_validation = transform(validation_records, state); X_robustness = transform(robustness_records, state)
    results = []; robustness_results = {}
    for candidate in CANDIDATES:
        result = train(candidate, X_train, y_train, X_validation, y_validation)
        robustness_p, _, _, _ = forward(X_robustness, result["parameters"]); robustness_score = metrics(y_robustness, robustness_p)
        robustness_results[candidate.candidate_id] = robustness_score
        save_candidate(output / "candidates" / candidate.candidate_id, result, robustness_score); results.append(result)
    selected = select(results); selected_id = selected["candidate"].candidate_id
    repeat = train(selected["candidate"], X_train, y_train, X_validation, y_validation)
    reproducible = selected["history"] == repeat["history"] and all(np.array_equal(a, b) for first, second in zip(selected["parameters"], repeat["parameters"]) for a, b in zip(first, second))
    calibration = fit_calibration(selected["validation_logits"], y_validation); calibrated = softmax(selected["validation_logits"], calibration["temperature"])
    threshold = choose_threshold(calibrated, y_validation)
    write_json(output / "contracts" / "calibration_v3.json", calibration); write_json(output / "contracts" / "confidence_policy_v3.json", threshold)
    comparison = []
    for result in results:
        candidate = result["candidate"]
        comparison.append({"candidate_id": candidate.candidate_id, "hidden": list(candidate.hidden), "weighted": candidate.weighted, "seed": candidate.seed, "epochs": result["epochs"], "best_epoch": result["best_epoch"], "validation": result["metrics"], "robustness_diagnostic": robustness_results[candidate.candidate_id]})
    write_json(output / "candidate_comparison.json", comparison)
    selected_dir = output / "candidates" / selected_id
    selection = {"status": "SELECTED ON VALIDATION; LOCKED_TEST UNOPENED", "candidate_id": selected_id, "selection_order": ["validation macro F1", "validation minority mean recall", "lower validation normal false-positive rate", "validation weighted F1", "lower validation loss", "simpler model"], "robustness_use": "diagnostic only; not a selection or calibration input", "exact_repeat_reproducible": reproducible, "feature_count": len(FEATURE_ORDER), "architecture": json.loads((selected_dir / "architecture.json").read_text(encoding="utf-8"))["architecture"], "locked_test_access_count": 0, "locked_test_evaluation_count": 0}
    write_json(output / "selected_configuration.json", selection)
    summary = {"dataset_version": "3.0.0", "training_count": len(y_train), "validation_count": len(y_validation), "robustness_count": len(y_robustness), "feature_count": len(FEATURE_ORDER), "candidate_count": len(results), "selected_candidate": selected_id, "exact_repeat_reproducible": reproducible, "validation_metrics": selected["metrics"], "robustness_metrics": robustness_results[selected_id], "calibration": calibration, "confidence_policy": threshold, "locked_test_access_count": 0, "locked_test_evaluation_count": 0}
    write_json(output / "phase5_development_manifest.json", summary)
    return summary


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True))

