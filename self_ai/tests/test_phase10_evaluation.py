"""Phase 10 read-only scientific evaluation and artifact acceptance tests."""

from __future__ import annotations

import ast
import json
from pathlib import Path

import numpy as np
import pytest

from self_ai.src.baselines.metrics import classification_metrics
from self_ai.src.data_generation.hashing import sha256_file
from self_ai.src.evaluation.class_analysis import (
    confusion_pairs,
    enriched_class_metrics,
    error_taxonomy,
    false_negative_analysis,
    false_positive_analysis,
)
from self_ai.src.evaluation.confidence_analysis import (
    confidence_bins,
    ranked_samples,
    top_scores_and_margins,
)
from self_ai.src.evaluation.evaluator import evaluate
from self_ai.src.evaluation.sample_analysis import attach_observable_context, hard_negative_analysis
from self_ai.src.evaluation.validators import ensure_probability_matrix, verify_integrity
from self_ai.src.training.artifact_io import verify_candidate_hash_manifest


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "src/evaluation"
CANDIDATE = ROOT / "models/model_v1_candidate"
OUTPUT = ROOT / "metrics/evaluation_v1"
CLASS_NAMES = ["NORMAL", "AUTH", "NETWORK"]


@pytest.fixture(scope="module")
def evaluation_result():
    history_hash = sha256_file(CANDIDATE / "training_history.json")
    weight_hash = sha256_file(CANDIDATE / "weights.npz")
    result = evaluate(ROOT)
    assert sha256_file(CANDIDATE / "training_history.json") == history_hash
    assert sha256_file(CANDIDATE / "weights.npz") == weight_hash
    return result


@pytest.fixture(scope="module")
def metric_fixture():
    truth = np.array([0, 0, 1, 1, 2, 2], dtype=np.int64)
    predicted = np.array([0, 1, 1, 2, 2, 0], dtype=np.int64)
    return truth, predicted, enriched_class_metrics(truth, predicted, CLASS_NAMES)


# Phase gate and integrity
def test_phase9_candidate_exists():
    assert (CANDIDATE / "weights.npz").is_file()


def test_phase9_status_is_pass():
    assert "PHASE 9 STATUS: PASS" in (ROOT / "docs/AI_RESEARCH_LOG.md").read_text(encoding="utf-8")


def test_trained_candidate_artifact_validates():
    assert all(verify_candidate_hash_manifest(CANDIDATE).values())
    assert all(verify_integrity(ROOT)["checks"].values())


# Evaluation immutability: each canonical parameter array is unchanged.
@pytest.mark.parametrize("array_name", ["dense_1__weights", "dense_1__biases", "dense_2__weights", "dense_2__biases", "dense_output__weights", "dense_output__biases"])
def test_evaluation_does_not_modify_parameter_array(array_name):
    with np.load(CANDIDATE / "weights.npz", allow_pickle=False) as before:
        original = np.array(before[array_name], copy=True)
    evaluate(ROOT)
    with np.load(CANDIDATE / "weights.npz", allow_pickle=False) as after:
        assert np.array_equal(original, after[array_name])


# Metric mathematics
def test_known_confusion_matrix_fixture(metric_fixture):
    assert metric_fixture[2]["confusion_matrix"] == [[1, 1, 0], [0, 1, 1], [1, 0, 1]]


@pytest.mark.parametrize("metric, expected", [
    ("accuracy", 0.5), ("macro_precision", 0.5), ("macro_recall", 0.5),
    ("macro_f1", 0.5), ("weighted_f1", 0.5),
])
def test_known_metric_fixture(metric_fixture, metric, expected):
    assert metric_fixture[2][metric] == pytest.approx(expected)


@pytest.mark.parametrize("metric, expected", [("false_positive_rate", 0.25), ("false_negative_rate", 0.5)])
def test_known_rate_fixture(metric_fixture, metric, expected):
    assert metric_fixture[2]["per_class"][0][metric] == pytest.approx(expected)


def test_known_per_class_counts(metric_fixture):
    row = metric_fixture[2]["per_class"][0]
    assert (row["true_positives"], row["false_positives"], row["false_negatives"], row["true_negatives"]) == (1, 1, 1, 3)


def test_zero_division_behavior_is_deterministic():
    first = classification_metrics(np.array([0, 0]), np.array([0, 0]), ["A", "B"])
    second = classification_metrics(np.array([0, 0]), np.array([0, 0]), ["A", "B"])
    assert first == second and first["per_class"][1]["f1"] == 0.0


# Real validation prediction contract
def test_validation_prediction_count(evaluation_result):
    assert evaluation_result["predictions"].shape == (2090,)


def test_validation_probability_shape(evaluation_result):
    assert evaluation_result["probabilities"].shape == (2090, 7)


def test_validation_predictions_are_canonical(evaluation_result):
    assert set(np.unique(evaluation_result["predictions"])) <= set(range(7))


def test_validation_probabilities_are_finite(evaluation_result):
    assert np.isfinite(evaluation_result["probabilities"]).all()


def test_validation_probability_rows_sum_to_one(evaluation_result):
    values = ensure_probability_matrix(evaluation_result["probabilities"], 2090, 7)
    assert np.allclose(values.sum(axis=1), 1.0, atol=1e-12, rtol=0.0)


# Error analysis fixtures
def test_false_positives_identified(metric_fixture):
    value = false_positive_analysis(metric_fixture[0], metric_fixture[1], CLASS_NAMES)
    assert value["normal_to_suspicious_count"] == 1


def test_false_negatives_identified(metric_fixture):
    rows = false_negative_analysis(metric_fixture[0], metric_fixture[1], CLASS_NAMES)
    assert [item["false_negative_count"] for item in rows] == [1, 1]


def test_confusion_pairs_are_counted_and_sorted(metric_fixture):
    pairs = confusion_pairs(metric_fixture[0], metric_fixture[1], CLASS_NAMES)
    assert [(item["true_class_id"], item["predicted_class_id"], item["count"]) for item in pairs] == [(0, 1, 1), (1, 2, 1), (2, 0, 1)]


def test_error_taxonomy_sums_to_total(metric_fixture):
    value = error_taxonomy(metric_fixture[0], metric_fixture[1])
    assert value["normal_to_suspicious"] + value["suspicious_to_normal"] + value["suspicious_to_wrong_suspicious"] == value["total_validation_errors"]


@pytest.mark.parametrize("name, expected", [("normal_to_suspicious", 1), ("suspicious_to_normal", 1), ("suspicious_to_wrong_suspicious", 1)])
def test_error_taxonomy_category(metric_fixture, name, expected):
    assert error_taxonomy(metric_fixture[0], metric_fixture[1])[name] == expected


# Confidence mathematics
def test_top_score_calculation():
    top, _ = top_scores_and_margins(np.array([[0.2, 0.7, 0.1], [0.5, 0.3, 0.2]]))
    assert np.allclose(top, [0.7, 0.5])


def test_prediction_margin_calculation():
    _, margin = top_scores_and_margins(np.array([[0.2, 0.7, 0.1], [0.5, 0.3, 0.2]]))
    assert np.allclose(margin, [0.5, 0.2])


def test_fixed_confidence_bins_are_deterministic():
    args = (np.array([0.45, 0.55, 0.95, 1.0]), np.array([1, 0, 1, 1], dtype=bool), [0.0, 0.5, 0.6, 1.0])
    assert confidence_bins(*args) == confidence_bins(*args)


def test_confidence_bin_counts_sum():
    rows, _ = confidence_bins(np.array([0.45, 0.55, 0.95, 1.0]), np.array([1, 0, 1, 1], dtype=bool), [0.0, 0.5, 0.6, 1.0])
    assert sum(item["count"] for item in rows) == 4


def test_ece_known_fixture():
    _, ece = confidence_bins(np.array([0.5, 0.5]), np.array([True, False]), [0.0, 1.0])
    assert ece == pytest.approx(0.0)


def test_high_confidence_errors_sorted_deterministically():
    probabilities = np.array([[0.1, 0.9], [0.2, 0.8], [0.7, 0.3]])
    rows = ranked_samples(np.array(["b", "a", "c"]), np.array([0, 0, 0]), np.array([1, 1, 0]), probabilities, ["N", "S"], 10, True)
    assert [item["sample_id"] for item in rows] == ["b", "a"]


@pytest.mark.parametrize("key", ["correct_top_scores", "incorrect_top_scores", "calibration_bins", "expected_calibration_error"])
def test_real_confidence_analysis_contains_required_field(evaluation_result, key):
    assert key in evaluation_result["confidence"]


# Frozen baseline comparison
@pytest.mark.parametrize("baseline", ["majority_metrics", "linear_softmax_metrics"])
def test_frozen_baseline_metrics_loaded(evaluation_result, baseline):
    assert evaluation_result["baseline_comparison"][baseline]["confusion_matrix"]


def test_baselines_are_not_retrained(evaluation_result):
    assert evaluation_result["baseline_comparison"]["baseline_retrained"] is False


def test_baseline_comparison_uses_validation_only(evaluation_result):
    assert evaluation_result["baseline_comparison"]["partition"] == "validation only"


# Hard negatives and provenance boundaries
def test_hard_negative_fixture():
    records = [{"provenance": {"ground_truth_event_role": "hard_negative"}, "observable": {"event_action": "maintenance"}}]
    value = hard_negative_analysis(records, np.array([0]), ["NORMAL", "SUSPICIOUS"])
    assert value["subtypes"][0]["correct_normal_count"] == 1


def test_provenance_is_analysis_only(evaluation_result):
    assert evaluation_result["hard_negatives"]["provenance_is_model_input"] is False


def test_absent_provenance_is_handled_safely():
    selected = [{"sample_id": "missing", "true_class": "N", "predicted_class": "S"}]
    assert attach_observable_context(selected, [], ["event_action"])[0]["provenance_available"] is False


# Repeated evaluation reproducibility
@pytest.mark.parametrize("key", ["predictions", "probabilities"])
def test_repeated_evaluation_arrays_identical(evaluation_result, key):
    second = evaluate(ROOT)
    assert np.array_equal(evaluation_result[key], second[key])


@pytest.mark.parametrize("key", ["validation_metrics", "error_taxonomy", "confidence"])
def test_repeated_evaluation_diagnostics_identical(evaluation_result, key):
    assert evaluation_result[key] == evaluate(ROOT)[key]


# Locked-partition and generated artifact safeguards
def test_primary_evaluator_source_has_no_locked_matrix_path():
    source = (SOURCE / "evaluator.py").read_text(encoding="utf-8").lower()
    assert "test_matrix_v1" not in source and "data/test" not in source


def test_primary_evaluator_source_has_no_locked_array_names():
    source = (SOURCE / "evaluator.py").read_text(encoding="utf-8").lower()
    assert "x_test" not in source and "y_test" not in source


def test_generated_manifest_keeps_locked_partition_unevaluated():
    manifest = json.loads((OUTPUT / "evaluation_manifest.json").read_text(encoding="utf-8"))
    assert manifest["test_evaluated"] is False


def test_generated_artifacts_contain_no_locked_metrics_or_predictions():
    names = {path.name.lower() for path in OUTPUT.iterdir() if path.is_file()}
    assert not any("test_metric" in name or "test_prediction" in name for name in names)


def test_generated_manifest_records_no_training_or_updates():
    manifest = json.loads((OUTPUT / "evaluation_manifest.json").read_text(encoding="utf-8"))
    assert manifest["training_performed"] is False
    assert manifest["parameter_updates_performed"] is False


# No training code path and from-scratch compliance
def test_evaluation_package_imports_no_training_actions():
    prohibited_modules = {"backward", "optimizer", "trainer"}
    found = []
    for path in SOURCE.glob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            module = node.module if isinstance(node, ast.ImportFrom) else ""
            if module and module.rsplit(".", 1)[-1] in prohibited_modules:
                found.append(module)
    assert not found


@pytest.mark.parametrize("term", ["apply_gradient_descent(", "loss_and_backward(", ".fit(", ".backward("])
def test_no_training_action_call_in_evaluation_source(term):
    source = "\n".join(path.read_text(encoding="utf-8").lower() for path in SOURCE.glob("*.py"))
    assert term not in source


@pytest.mark.parametrize("package", ["sklearn", "tensorflow", "keras", "torch", "jax", "transformers", "openai"])
def test_no_prohibited_framework_import(package):
    found = []
    for path in SOURCE.glob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                roots = [alias.name.split(".", 1)[0] for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                roots = [node.module.split(".", 1)[0]]
            else:
                roots = []
            found.extend(root for root in roots if root == package)
    assert not found


def test_no_pretrained_model_or_external_api_state(evaluation_result):
    manifest = evaluation_result["integrity"]["training_manifest"]
    assert manifest["pretrained_model_used"] is False
    assert manifest["pretrained_weights_used"] is False
    assert manifest["external_AI_used"] is False


# Previous-phase contracts
@pytest.mark.parametrize("phase, path", [
    (1, "docs/SELF_AI_SPECIFICATION.md"),
    (2, "config/feature_schema_v1.json"),
    (3, "data/dataset_manifest.json"),
    (4, "data/processed/processed_manifest_v1.json"),
    (5, "baselines/linear_softmax_v1/weights.npz"),
    (6, "docs/NEURAL_NETWORK_MATHEMATICAL_FOUNDATION.md"),
    (7, "docs/NEURAL_NETWORK_FORWARD_PROPAGATION.md"),
    (8, "docs/BACKPROPAGATION_MATHEMATICS.md"),
    (9, "docs/MFAI_FIRST_TRAINING_REPORT_V1.md"),
])
def test_previous_phase_contract_remains_valid(phase, path):
    assert phase in range(1, 10)
    assert (ROOT / path).is_file()


# Generated Phase 10 acceptance
@pytest.mark.parametrize("name", [
    "validation_metrics.json", "confusion_matrix.json", "per_class_metrics.json",
    "error_taxonomy.json", "confidence_analysis.json", "calibration_bins.json",
    "high_confidence_errors.json", "low_confidence_correct.json",
    "baseline_comparison.json", "subgroup_analysis.json", "shortcut_subset_analysis.json",
    "hard_negative_analysis.json", "feature_error_audit.json", "reproducibility.json",
    "validation_confusion_matrix.png", "per_class_f1.png", "confidence_correct_vs_error.png",
    "confidence_reliability_diagram.png", "baseline_comparison.png",
    "validation_margin_distribution.png", "evaluation_manifest.json",
])
def test_generated_phase10_artifact_exists_and_is_nonempty(name):
    path = OUTPUT / name
    assert path.is_file() and path.stat().st_size > 0


def test_generated_artifact_hashes_verify():
    manifest = json.loads((OUTPUT / "evaluation_manifest.json").read_text(encoding="utf-8"))
    assert all(sha256_file(OUTPUT / name) == digest for name, digest in manifest["evaluation_artifact_hashes"].items())


def test_generated_report_has_required_sections():
    report = (ROOT / "docs/MFAI_VALIDATION_EVALUATION_REPORT_V1.md").read_text(encoding="utf-8")
    assert all(f"## {number}." in report for number in range(1, 20))
    assert "How I can explain Phase 10 to my professor" in report


def test_phase10_research_log_records_pass():
    assert "PHASE 10 STATUS: PASS" in (ROOT / "docs/AI_RESEARCH_LOG.md").read_text(encoding="utf-8")
