"""Build and verify the frozen MFAI-Core v3 model bundle."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import shutil
import argparse
from typing import Any


V3 = Path(__file__).resolve().parent
PHASE5 = V3 / "phase5"
RELEASE = V3.parent / "release" / "mfai_core_v3"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True); path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def build() -> dict[str, Any]:
    selection = json.loads((PHASE5 / "selected_configuration.json").read_text(encoding="utf-8")); candidate = selection["candidate_id"]
    if selection.get("locked_test_access_count") != 0: raise PermissionError("release must be built before locked evaluation")
    ledger_path = PHASE5 / "locked_test_ledger.json"
    report_path = PHASE5 / "LOCKED_TEST_FINAL_REPORT.json"
    if report_path.exists():
        raise PermissionError("release rebuild refused after the immutable LOCKED_TEST report exists")
    if ledger_path.exists():
        ledger = json.loads(ledger_path.read_text(encoding="utf-8"))
        if ledger.get("access_count") != 0 or ledger.get("evaluation_count") != 0 or ledger.get("evaluation_performed"):
            raise PermissionError("release rebuild refused after LOCKED_TEST access was consumed")
    source = PHASE5 / "candidates" / candidate
    if RELEASE.exists(): shutil.rmtree(RELEASE)
    RELEASE.mkdir(parents=True)
    mapping = {
        source / "weights.json": "weights.json", source / "architecture.json": "architecture.json",
        source / "training_config.json": "training_config.json", source / "validation_metrics.json": "validation_metrics.json",
        source / "robustness_metrics.json": "robustness_metrics.json", PHASE5 / "contracts" / "feature_contract_v3.json": "feature_contract_v3.json",
        PHASE5 / "contracts" / "preprocessing_v3.json": "preprocessing_v3.json", PHASE5 / "contracts" / "label_map_v3.json": "label_map_v3.json",
        PHASE5 / "contracts" / "calibration_v3.json": "calibration_v3.json", PHASE5 / "contracts" / "confidence_policy_v3.json": "confidence_policy_v3.json",
        PHASE5 / "candidate_comparison.json": "candidate_comparison.json", PHASE5 / "selected_configuration.json": "selected_configuration.json",
    }
    for old, name in mapping.items(): shutil.copy2(old, RELEASE / name)
    model_card = """# MFAI-Core v3 Model Card\n\nMFAI-Core v3 is a seven-class, from-scratch NumPy neural classifier for research-grade healthcare forensic triage. It is an investigator-support tool, not autonomous clinical, legal, or disciplinary decision software.\n\nTraining used Dataset v3.0.0 TRAIN only. VALIDATION selected/calibrated the model. ROBUSTNESS was diagnostic. LOCKED_TEST was not accessed when this model state was frozen. Inputs are 41 causal/runtime-computable numeric features. Outputs are calibrated class scores, a predicted class, a validation-derived confidence flag, and local sensitivity explanations. Known limitations include synthetic-data domain shift and elevated false positives on ambiguous normal activity. Human review is mandatory.\n"""
    (RELEASE / "MODEL_CARD.md").write_text(model_card, encoding="utf-8")
    protocol = {"version": "3.0.0", "status": "FROZEN BEFORE LOCKED_TEST", "candidate": candidate, "metrics": ["accuracy", "macro_precision", "macro_recall", "macro_f1", "weighted_f1", "balanced_accuracy", "per_class_precision_recall_f1_support", "confusion_matrix", "normal_false_positive_rate", "ece", "confidence_distribution"], "post_test_tuning": "NONE", "evaluation_count_limit": 1}
    write_json(RELEASE / "EVALUATION_PROTOCOL.json", protocol)
    files = {path.name: sha(path) for path in sorted(RELEASE.iterdir()) if path.is_file()}
    identity = hashlib.sha256("".join(f"{name}:{files[name]}\n" for name in sorted(files)).encode()).hexdigest()
    manifest = {"release": "MFAI-Core v3.0.0", "candidate": candidate, "model_identity_sha256": identity, "files": files, "locked_test_evaluated_at_build": False}
    write_json(RELEASE / "MODEL_BUNDLE_MANIFEST.json", manifest)
    evaluator = V3 / "locked_evaluation.py"; dataset_manifest = V3 / "release_candidate" / "manifests" / "dataset_manifest_v3.json"
    runtime_sources = ["locked_evaluation.py", "feature_contract.py", "preprocessing.py", "training.py", "calibration.py", "inference.py"]
    freeze_files = {str(path.relative_to(RELEASE)): sha(path) for path in sorted(RELEASE.iterdir()) if path.is_file()}
    freeze = {"status": "FINAL CANDIDATE FROZEN", "frozen": {"candidate": True, "feature_contract": True, "feature_order": True, "context_logic": True, "preprocessing": True, "architecture": True, "weights": True, "calibration": True, "confidence_policy": True, "label_mapping": True, "evaluation_protocol": True}, "release": "MFAI-Core v3.0.0", "candidate": candidate, "files": freeze_files, "runtime_source_hashes": {name: sha(V3 / name) for name in runtime_sources}, "evaluator_source_sha256": sha(evaluator), "dataset_manifest_sha256": sha(dataset_manifest), "locked_test_access_count": 0, "locked_test_evaluation_count": 0, "post_test_tuning_permitted": False}
    write_json(PHASE5 / "FINAL_CANDIDATE_FREEZE.json", freeze)
    ledger = {"dataset": "3.0.0", "partition": "LOCKED_TEST", "status": "FROZEN_AWAITING_SINGLE_EVALUATION", "access_count": 0, "evaluation_count": 0, "evaluation_performed": False, "candidate_hash": identity, "evaluation_protocol_hash": files["EVALUATION_PROTOCOL.json"], "history": []}
    write_json(PHASE5 / "locked_test_ledger.json", ledger)
    return {"release": str(RELEASE), "candidate": candidate, "model_identity_sha256": identity, "files": len(files), "freeze": str(PHASE5 / "FINAL_CANDIDATE_FREEZE.json")}


def verify() -> dict[str, Any]:
    manifest = json.loads((RELEASE / "MODEL_BUNDLE_MANIFEST.json").read_text(encoding="utf-8")); failures = []
    for name, expected in manifest["files"].items():
        path = RELEASE / name
        if not path.is_file() or sha(path) != expected: failures.append(name)
    return {"verified": not failures, "file_count": len(manifest["files"]), "failures": failures, "model_identity_sha256": manifest["model_identity_sha256"]}


def main() -> None:
    parser = argparse.ArgumentParser(description="Build or verify the MFAI-Core v3 frozen bundle.")
    parser.add_argument("action", choices=("verify", "build"), nargs="?", default="verify")
    args = parser.parse_args()
    if args.action == "build":
        print(json.dumps(build(), sort_keys=True))
    print(json.dumps(verify(), sort_keys=True))


if __name__ == "__main__":
    main()
