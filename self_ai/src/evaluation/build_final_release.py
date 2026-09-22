"""Build the post-test MFAI-Core v1 release and research evidence packages.

This module only copies and documents frozen artifacts. It never loads the locked
test partition, runs test inference, trains, tunes, or changes model parameters.
"""

from __future__ import annotations

import hashlib
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
REPO = ROOT.parent
SOURCE_BUNDLE = ROOT / "models/model_v1_explainable_candidate"
FINAL = ROOT / "metrics/final_test_v1"
RELEASE = ROOT / "release/mfai_core_v1"
EVIDENCE = ROOT / "research_evidence/final"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def copy(source: Path, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target)


def metric_summary(metrics: dict) -> str:
    m = metrics["metrics"]
    return (
        f"accuracy {m['accuracy']:.6f}, macro-precision {m['macro_precision']:.6f}, "
        f"macro-recall {m['macro_recall']:.6f}, macro-F1 {m['macro_f1']:.6f}, "
        f"weighted-F1 {m['weighted_f1']:.6f}, and cross-entropy {m['cross_entropy']:.12f}"
    )


def build() -> dict:
    metrics = read_json(FINAL / "final_test_metrics.json")
    access = read_json(ROOT / "release/test_access_log.json")
    freeze = read_json(ROOT / "release/final_freeze_manifest.json")
    model = read_json(SOURCE_BUNDLE / "model_config.json")
    validation = read_json(SOURCE_BUNDLE / "validation_metrics.json")
    if not access["evaluation_completed"] or access["evaluation_attempt_count"] != 1:
        raise RuntimeError("The one-time final evaluation is not in its completed immutable state.")
    if access["model_modified_after_access"] or access["post_test_model_changes"]:
        raise RuntimeError("Post-test model mutation was recorded; release refused.")

    RELEASE.mkdir(parents=True, exist_ok=True)
    nested = RELEASE / "verified_inference_bundle"
    nested.mkdir(parents=True, exist_ok=True)
    for source in SOURCE_BUNDLE.iterdir():
        if source.is_file():
            copy(source, nested / source.name)

    release_sources = {
        "weights.npz": SOURCE_BUNDLE / "weights.npz",
        "model_config.json": SOURCE_BUNDLE / "model_config.json",
        "architecture.json": SOURCE_BUNDLE / "architecture.json",
        "feature_schema.json": SOURCE_BUNDLE / "feature_schema.json",
        "feature_order.json": SOURCE_BUNDLE / "feature_order.json",
        "preprocessing_state.json": SOURCE_BUNDLE / "preprocessing_state.json",
        "label_map.json": SOURCE_BUNDLE / "label_map.json",
        "dataset_manifest.json": SOURCE_BUNDLE / "dataset_manifest.json",
        "training_manifest.json": SOURCE_BUNDLE / "training_manifest.json",
        "selection_manifest.json": SOURCE_BUNDLE / "selection_manifest.json",
        "explanation_config.json": SOURCE_BUNDLE / "explanation_config.json",
        "integration_config.json": ROOT / "config/integration_config_v1.json",
        "validation_metrics.json": SOURCE_BUNDLE / "validation_metrics.json",
        "final_test_metrics.json": FINAL / "final_test_metrics.json",
        "final_confusion_matrix.json": FINAL / "final_confusion_matrix.json",
        "final_evaluation_config.json": ROOT / "config/final_evaluation_config_v1.json",
        "final_freeze_manifest.json": ROOT / "release/final_freeze_manifest.json",
        "test_access_log.json": ROOT / "release/test_access_log.json",
    }
    for name, source in release_sources.items():
        copy(source, RELEASE / name)

    classes = metrics["metrics"]["per_class"]
    class_rows = "\n".join(
        f"| {row['class_name']} | {row['support']} | {row['precision']:.3f} | "
        f"{row['recall']:.3f} | {row['f1']:.3f} |" for row in classes
    )
    model_card = f"""# MFAI-Core v1 Model Card

## Model name and version

MFAI-Core Optimized Candidate v1, release 1.0.0; candidate A4; architecture `{model['architecture']}` with {model['total_parameters']} trainable parameters.

## Intended purpose

Local, deterministic investigator assistance for classifying structured, synthetic MedForensics security-event features. Outputs may prioritize review and provide model-behavior explanations.

## Not intended for

Clinical diagnosis, treatment, patient-safety decisions, autonomous security action, identity attribution, guilt, intent, negligence, legal conclusions, or forensic proof. It is not validated for deployment on real hospital data.

## Architecture and implementation

A from-scratch NumPy multilayer perceptron: 40 inputs, hidden layers 24 and 12, and 7 logits. Training, backpropagation, loss, metrics, and explanations were implemented locally without pretrained weights, hosted model APIs, or deep-learning frameworks.

## Data and evaluation

The model was trained and evaluated only on versioned synthetic data. The locked test partition contains {metrics['test_sample_count']} records. The one-time final evaluation produced {metric_summary(metrics)}. Calibration was not fitted; softmax values are model scores, not automatically calibrated probabilities.

| Class | Support | Precision | Recall | F1 |
|---|---:|---:|---:|---:|
{class_rows}

## Limitations

Perfect in-distribution synthetic performance is plausible because the generator deliberately encodes separable observable patterns; it does not establish external validity. Generator assumptions, synthetic shortcut structure, distribution shift, unseen workflows, field missingness, adversarial behavior, and institutional variation can materially reduce performance. Human review and independent real-world validation are required.

## Integrity

Weights SHA-256: `{freeze['model_weight_sha256']}`. First locked-test access: `{access['first_test_access_timestamp']}`. Model modified after access: `false`.
"""
    (RELEASE / "model_card.md").write_text(model_card, encoding="utf-8")

    reproducibility = f"""# MFAI-Core v1 Reproducibility

The release is a frozen, local NumPy artifact. Python 3.14.4, NumPy 2.5.1, and Matplotlib 3.11.1 were used for the final environment. Seeds, split hashes, preprocessing state, architecture, weights, and manifests are included.

## Verify without reopening the locked test

1. Create a Python environment and install `self_ai/requirements.txt`.
2. Validate every entry in `artifact_hashes.json` with SHA-256.
3. Load `verified_inference_bundle` through `self_ai.src.explainability.model_bundle.load_verified_bundle`.
4. Run synthetic smoke tests or the persisted Phase 16 tests. Do not rerun the final evaluator: the access log records the single authorized attempt.

## Frozen lineage

- Dataset manifest: `{freeze['dataset_manifest_sha256']}`
- Training manifest: `{freeze['training_manifest_sha256']}`
- Selection manifest: `{freeze['selection_manifest_sha256']}`
- Evaluation configuration: `{freeze['final_evaluation_config_sha256']}`
- Weights: `{freeze['model_weight_sha256']}`
- Locked test matrix: `{freeze['test_matrix_sha256']}`

The raw synthetic dataset is not duplicated in this distributable. Its manifest and hashes provide traceability. Exact final results are persisted in `final_test_metrics.json`; reproduction means artifact verification, not a second test-set access.
"""
    (RELEASE / "reproducibility.md").write_text(reproducibility, encoding="utf-8")
    (RELEASE / "LICENSE_OR_USAGE_NOTICE.md").write_text(
        "# Usage Notice\n\nResearch and educational investigator-assistance artifact. No warranty. "
        "Not a medical device, clinical system, autonomous decision maker, legal opinion, or forensic proof. "
        "Use requires human oversight, security review, privacy controls, and validation for the target setting.\n",
        encoding="utf-8",
    )
    (RELEASE / "README.md").write_text(
        "# MFAI-Core v1 Frozen Release\n\nThis directory contains the final immutable research release. "
        "Use `verified_inference_bundle/` for hash-verified local inference. Read `model_card.md` and "
        "`reproducibility.md` before use. The locked-test evaluator must not be run again.\n",
        encoding="utf-8",
    )

    source_files = sorted((ROOT / "src").rglob("*.py"))
    code_manifest = {
        "manifest_version": "1.0.0",
        "scope": "MFAI-Core Python source at final release packaging time",
        "file_count": len(source_files),
        "sha256": {str(path.relative_to(ROOT)).replace("\\", "/"): sha256(path) for path in source_files},
    }
    write_json(RELEASE / "code_manifest.json", code_manifest)
    dependencies = {
        "runtime": [{"name": "Python", "version": "3.14.4"}, {"name": "NumPy", "version": "2.5.1"}],
        "evaluation_visualization_only": [{"name": "Matplotlib", "version": "3.11.1"}],
        "deep_learning_frameworks": [],
        "pretrained_models": [],
        "external_ai_services": [],
        "network_required_for_inference": False,
    }
    write_json(RELEASE / "dependency_inventory.json", dependencies)

    research_report = f"""# MFAI Final Research Evaluation Report

## 1. Research objective
Build a transparent, local, from-scratch classifier for synthetic MedForensics event triage while preserving scientific traceability and strict claim boundaries.

## 2. Model-development methodology
Sixteen gated phases separated specification, deterministic data generation, preprocessing, baselines, neural implementation, training, validation-only experiments, explainability, local inference, integration, end-to-end validation, and final locked evaluation.

## 3. Synthetic dataset
The versioned corpus has 14,000 records: 9,850 train, 2,090 validation, and 2,060 locked test records across seven classes.

## 4. Leakage controls
Scenario-group and replay-group split overlaps are zero. Training, validation monitoring, early stopping, candidate selection, explanation configuration, and integration decisions excluded locked-test labels and performance. A pre-test contamination audit found no previous predictions or metrics.

## 5. Model architecture
Candidate A4 is a 40-24-12-7 MLP with 1,375 parameters and local NumPy forward computation.

## 6. From-scratch implementation
Initialization, dense layers, ReLU, softmax, cross-entropy, backpropagation, mini-batch optimization, metrics, and explanation computations are project code. No pretrained components, deep-learning frameworks, hosted APIs, or external AI are used by MFAI-Core.

## 7. Baselines
Frozen majority and Phase 5 linear-softmax baselines were evaluated under the same locked-test metric definitions.

## 8. Training
Random initialization used seed 260816, batch size 64, learning rate 0.05, best epoch 252, and early stopping at epoch 282.

## 9. Validation results
The selected candidate achieved validation loss {validation['validation_loss']:.12f} and validation macro-F1 {validation['validation_macro_f1']:.6f}.

## 10. Controlled Phase 11 experiments
Candidate A4 was chosen using validation evidence only; model selection then closed before Phase 16.

## 11. Explainability
Local predicted-logit gradient-times-input and safe occlusion diagnostics expose behavior without claiming causality. Six test explanations were selected after evaluation by the frozen rule; all final predictions were correct, so no error explanations existed.

## 12. Model integrity and provenance
Versioned manifests bind dataset, feature order, preprocessing, architecture, labels, training, selection, explanations, and weights with SHA-256.

## 13. MedForensics integration
The feature-flagged adapter preserves deterministic findings and evidence, keeps MFAI claims separately sourced, enforces RBAC, and degrades safely when AI is unavailable.

## 14. Locked-test protocol
Configuration and freeze manifests were written before access. One authorized execution accessed the locked partition at {access['first_test_access_timestamp']}; attempt count is one. No later training, tuning, thresholding, architecture selection, or evaluator rerun is permitted.

## 15. Final locked-test results
On {metrics['test_sample_count']} synthetic records: {metric_summary(metrics)}. The confusion matrix is perfectly diagonal with supports 330, 320, 275, 265, 300, 275, and 295.

## 16. Baseline final comparison
Majority accuracy was {metrics['baseline_comparison']['majority']['accuracy']:.6f} and macro-F1 {metrics['baseline_comparison']['majority']['macro_f1']:.6f}. Linear-softmax accuracy was {metrics['baseline_comparison']['linear_softmax']['accuracy']:.6f}, macro-F1 {metrics['baseline_comparison']['linear_softmax']['macro_f1']:.6f}, and cross-entropy {metrics['baseline_comparison']['linear_softmax']['cross_entropy']:.6f}. MFAI-Core outperformed both on this synthetic partition.

## 17. Confusion and error analysis
There were zero test errors, no confusion pairs, and zero normal-to-suspicious, suspicious-to-normal, or suspicious-to-wrong-suspicious cases. All 170 hard negatives were correctly classified as normal.

## 18. Validation-to-test generalization
Validation and test accuracy and macro-F1 were both 1.0; test cross-entropy was {metrics['metrics']['cross_entropy']:.12f}. This consistency is in-distribution synthetic evidence only.

## 19. Limitations
Synthetic construction can produce strong class separability and shortcut correlations. The evaluation does not measure real clinical networks, novel attacks, cross-hospital shift, adversarial robustness, causal validity, fairness on patient or staff populations, or operational impact. Softmax scores were not calibrated.

## 20. Future work
Independent multi-site real-data validation under governance; prospective drift evaluation; stress tests for missing/noisy fields; adversarial and privacy review; calibration using a future dedicated calibration set; and comparison with independently implemented models without reopening this test set.

## 21. Final conclusion
MFAI-Core v1 satisfies its synthetic research protocol and integration contract. It is a frozen investigator-assistance research artifact, not forensic proof, a clinical diagnosis, or a legal conclusion.
"""
    report_path = ROOT / "docs/MFAI_FINAL_RESEARCH_EVALUATION_REPORT.md"
    report_path.write_text(research_report, encoding="utf-8")
    test_report = f"""# MFAI Locked-Test Evaluation Report v1

## Protocol
The final candidate, preprocessing, schema, labels, baselines, explanations, and metric definitions were frozen first. The test partition was accessed once at {access['first_test_access_timestamp']} under evaluation config hash `{freeze['final_evaluation_config_sha256']}`. Attempt count: 1. Calibration fitting, learning, selection, threshold tuning, and post-test model development were prohibited.

## Results
{metric_summary(metrics).capitalize()} on {metrics['test_sample_count']} records. Mean top softmax score was {metrics['confidence']['correct_top_scores']['mean']:.12f}; diagnostic ECE was {metrics['confidence']['expected_calibration_error']:.12f}. All seven class precision, recall, and F1 values were 1.0. There were no errors or confusion pairs. All 170 hard-negative normal examples were correctly classified.

## Integrity
Weights before and after: `{access['model_weight_sha256_after']}`. Preprocessing after: `{access['preprocessing_sha256_after']}`. Model modified after access: false. Raw prediction artifact: `{access['raw_predictions_sha256']}`. A repeat evaluation is forbidden.

## Interpretation
The result supports reproducible performance on this locked, synthetic, in-distribution partition. It does not demonstrate real-world performance, calibrated probability, causal explanation, forensic truth, clinical safety, or legal validity.

## How I can explain Phase 16 to my professor
I closed model selection before looking at the test result, wrote down every metric and comparison in advance, recorded the first and only test access, and verified that model hashes did not change afterward. The model classified every synthetic test event correctly, but I explicitly treat that as evidence about this generator and split—not proof it will work perfectly in hospitals. I packaged the exact model, manifests, reports, hashes, and integration checks so another reviewer can audit what happened without reopening the test set.
"""
    (ROOT / "docs/MFAI_LOCKED_TEST_EVALUATION_REPORT_V1.md").write_text(test_report, encoding="utf-8")

    evidence_files = [
        ROOT / "release/final_freeze_manifest.json", ROOT / "release/pretest_integrity_record.json",
        ROOT / "release/test_access_log.json", ROOT / "config/final_evaluation_config_v1.json",
        FINAL / "final_test_metrics.json", FINAL / "final_confusion_matrix.json",
        FINAL / "final_error_taxonomy.json", FINAL / "final_confidence_diagnostic.json",
        FINAL / "final_baseline_comparison.json", FINAL / "validation_vs_test.json",
        FINAL / "final_hard_negative_analysis.json", FINAL / "final_explanation_audit.json",
        FINAL / "final_evaluation_manifest.json", report_path,
        ROOT / "docs/MFAI_LOCKED_TEST_EVALUATION_REPORT_V1.md",
    ]
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    index = {
        "evidence_package_version": "1.0.0",
        "created_utc": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "locked_test_data_included": False,
        "purpose": "Audit references and hashes; no duplicate raw data and no repeat inference.",
        "artifacts": [
            {"path": str(path.relative_to(ROOT)).replace("\\", "/"), "sha256": sha256(path), "bytes": path.stat().st_size}
            for path in evidence_files
        ],
    }
    write_json(EVIDENCE / "evidence_index.json", index)
    (EVIDENCE / "README.md").write_text(
        "# Final Research Evidence\n\nThis index points to immutable project evidence and records hashes. "
        "It intentionally excludes raw train, validation, and locked-test data.\n",
        encoding="utf-8",
    )

    hash_targets = sorted(
        path for path in RELEASE.rglob("*")
        if path.is_file() and path.name not in {"artifact_hashes.json", "release_verification.json"}
    )
    artifact_hashes = {
        "manifest_version": "1.0.0",
        "algorithm": "SHA-256",
        "release_version": "1.0.0",
        "sha256": {str(path.relative_to(RELEASE)).replace("\\", "/"): sha256(path) for path in hash_targets},
    }
    write_json(RELEASE / "artifact_hashes.json", artifact_hashes)
    return {"release_files_hashed": len(hash_targets), "code_files_hashed": len(source_files)}


if __name__ == "__main__":
    print(json.dumps(build(), sort_keys=True))
