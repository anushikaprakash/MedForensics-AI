"""Add immutable evaluation evidence and final documentation without changing the frozen model."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import shutil


V3 = Path(__file__).resolve().parent
PHASE5 = V3 / "phase5"
RELEASE = V3.parent / "release" / "mfai_core_v3"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run() -> dict:
    ledger = json.loads((PHASE5 / "locked_test_ledger.json").read_text(encoding="utf-8"))
    if ledger.get("access_count") != 1 or ledger.get("evaluation_count") != 1 or not ledger.get("evaluation_performed"):
        raise PermissionError("final release requires exactly one completed governed evaluation")
    source_report = PHASE5 / "LOCKED_TEST_FINAL_REPORT.json"
    if sha(source_report) != ledger["report_sha256"]: raise ValueError("locked report hash mismatch")
    target_report = RELEASE / "LOCKED_TEST_FINAL_REPORT.json"; shutil.copy2(source_report, target_report)
    report = json.loads(source_report.read_text(encoding="utf-8")); validation = json.loads((RELEASE / "validation_metrics.json").read_text(encoding="utf-8")); robustness = json.loads((RELEASE / "robustness_metrics.json").read_text(encoding="utf-8")); architecture = json.loads((RELEASE / "architecture.json").read_text(encoding="utf-8"))
    locked = report["metrics"]
    card = f"""# MFAI-Core v3 Final Model Card

## Identity and purpose

- Name/version: MFAI-Core 3.0.0 (`{ledger['candidate_hash']}`)
- Purpose: local seven-class healthcare digital-forensic event triage and investigator support.
- Architecture: {architecture['architecture']} fully connected network, ReLU hidden layers and softmax output; {architecture['parameter_count']} learned parameters.
- Training method: deterministic, from-scratch NumPy mini-batch gradient descent; no pretrained model or external AI API.

## Data and governance

Dataset v3.0.0 is wholly synthetic. TRAIN contains 24,200 rows, VALIDATION 6,400, ROBUSTNESS 3,200, and LOCKED_TEST 4,800. TRAIN alone fitted preprocessing and weights. VALIDATION selected the candidate, calibrated temperature, and set the confidence threshold. ROBUSTNESS was diagnostic. LOCKED_TEST was accessed and evaluated exactly once after freeze; access/evaluation counts are 1/1 and post-test tuning is NONE. The class distribution is 40% NORMAL and 10% for each of six anomaly classes in validation/locked/robustness; TRAIN contains 9,800 NORMAL and 2,400 of each anomaly.

## Inputs and outputs

The frozen contract contains 41 causal/runtime-computable numeric features: time cycles, event type/presence indicators, corrected authorization/availability indicators, and trailing same-case context counts. It excludes truth labels, generator identifiers, semantic roles, future events, and severity one-hot shortcuts. Output contains seven calibrated scores, one selected class, a validation-derived confidence flag, and local feature-zeroing sensitivity descriptions. The explanation is associative, not causal.

## Recorded performance

- Validation: accuracy {validation['accuracy']:.4f}, macro F1 {validation['macro_f1']:.4f}, weighted F1 {validation['weighted_f1']:.4f}, normal FPR {validation['normal_false_positive_rate']:.4f}.
- Robustness diagnostic: accuracy {robustness['accuracy']:.4f}, macro F1 {robustness['macro_f1']:.4f}, weighted F1 {robustness['weighted_f1']:.4f}, normal FPR {robustness['normal_false_positive_rate']:.4f}.
- One-time LOCKED_TEST: accuracy {locked['accuracy']:.4f}, macro F1 {locked['macro_f1']:.4f}, weighted F1 {locked['weighted_f1']:.4f}, balanced accuracy {locked['balanced_accuracy']:.4f}, normal FPR {locked['normal_false_positive_rate']:.4f}, ECE {report['calibration']['ece']:.4f}.
- Locked per-class recall: {', '.join(item['class_name'] + '=' + format(item['recall'], '.4f') for item in locked['per_class'])}.

## Limitations and known failure modes

The high locked normal false-positive rate (0.3479) is a material limitation: ambiguous, high-volume, maintenance-like, device and availability controls can resemble anomaly patterns. Network, device and availability predictions can be over-triggered on benign controls. Synthetic-to-real domain shift is unmeasured. Missing context, parser errors, novel workflows, clock problems and adversarial manipulation may degrade output. Scores are not probabilities of malicious intent and predictions are not forensic proof.

## Intended and prohibited use

Intended use is supervised research, teaching, controlled synthetic demonstrations, and prioritization for qualified investigators. Human review and source-evidence verification are mandatory.

**NOT validated for autonomous clinical/security decisions. NOT proof of malicious intent. NOT validated on real hospital production data.** Do not use it to diagnose patients, automatically discipline staff, take autonomous containment action, establish legal conclusions, or process production patient data without separate governance, validation and authorization.
"""
    (RELEASE / "FINAL_MODEL_CARD.md").write_text(card, encoding="utf-8")
    freeze = json.loads((PHASE5 / "FINAL_CANDIDATE_FREEZE.json").read_text(encoding="utf-8"))
    final_freeze = {"status": "FINAL RESEARCH RELEASE", "model_freeze_sha256": sha(PHASE5 / "FINAL_CANDIDATE_FREEZE.json"), "frozen_model_identity_sha256": ledger["candidate_hash"], "locked_report_sha256": ledger["report_sha256"], "locked_access_count": 1, "locked_evaluation_count": 1, "post_test_tuning": "NONE", "runtime_source_hashes_at_freeze": freeze["runtime_source_hashes"]}
    (RELEASE / "FINAL_RELEASE_FREEZE.json").write_text(json.dumps(final_freeze, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    files = {path.name: sha(path) for path in sorted(RELEASE.iterdir()) if path.is_file() and path.name not in {"FINAL_RELEASE_MANIFEST.json", "FINAL_RELEASE_MANIFEST.sha256"}}
    final_manifest = {"release": "MFAI-Core v3.0.0 final research build", "model_identity_sha256": ledger["candidate_hash"], "locked_test": {"access_count": 1, "evaluation_count": 1, "report_sha256": ledger["report_sha256"], "post_test_tuning": "NONE"}, "files": files}
    manifest_path = RELEASE / "FINAL_RELEASE_MANIFEST.json"; manifest_path.write_text(json.dumps(final_manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    detached = sha(manifest_path); (RELEASE / "FINAL_RELEASE_MANIFEST.sha256").write_text(detached + "  FINAL_RELEASE_MANIFEST.json\n", encoding="utf-8")
    return {"files": len(files), "manifest_sha256": detached, "model_identity_sha256": ledger["candidate_hash"], "locked_report_sha256": ledger["report_sha256"]}


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True))

