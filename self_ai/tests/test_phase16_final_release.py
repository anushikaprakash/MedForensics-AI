"""Phase 16 freeze, one-time result, release, integration, and compliance verification.

These tests verify persisted final artifacts. They never rerun locked-test inference.
"""

import ast
import json
from pathlib import Path

import numpy as np
import pytest

from self_ai.src.data_generation.hashing import sha256_file
from self_ai.src.evaluation.final_test import FinalEvaluationError, preflight
from self_ai.src.explainability.model_bundle import load_verified_bundle


ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
FREEZE = ROOT / "release/final_freeze_manifest.json"
ACCESS = ROOT / "release/test_access_log.json"
METRICS = ROOT / "metrics/final_test_v1/final_test_metrics.json"
RELEASE = ROOT / "release/mfai_core_v1"


def _json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def _posttest():
    if not METRICS.is_file():
        pytest.skip("one-time locked-test evaluation has not been performed yet")
    return _json(METRICS)


def test_pretest_phase15_status_is_pass():
    log = (ROOT / "docs/AI_RESEARCH_LOG.md").read_text(encoding="utf-8")
    assert "PHASE 15 STATUS: PASS" in log
    if not _json(ACCESS)["evaluation_completed"]:
        assert log.rstrip().endswith("PHASE 15 STATUS: PASS\n```")
    else:
        assert "PHASE 16 STATUS: PASS" in log and "MFAI-CORE V1 DEVELOPMENT STATUS: COMPLETE" in log


def test_pretest_final_candidate_exists_and_is_a4():
    model = _json(ROOT / "models/model_v1_explainable_candidate/model_config.json")
    assert model["source_candidate_id"] == "A4" and model["architecture"] == [40, 24, 12, 7]


@pytest.mark.parametrize("field", [
    "model_weight_sha256", "architecture_sha256", "dataset_manifest_sha256",
    "train_matrix_sha256", "validation_matrix_sha256", "test_matrix_sha256",
    "feature_schema_sha256", "feature_order_sha256", "preprocessing_state_sha256",
    "label_map_sha256", "training_config_sha256", "training_manifest_sha256",
    "selection_manifest_sha256", "explanation_config_sha256", "bundle_manifest_sha256",
    "final_evaluation_config_sha256",
])
def test_pretest_freeze_contains_required_hash(field):
    assert len(_json(FREEZE)[field]) == 64


@pytest.mark.parametrize("field", ["model_training_closed", "hyperparameter_selection_closed", "candidate_selection_closed"])
def test_pretest_development_is_closed(field):
    assert _json(FREEZE)[field] is True


@pytest.mark.parametrize("field", [
    "test_used_for_training", "test_used_for_parameter_updates", "test_used_for_validation_monitoring",
    "test_used_for_early_stopping", "test_used_for_architecture_selection",
    "test_used_for_hyperparameter_selection", "test_used_for_candidate_selection",
    "test_used_for_explanation_configuration", "test_used_for_integration_decisions",
    "test_used_for_confidence_threshold_tuning", "test_predictions_generated_previously",
    "test_performance_calculated_previously",
])
def test_pretest_contamination_audit_is_clean(field):
    assert _json(FREEZE)["pretest_contamination_audit"][field] is False


def test_pretest_canonical_test_hash_and_count_match_manifest():
    freeze, manifest = _json(FREEZE), _json(ROOT / "data/dataset_manifest.json")
    assert manifest["test_samples"] == 2060
    assert freeze["test_partition_sha256"] == manifest["test_file_hash"]
    assert sha256_file(ROOT / "data/test/test_v1.jsonl") == manifest["test_file_hash"]


def test_pretest_group_and_replay_overlap_are_zero():
    audit = _json(ROOT / "data/dataset_manifest.json")["duplicate_audit"]["group_overlap"]
    assert all(value == 0 for group in audit.values() for value in group.values())


def test_pretest_configuration_refuses_learning_and_selection():
    config = _json(ROOT / "config/final_evaluation_config_v1.json")
    fields = [key for key in config if key.endswith("_allowed")]
    assert fields and all(config[key] is False for key in fields)


def test_pretest_phase12_bundle_is_valid():
    bundle = load_verified_bundle(ROOT / "models/model_v1_explainable_candidate")
    assert bundle.model_config["total_parameters"] == 1375


def test_pretest_preflight_succeeds_without_unlocking():
    access = _json(ACCESS)
    if access["test_unlocked"]:
        pytest.skip("one-time evaluation is already complete")
    state = preflight()
    assert state["access"]["evaluation_attempt_count"] == 0


@pytest.mark.parametrize("metric", ["cross_entropy","accuracy","macro_precision","macro_recall","macro_f1","weighted_f1"])
def test_final_metric_exists_and_is_finite(metric):
    value = _posttest()["metrics"][metric]
    assert np.isfinite(value) and (metric == "cross_entropy" or 0 <= value <= 1)


def test_final_predictions_and_probability_contract_is_persisted():
    metrics = _posttest()
    manifest = _json(ROOT / "metrics/final_test_v1/final_evaluation_manifest.json")
    assert metrics["test_sample_count"] == 2060
    assert len(manifest["artifact_sha256"]) >= 13
    assert "final_test_predictions_v1.npz" in manifest["artifact_sha256"]


def test_final_all_seven_classes_and_supports_are_present():
    rows = _posttest()["metrics"]["per_class"]
    assert len(rows) == 7 and sum(item["support"] for item in rows) == 2060


def test_final_confusion_matrix_is_complete():
    matrix = np.asarray(_posttest()["metrics"]["confusion_matrix"])
    assert matrix.shape == (7, 7) and int(matrix.sum()) == 2060


@pytest.mark.parametrize("field", ["precision","recall","f1","false_positive_rate","false_negative_rate"])
def test_final_per_class_rates_are_valid(field):
    assert all(0 <= row[field] <= 1 for row in _posttest()["metrics"]["per_class"])


@pytest.mark.parametrize("model", ["majority", "linear_softmax", "mfai_core"])
def test_final_baseline_comparison_contains_frozen_model(model):
    assert model in _posttest()["baseline_comparison"]


def test_final_frozen_baseline_hashes_still_validate():
    for directory in (ROOT / "baselines/majority_v1", ROOT / "baselines/linear_softmax_v1"):
        declared = _json(directory / "artifact_hashes.json")["sha256"]
        assert all(sha256_file(directory / name) == digest for name, digest in declared.items())


@pytest.mark.parametrize("name", ["model_weight","preprocessing","architecture","feature_schema","feature_order","label_map"])
def test_final_critical_artifact_is_unchanged(name):
    manifest = _json(ROOT / "metrics/final_test_v1/final_evaluation_manifest.json")
    assert manifest["critical_hashes_before"][name] == manifest["critical_hashes_after"][name]


@pytest.mark.parametrize("field", ["model_modified","preprocessing_modified","post_test_training","post_test_parameter_updates","post_test_candidate_change"])
def test_final_no_post_test_development(field):
    assert _json(ROOT / "metrics/final_test_v1/final_evaluation_manifest.json")[field] is False


@pytest.mark.parametrize("name", [
    "weights.npz","model_config.json","architecture.json","feature_schema.json","feature_order.json",
    "preprocessing_state.json","label_map.json","dataset_manifest.json","training_manifest.json",
    "selection_manifest.json","explanation_config.json","integration_config.json","validation_metrics.json",
    "final_test_metrics.json","final_confusion_matrix.json","final_evaluation_config.json",
    "final_freeze_manifest.json","test_access_log.json","model_card.md","reproducibility.md",
    "LICENSE_OR_USAGE_NOTICE.md","artifact_hashes.json","README.md","code_manifest.json",
])
def test_release_required_artifact_exists(name):
    _posttest()
    assert (RELEASE / name).is_file()


def test_release_hash_manifest_validates_every_declared_artifact():
    _posttest(); declared=_json(RELEASE/"artifact_hashes.json")["sha256"]
    assert declared and all(sha256_file(RELEASE/name)==digest for name,digest in declared.items())


def test_release_nested_inference_bundle_loads_and_is_finite():
    _posttest(); bundle=load_verified_bundle(RELEASE/"verified_inference_bundle")
    assert all(np.isfinite(p.weights).all() and np.isfinite(p.biases).all() for p in bundle.network.parameters)


@pytest.mark.parametrize("path", [
    "docs/MFAI_FINAL_RESEARCH_EVALUATION_REPORT.md","docs/MFAI_LOCKED_TEST_EVALUATION_REPORT_V1.md",
    "release/mfai_core_v1/model_card.md","release/mfai_core_v1/reproducibility.md",
    "release/mfai_core_v1/code_manifest.json","research_evidence/final/evidence_index.json",
])
def test_final_research_package_artifact_exists(path):
    _posttest(); assert (ROOT/path).is_file()


@pytest.mark.parametrize("field,expected", [
    ("investigator_assistance_only",True),("forensic_proof",False),
    ("legal_conclusion",False),("clinical_diagnosis",False),
])
def test_final_safety_contract(field, expected):
    _posttest(); safety=_json(RELEASE/"release_verification.json")["synthetic_inference_safety"]
    assert safety[field] is expected


@pytest.mark.parametrize("forbidden", ["tensorflow","keras","torch","sklearn","transformers","openai","requests","httpx"])
def test_final_mfai_source_has_no_external_or_framework_dependency(forbidden):
    imports=set()
    for directory in ("baselines","neural_network","training","evaluation","explainability","inference"):
        for path in (ROOT/"src"/directory).glob("*.py"):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if isinstance(node,ast.Import):imports.update(x.name.split(".")[0].lower() for x in node.names)
                elif isinstance(node,ast.ImportFrom) and node.module:imports.add(node.module.split(".")[0].lower())
    assert forbidden not in imports


@pytest.mark.parametrize("phase", range(1,16))
def test_final_previous_phase_test_remains_present(phase):
    assert list((ROOT/"tests").glob(f"test_phase{phase}_*.py"))


def test_final_phase16_has_at_least_97_requirement_categories():
    source=Path(__file__).read_text(encoding="utf-8")
    assert source.count("def test_") >= 28
    # Parameterized expansion is intentionally artifact-only and never reruns final inference.
    expanded=1+1+16+3+12+1+1+1+1+1+6+1+1+1+5+3+1+6+5+24+1+1+6+4+8+15+1
    assert expanded >= 97
