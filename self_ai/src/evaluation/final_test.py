"""Controlled, one-time Phase 16 evaluation of the frozen locked test partition."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path

import numpy as np

from self_ai.src.baselines.artifact_io import verify_hash_manifest
from self_ai.src.baselines.linear_softmax import stable_softmax
from self_ai.src.baselines.metrics import classification_metrics
from self_ai.src.data_generation.hashing import sha256_file
from self_ai.src.evaluation.class_analysis import confusion_pairs, enriched_class_metrics, error_taxonomy
from self_ai.src.evaluation.confidence_analysis import analyze_confidence, top_scores_and_margins
from self_ai.src.evaluation.sample_analysis import hard_negative_analysis
from self_ai.src.explainability.explanation import explain_validation_sample
from self_ai.src.explainability.model_bundle import load_verified_bundle
from self_ai.src.neural_network.losses import categorical_cross_entropy
from self_ai.src.preprocessing.artifact_io import write_deterministic_npz, write_json


class FinalEvaluationError(RuntimeError):
    """A frozen Phase 16 prerequisite or one-time-access rule failed."""


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _read(path: Path) -> dict:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise FinalEvaluationError(f"required JSON is unavailable or invalid: {path.name}") from exc
    if not isinstance(value, dict):
        raise FinalEvaluationError(f"required JSON root is invalid: {path.name}")
    return value


def _public(value):
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        return float(value)
    if isinstance(value, dict):
        return {key: _public(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_public(item) for item in value]
    return value


def project_root(root: str | Path | None = None) -> Path:
    return Path(root).resolve() if root else Path(__file__).resolve().parents[2]


def preflight(root: str | Path | None = None, config_path: str | Path | None = None) -> dict:
    base = project_root(root)
    config_file = Path(config_path).resolve() if config_path else base / "config/final_evaluation_config_v1.json"
    config = _read(config_file)
    freeze_path = base / "release/final_freeze_manifest.json"
    freeze = _read(freeze_path)
    access_path = base / "release/test_access_log.json"
    access = _read(access_path)
    research_log = (base / "docs/AI_RESEARCH_LOG.md").read_text(encoding="utf-8")
    if not research_log.rstrip().endswith("PHASE 15 STATUS: PASS\n```"):
        raise FinalEvaluationError("Phase 15 PASS is not the final completed research-log gate")
    if config.get("frozen_before_test_access") is not True:
        raise FinalEvaluationError("final evaluation configuration is not frozen")
    forbidden_true = (
        "training_allowed", "parameter_updates_allowed", "preprocessing_refit_allowed",
        "architecture_selection_allowed", "candidate_selection_allowed",
        "hyperparameter_selection_allowed", "post_test_model_development_allowed",
    )
    if any(config.get(key) is not False for key in forbidden_true):
        raise FinalEvaluationError("final evaluation configuration permits development")
    if freeze.get("model_training_closed") is not True or freeze.get("candidate_selection_closed") is not True:
        raise FinalEvaluationError("model training and selection must be closed before test access")
    if freeze.get("test_unlocked") is not False:
        raise FinalEvaluationError("pre-test freeze manifest must remain locked")
    if sha256_file(config_file) != freeze.get("final_evaluation_config_sha256"):
        raise FinalEvaluationError("final evaluation configuration hash does not match freeze manifest")
    contamination = freeze.get("pretest_contamination_audit") or {}
    if not contamination.get("historical_structural_shape_or_hash_checks_only"):
        raise FinalEvaluationError("pre-test contamination audit is incomplete")
    if any(value is True for key, value in contamination.items() if key != "historical_structural_shape_or_hash_checks_only"):
        raise FinalEvaluationError("prior locked-test performance use is recorded")
    expected = {
        "model_weight_sha256": base / "models/model_v1_explainable_candidate/weights.npz",
        "architecture_sha256": base / "models/model_v1_explainable_candidate/architecture.json",
        "dataset_manifest_sha256": base / "data/dataset_manifest.json",
        "train_matrix_sha256": base / "data/processed/train_matrix_v1.npz",
        "validation_matrix_sha256": base / "data/processed/validation_matrix_v1.npz",
        "test_matrix_sha256": base / "data/processed/test_matrix_v1.npz",
        "feature_schema_sha256": base / "config/feature_schema_v1.json",
        "feature_order_sha256": base / "data/processed/feature_order_v1.json",
        "preprocessing_state_sha256": base / "data/processed/preprocessing_state_v1.json",
        "label_map_sha256": base / "config/label_map_v1.json",
        "training_config_sha256": base / "config/training_config_v1.json",
        "training_manifest_sha256": base / "models/model_v1_explainable_candidate/training_manifest.json",
        "selection_manifest_sha256": base / "models/model_v1_explainable_candidate/selection_manifest.json",
        "explanation_config_sha256": base / "config/explanation_config_v1.json",
        "bundle_manifest_sha256": base / "models/model_v1_explainable_candidate/bundle_manifest.json",
        "test_partition_sha256": base / "data/test/test_v1.jsonl",
    }
    mismatches = [key for key, path in expected.items() if sha256_file(path) != freeze.get(key)]
    if mismatches:
        raise FinalEvaluationError(f"pre-test frozen artifact hash mismatch: {mismatches}")
    bundle = load_verified_bundle(base / config["candidate_bundle"])
    if bundle.model_config.get("source_candidate_id") != config["selected_candidate_id"]:
        raise FinalEvaluationError("configured candidate differs from the frozen Phase 11 selection")
    if access.get("evaluation_completed") or access.get("test_unlocked") or access.get("evaluation_attempt_count") != 0:
        raise FinalEvaluationError("the one-time locked-test evaluation has already been attempted")
    return {
        "root": base, "config_path": config_file, "config": config, "freeze_path": freeze_path,
        "freeze": freeze, "access_path": access_path, "access": access, "bundle": bundle,
    }


def _load_complete_test_once(state: dict) -> dict:
    base, config, freeze = state["root"], state["config"], state["freeze"]
    path = base / config["test_matrix"]
    first_access = _utc_now()
    try:
        with np.load(path, allow_pickle=False) as archive:
            X = np.asarray(archive["X"], dtype=np.float64)
            y = np.asarray(archive["y"], dtype=np.int64)
            sample_ids = np.asarray(archive["sample_ids"])
    except Exception as exc:
        raise FinalEvaluationError("the complete locked test matrix could not be opened safely") from exc
    expected_shape = (int(config["expected_test_samples"]), int(config["expected_feature_count"]))
    if X.shape != expected_shape or y.shape != (expected_shape[0],) or sample_ids.shape != (expected_shape[0],):
        raise FinalEvaluationError("locked test matrix shape or alignment is invalid")
    if not np.isfinite(X).all() or y.min() < 0 or y.max() >= int(config["class_count"]):
        raise FinalEvaluationError("locked test values are non-finite or labels invalid")
    access = dict(state["access"])
    access.update({
        "test_unlocked": True,
        "first_test_access_timestamp": first_access,
        "test_sample_count": int(y.size),
        "evaluation_attempt_count": 1,
        "evaluation_completed": False,
    })
    write_json(state["access_path"], access)
    state["access"] = access
    return {"X": X, "y": y, "sample_ids": sample_ids}


def _load_test_records(path: Path, sample_ids) -> list[dict]:
    records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
    by_id = {item["sample_id"]: item for item in records}
    if len(by_id) != len(records):
        raise FinalEvaluationError("locked test provenance has duplicate sample IDs")
    try:
        aligned = [by_id[str(value)] for value in sample_ids]
    except KeyError as exc:
        raise FinalEvaluationError("locked test provenance is not aligned to the matrix") from exc
    if any(item.get("split") != "test" or item.get("provenance", {}).get("synthetic") is not True for item in aligned):
        raise FinalEvaluationError("locked test provenance contract is invalid")
    return aligned


def _baseline_results(base: Path, X, y, class_names) -> dict:
    majority_root = base / "baselines/majority_v1"
    linear_root = base / "baselines/linear_softmax_v1"
    verify_hash_manifest(majority_root, majority_root / "artifact_hashes.json")
    verify_hash_manifest(linear_root, linear_root / "artifact_hashes.json")
    majority_config = _read(majority_root / "config.json")
    majority_pred = np.full(y.shape, int(majority_config["majority_class_id"]), dtype=np.int64)
    majority = classification_metrics(y, majority_pred, class_names)
    with np.load(linear_root / "weights.npz", allow_pickle=False) as archive:
        weights = np.asarray(archive["weights"], dtype=np.float64)
        biases = np.asarray(archive["biases"], dtype=np.float64)
    linear_prob = stable_softmax(X @ weights + biases)
    linear_pred = np.argmax(linear_prob, axis=1).astype(np.int64)
    linear = classification_metrics(y, linear_pred, class_names)
    linear["cross_entropy"] = categorical_cross_entropy(linear_prob, y)
    return {"majority": majority, "linear_softmax": linear}


def _audit_indices(y, predictions, probabilities, rule: dict) -> list[tuple[str, int]]:
    scores = np.max(probabilities, axis=1)
    correct = np.flatnonzero(predictions == y)
    errors = np.flatnonzero(predictions != y)
    groups = (
        ("highest_score_correct", correct, True), ("lowest_score_correct", correct, False),
        ("highest_score_errors", errors, True), ("lowest_score_errors", errors, False),
    )
    selected, seen = [], set()
    for name, indices, descending in groups:
        ordered = sorted(indices, key=lambda i: ((-scores[i] if descending else scores[i]), int(i)))
        for index in ordered[: int(rule[name])]:
            index = int(index)
            if index not in seen:
                selected.append((name, index)); seen.add(index)
    return selected


def _explanation_audit(bundle, matrix, probabilities, predictions, timestamp, config) -> dict:
    records = []
    for group, index in _audit_indices(matrix["y"], predictions, probabilities, config["explanation_audit_rule"]):
        explanation = explain_validation_sample(
            bundle, matrix["X"][index], sample_identifier=str(matrix["sample_ids"][index]),
            prediction_timestamp=timestamp, validation_index=index, dataset_split="test",
        )
        explanation["selection_group"] = group
        explanation["true_class_id"] = int(matrix["y"][index])
        records.append(explanation)
    return {
        "post_hoc_only": True,
        "selection_rule": config["explanation_audit_rule"],
        "selected_count": len(records),
        "model_changes_permitted": False,
        "records": records,
    }


def _plots(output: Path, result: dict) -> list[Path]:
    os.environ.setdefault("MPLCONFIGDIR", str((output / ".matplotlib").resolve()))
    import matplotlib.pyplot as plt

    names = result["class_names"]
    matrix = np.asarray(result["metrics"]["confusion_matrix"])
    paths = []
    fig, ax = plt.subplots(figsize=(8, 7)); image = ax.imshow(matrix, cmap="Blues")
    for i in range(7):
        for j in range(7): ax.text(j, i, str(matrix[i, j]), ha="center", va="center")
    ax.set(xticks=range(7), yticks=range(7), xticklabels=names, yticklabels=names,
           xlabel="Predicted class", ylabel="True class", title="Final locked-test confusion matrix (counts)")
    plt.setp(ax.get_xticklabels(), rotation=45, ha="right"); fig.colorbar(image, ax=ax); fig.tight_layout()
    path=output/"final_test_confusion_matrix.png"; fig.savefig(path,dpi=150);plt.close(fig);paths.append(path)
    fig,ax=plt.subplots(figsize=(9,4.8));ax.bar(names,[x["f1"] for x in result["metrics"]["per_class"]]);ax.set_ylim(0,1.05);ax.set(ylabel="F1",title="Final locked-test per-class F1");plt.setp(ax.get_xticklabels(),rotation=35,ha="right");fig.tight_layout();path=output/"final_per_class_f1.png";fig.savefig(path,dpi=150);plt.close(fig);paths.append(path)
    models=("Majority","Linear Softmax","MFAI-Core");keys=("majority","linear_softmax","mfai_core");metrics=("accuracy","macro_f1","weighted_f1")
    fig,ax=plt.subplots(figsize=(8,4.8));x=np.arange(len(metrics));width=.25
    for n,(label,key) in enumerate(zip(models,keys,strict=True)):ax.bar(x+(n-1)*width,[result["baseline_comparison"][key][m] for m in metrics],width,label=label)
    ax.set(xticks=x,xticklabels=metrics,ylim=(0,1.05),ylabel="Score",title="Frozen baselines vs final MFAI-Core on locked test");ax.legend();fig.tight_layout();path=output/"final_baseline_comparison.png";fig.savefig(path,dpi=150);plt.close(fig);paths.append(path)
    comparison=result["validation_vs_test"];fig,ax=plt.subplots(figsize=(7,4.5));x=np.arange(4);labels=("loss","accuracy","macro_f1","weighted_f1");width=.35
    ax.bar(x-width/2,[comparison[k]["validation"] for k in labels],width,label="Validation");ax.bar(x+width/2,[comparison[k]["test"] for k in labels],width,label="Test");ax.set(xticks=x,xticklabels=labels,title="Frozen validation vs locked test",ylabel="Metric value");ax.legend();fig.tight_layout();path=output/"validation_vs_test_metrics.png";fig.savefig(path,dpi=150);plt.close(fig);paths.append(path)
    bins=result["confidence"]["calibration_bins"];nonempty=[b for b in bins if b["count"]];fig,ax=plt.subplots(figsize=(6,5));ax.plot([b["mean_softmax_score"] for b in nonempty],[b["empirical_accuracy"] for b in nonempty],"o-");ax.plot([0,1],[0,1],"--",color="gray");ax.set(xlim=(0,1),ylim=(0,1),xlabel="Mean top softmax score",ylabel="Empirical accuracy",title="Final reliability diagnostic");fig.tight_layout();path=output/"final_reliability_diagnostic.png";fig.savefig(path,dpi=150);plt.close(fig);paths.append(path)
    return paths


def execute_once(root: str | Path | None = None, config_path: str | Path | None = None) -> dict:
    state = preflight(root, config_path)
    base, config, freeze, bundle = state["root"], state["config"], state["freeze"], state["bundle"]
    critical_paths = {
        "model_weight": base / "models/model_v1_explainable_candidate/weights.npz",
        "preprocessing": base / "data/processed/preprocessing_state_v1.json",
        "architecture": base / "models/model_v1_explainable_candidate/architecture.json",
        "feature_schema": base / "config/feature_schema_v1.json",
        "feature_order": base / "data/processed/feature_order_v1.json",
        "label_map": base / "config/label_map_v1.json",
    }
    before = {name: sha256_file(path) for name, path in critical_paths.items()}
    matrix = _load_complete_test_once(state)
    forward = bundle.network.forward(matrix["X"])
    logits = np.asarray(forward.logits, dtype=np.float64)
    probabilities = np.asarray(forward.probabilities, dtype=np.float64)
    if logits.shape != (matrix["y"].size, 7) or probabilities.shape != logits.shape:
        raise FinalEvaluationError("final model output shape is invalid")
    if not np.isfinite(logits).all() or not np.isfinite(probabilities).all() or not np.allclose(probabilities.sum(axis=1), 1.0, atol=1e-12, rtol=0):
        raise FinalEvaluationError("final model output is numerically invalid")
    predictions = np.argmax(probabilities, axis=1).astype(np.int64)
    class_names = bundle.network.label_map.names
    metrics = enriched_class_metrics(matrix["y"], predictions, class_names)
    metrics["cross_entropy"] = categorical_cross_entropy(probabilities, matrix["y"])
    taxonomy = error_taxonomy(matrix["y"], predictions)
    taxonomy["total_test_errors"] = taxonomy.pop("total_validation_errors")
    pairs = confusion_pairs(matrix["y"], predictions, class_names)
    confidence = analyze_confidence(matrix["sample_ids"], matrix["y"], predictions, probabilities, class_names, config)
    records = _load_test_records(base / config["test_records"], matrix["sample_ids"])
    hard_negatives = hard_negative_analysis(records, predictions, class_names, config["hard_negative_role"])
    baselines = _baseline_results(base, matrix["X"], matrix["y"], class_names)
    baseline_comparison = {**baselines, "mfai_core": {key: metrics[key] for key in ("accuracy","macro_precision","macro_recall","macro_f1","weighted_f1")}}
    validation = bundle.validation_metrics
    validation_vs_test = {}
    for key, validation_key in (("loss","validation_loss"),("accuracy","validation_accuracy"),("macro_f1","validation_macro_f1"),("weighted_f1","validation_weighted_f1")):
        test_value = metrics["cross_entropy"] if key == "loss" else metrics[key]
        validation_vs_test[key] = {"validation": validation[validation_key], "test": test_value, "difference_test_minus_validation": test_value-validation[validation_key]}
    validation_per_class = {item["class_name"]: item for item in validation["per_class"]}
    per_class_generalization = [{"class_id":item["class_id"],"class_name":item["class_name"],"validation_f1":validation_per_class[item["class_name"]]["f1"],"test_f1":item["f1"],"difference_test_minus_validation":item["f1"]-validation_per_class[item["class_name"]]["f1"]} for item in metrics["per_class"]]
    explanation_audit = _explanation_audit(bundle, matrix, probabilities, predictions, state["access"]["first_test_access_timestamp"], config)
    output = base / config["output_directory"];output.mkdir(parents=True,exist_ok=True)
    prediction_hash = write_deterministic_npz(output/config["raw_predictions_file"], {"logits":logits,"probabilities":probabilities,"predicted_class_ids":predictions,"sample_ids":matrix["sample_ids"],"true_class_ids":matrix["y"]})
    result = {
        "evaluation_version": config["config_version"], "evaluation_type":"ONE_TIME_FINAL_LOCKED_TEST",
        "first_test_access_timestamp": state["access"]["first_test_access_timestamp"],
        "class_names": class_names, "test_sample_count":int(matrix["y"].size),
        "test_partition_sha256":freeze["test_partition_sha256"],"test_matrix_sha256":freeze["test_matrix_sha256"],
        "metrics":metrics,"error_taxonomy":taxonomy,"largest_confusion_pairs":pairs,
        "confidence":confidence,"hard_negative_analysis":hard_negatives,"baseline_comparison":baseline_comparison,
        "validation_vs_test":validation_vs_test,"per_class_generalization":per_class_generalization,
        "explanation_audit":explanation_audit,"raw_predictions_sha256":prediction_hash,
        "softmax_warning":"Test ECE describes softmax-confidence behavior; softmax output is not automatically a calibrated probability of malicious activity.",
        "model_development_closed":True,"test_used_for_selection":False,"calibration_fitted":False,
    }
    artifacts = {
        "final_test_metrics.json": {key:value for key,value in result.items() if key not in {"explanation_audit","hard_negative_analysis"}},
        "final_confusion_matrix.json":{"convention":config["confusion_matrix_convention"],"class_names":class_names,"matrix":metrics["confusion_matrix"],"largest_off_diagonal_pairs":pairs},
        "final_error_taxonomy.json":taxonomy,"final_confidence_diagnostic.json":confidence,
        "final_baseline_comparison.json":baseline_comparison,"validation_vs_test.json":{"overall":validation_vs_test,"per_class":per_class_generalization},
        "final_hard_negative_analysis.json":hard_negatives,"final_explanation_audit.json":explanation_audit,
    }
    for name,value in artifacts.items():write_json(output/name,_public(value))
    plot_paths=_plots(output,result)
    after={name:sha256_file(path) for name,path in critical_paths.items()}
    if before != after:raise FinalEvaluationError("a frozen model, preprocessing, schema, or label artifact changed after test access")
    artifact_names=sorted(list(artifacts)+[config["raw_predictions_file"]]+[p.name for p in plot_paths])
    manifest={"manifest_version":"1.0.0","evaluation_config_sha256":sha256_file(state["config_path"]),"final_freeze_manifest_sha256":sha256_file(state["freeze_path"]),"artifact_sha256":{name:sha256_file(output/name) for name in artifact_names},"critical_hashes_before":before,"critical_hashes_after":after,"model_modified":False,"preprocessing_modified":False,"post_test_training":False,"post_test_parameter_updates":False,"post_test_candidate_change":False,"manifest_self_hash":"not stored; avoids circular self-hash"}
    write_json(output/"final_evaluation_manifest.json",manifest)
    access=dict(state["access"]);access.update({"evaluation_completed":True,"model_modified_after_access":False,"post_test_model_changes":False,"completion_timestamp":_utc_now(),"final_test_metrics_sha256":sha256_file(output/"final_test_metrics.json"),"final_confusion_matrix_sha256":sha256_file(output/"final_confusion_matrix.json"),"raw_predictions_sha256":prediction_hash,"model_weight_sha256_after":after["model_weight"],"preprocessing_sha256_after":after["preprocessing"]});write_json(state["access_path"],access)
    result["evaluation_manifest"]=manifest;result["access_log"]=access
    return result


def main(argv=None) -> None:
    parser=argparse.ArgumentParser(description="Run the one-time final MFAI-Core locked-test evaluation")
    parser.add_argument("--config",type=Path,default=None);parser.add_argument("--root",type=Path,default=None)
    parser.add_argument("--confirm-final-test",action="store_true")
    args=parser.parse_args(argv)
    if not args.confirm_final_test:parser.error("refusing locked-test access without --confirm-final-test")
    result=execute_once(args.root,args.config)
    print(json.dumps({"status":"completed","test_samples":result["test_sample_count"],"accuracy":result["metrics"]["accuracy"],"macro_f1":result["metrics"]["macro_f1"],"model_modified":False},sort_keys=True))


if __name__ == "__main__":
    main()
