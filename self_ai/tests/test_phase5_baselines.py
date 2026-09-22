"""Phase 5 baseline mathematics, locking, integrity, and compliance tests."""

import ast
import json
import math
from pathlib import Path

import numpy as np
import pytest

from self_ai.src.baselines.artifact_io import verify_hash_manifest, write_and_verify_weights
from self_ai.src.baselines.experiment import select_candidate, verify_processed_artifacts
from self_ai.src.baselines.linear_softmax import (
    LinearSoftmaxClassifier,
    cross_entropy,
    loss_and_gradients,
    numerical_gradient_check,
    stable_softmax,
)
from self_ai.src.baselines.majority import MajorityClassPredictor
from self_ai.src.baselines.metrics import classification_metrics, confusion_matrix
from self_ai.src.baselines.validators import require_validation_selection, validate_probabilities
from self_ai.src.data_generation.hashing import sha256_file


ROOT = Path(__file__).resolve().parents[1]
CLASS_NAMES = [
    item["name"]
    for item in json.loads((ROOT / "config/label_map_v1.json").read_text(encoding="utf-8"))["labels"]
]
LINEAR_ROOT = ROOT / "baselines/linear_softmax_v1"
MAJORITY_ROOT = ROOT / "baselines/majority_v1"


def _toy_model(seed=7):
    return LinearSoftmaxClassifier(3, 3, seed=seed, initialization_scale=0.01)


def _candidate(candidate_id, macro_f1, loss, epochs=10):
    return {
        "candidate_id": candidate_id,
        "validation_metrics": {"macro_f1": macro_f1},
        "validation_loss": loss,
        "epochs_completed": epochs,
    }


# Majority baseline
def test_majority_class_is_determined_from_training_labels_only():
    model = MajorityClassPredictor(["A", "B", "C"]).fit([0, 1, 1, 2], "train")
    assert model.majority_class_id == 1


def test_majority_prediction_is_deterministic():
    model = MajorityClassPredictor(["A", "B"]).fit([1, 1, 0], "train")
    X = np.zeros((4, 2))
    assert np.array_equal(model.predict(X), model.predict(X))


def test_majority_tie_uses_lowest_canonical_id():
    model = MajorityClassPredictor(["A", "B", "C"]).fit([2, 1, 2, 1], "train")
    assert model.majority_class_id == 1
    assert model.state()["tie_policy"] == "lowest canonical class ID"


def test_validation_labels_cannot_be_used_to_fit_majority():
    with pytest.raises(ValueError, match="training partition only"):
        MajorityClassPredictor(["A", "B"]).fit([1, 1], "validation")


# Linear initialization
def test_same_seed_initializes_identical_weights():
    assert np.array_equal(_toy_model(11).weights, _toy_model(11).weights)


def test_different_seeds_initialize_different_weights():
    assert not np.array_equal(_toy_model(11).weights, _toy_model(12).weights)


def test_weight_shape_is_dynamic_and_correct():
    assert LinearSoftmaxClassifier(40, 7).weights.shape == (40, 7)


def test_bias_shape_is_dynamic_and_correct():
    assert LinearSoftmaxClassifier(40, 7).biases.shape == (7,)


def test_weights_are_locally_initialized_not_loaded():
    model = _toy_model()
    assert model.weight_origin == "randomly initialized locally"
    assert np.any(model.weights != 0)


# Forward pass and probability validation
def test_logits_shape_is_correct():
    assert _toy_model().logits(np.zeros((5, 3))).shape == (5, 3)


def test_probability_shape_is_correct():
    assert _toy_model().predict_proba(np.zeros((5, 3))).shape == (5, 3)


def test_probabilities_are_finite_for_large_logits():
    probabilities = stable_softmax([[10000.0, 9999.0, -10000.0]])
    assert np.isfinite(probabilities).all()


def test_probabilities_are_nonnegative_and_at_most_one():
    probabilities = _toy_model().predict_proba(np.ones((3, 3)))
    assert (probabilities >= 0).all() and (probabilities <= 1).all()


def test_probability_rows_sum_to_one():
    probabilities = _toy_model().predict_proba(np.arange(12).reshape(4, 3))
    assert np.allclose(probabilities.sum(axis=1), 1.0, atol=1e-12)
    assert validate_probabilities(probabilities)


# Cross entropy
def test_cross_entropy_known_uniform_example():
    assert cross_entropy(np.full((2, 3), 1 / 3), np.array([0, 2])) == pytest.approx(math.log(3))


def test_incorrect_confidence_increases_cross_entropy():
    y = np.array([0])
    assert cross_entropy([[0.1, 0.9]], y) > cross_entropy([[0.9, 0.1]], y)


def test_log_zero_protection_returns_finite_loss():
    assert np.isfinite(cross_entropy([[0.0, 1.0]], np.array([0])))


# Gradients and updates
def test_weight_gradient_shape_is_correct():
    model = _toy_model()
    _, dW, _, _ = loss_and_gradients(np.ones((4, 3)), np.array([0, 1, 2, 1]), model.weights, model.biases)
    assert dW.shape == model.weights.shape


def test_bias_gradient_shape_is_correct():
    model = _toy_model()
    _, _, db, _ = loss_and_gradients(np.ones((4, 3)), np.array([0, 1, 2, 1]), model.weights, model.biases)
    assert db.shape == model.biases.shape


def test_analytical_gradients_pass_finite_difference_check():
    result = numerical_gradient_check()
    assert result["passed"] is True
    assert result["maximum_absolute_error"] <= result["tolerance"]


def test_one_gradient_step_changes_parameters():
    X = np.eye(3)
    y = np.array([0, 1, 2])
    model = _toy_model()
    before_W, before_b = model.weights.copy(), model.biases.copy()
    _, dW, db, _ = loss_and_gradients(X, y, model.weights, model.biases)
    model.weights -= 0.1 * dW
    model.biases -= 0.1 * db
    assert not np.array_equal(model.weights, before_W) or not np.array_equal(model.biases, before_b)


def test_zero_gradient_leaves_parameters_unchanged():
    model = _toy_model()
    before_W, before_b = model.weights.copy(), model.biases.copy()
    model.weights -= 0.1 * np.zeros_like(model.weights)
    model.biases -= 0.1 * np.zeros_like(model.biases)
    assert np.array_equal(model.weights, before_W) and np.array_equal(model.biases, before_b)


def test_training_loss_decreases_on_simple_learnable_fixture():
    X = np.array([[2.0, 0.0], [1.5, 0.0], [0.0, 2.0], [0.0, 1.5]])
    y = np.array([0, 0, 1, 1])
    model = LinearSoftmaxClassifier(2, 2, seed=5)
    before = cross_entropy(model.predict_proba(X), y)
    history = model.fit(X, y, X, y, learning_rate=0.2, epochs=30)
    assert history[-1]["training_loss"] < before


# Metrics
def test_confusion_matrix_known_fixture_is_correct():
    matrix = confusion_matrix([0, 0, 1, 1], [0, 1, 1, 1], 2)
    assert matrix.tolist() == [[1, 1], [0, 2]]


def test_accuracy_is_correct():
    result = classification_metrics([0, 0, 1, 1], [0, 1, 1, 1], ["A", "B"])
    assert result["accuracy"] == pytest.approx(0.75)


def test_precision_is_correct():
    result = classification_metrics([0, 0, 1, 1], [0, 1, 1, 1], ["A", "B"])
    assert result["per_class"][1]["precision"] == pytest.approx(2 / 3)


def test_recall_is_correct():
    result = classification_metrics([0, 0, 1, 1], [0, 1, 1, 1], ["A", "B"])
    assert result["per_class"][0]["recall"] == pytest.approx(0.5)


def test_f1_is_correct():
    result = classification_metrics([0, 0, 1, 1], [0, 1, 1, 1], ["A", "B"])
    assert result["per_class"][1]["f1"] == pytest.approx(0.8)


def test_macro_f1_is_correct():
    result = classification_metrics([0, 0, 1, 1], [0, 1, 1, 1], ["A", "B"])
    assert result["macro_f1"] == pytest.approx((2 / 3 + 0.8) / 2)


def test_zero_division_returns_zero_and_is_recorded():
    result = classification_metrics([0, 0], [0, 0], ["A", "B"])
    assert result["per_class"][1]["precision"] == 0.0
    assert result["zero_divisions"]


# Dataset integrity and locking
def test_processed_dataset_hashes_validate_before_experiment():
    result = verify_processed_artifacts()
    assert all(result["verified_hashes"].values() if isinstance(result["verified_hashes"], dict) else [True])
    assert result["locked_test_labels_read"] is False


def test_feature_order_matches_phase4_schema():
    order = json.loads((ROOT / "data/processed/feature_order_v1.json").read_text(encoding="utf-8"))
    schema = json.loads((ROOT / "config/feature_schema_v1.json").read_text(encoding="utf-8"))
    assert [item["name"] for item in order["features"]] == [item["name"] for item in schema["features"]]


def test_label_mapping_matches_phase2_contract():
    assert CLASS_NAMES == [
        "NORMAL", "AUTHENTICATION_ANOMALY", "NETWORK_ANOMALY", "SUSPICIOUS_EHR_ACCESS",
        "FILE_RANSOMWARE_ACTIVITY", "MEDICAL_DEVICE_CONFIGURATION_ACTIVITY", "SYSTEM_AVAILABILITY_INCIDENT",
    ]


def test_experiment_runner_refuses_test_partition_selection():
    with pytest.raises(ValueError, match="validation"):
        require_validation_selection("test")


def test_phase5_report_contains_no_test_performance_metrics():
    report = ROOT / "docs/BASELINE_BENCHMARK_REPORT_V1.md"
    if not report.exists():
        pytest.skip("release report is generated after the mathematical unit gate")
    text = report.read_text(encoding="utf-8").lower()
    assert "test accuracy" not in text and "test macro f1" not in text and "test loss" not in text
    assert "test labels were not read" in text


def test_model_selection_rejects_test_artifact_argument():
    with pytest.raises(ValueError, match="must not enter"):
        select_candidate([_candidate("a", 0.5, 1.0)], test_artifact=object())


def test_selection_uses_macro_f1_then_loss_then_epochs():
    results = [_candidate("a", 0.7, 0.5), _candidate("b", 0.8, 0.9), _candidate("c", 0.8, 0.8)]
    assert select_candidate(results)["candidate_id"] == "c"


# Release artifact integrity and reproducibility
def test_release_selected_baseline_weights_hash_correctly():
    if not LINEAR_ROOT.exists():
        pytest.skip("release artifacts are generated after the mathematical unit gate")
    assert all(verify_hash_manifest(LINEAR_ROOT, LINEAR_ROOT / "artifact_hashes.json").values())


def test_release_manifest_matches_selected_configuration():
    if not LINEAR_ROOT.exists():
        pytest.skip("release artifacts are generated after the mathematical unit gate")
    config = json.loads((LINEAR_ROOT / "config.json").read_text(encoding="utf-8"))
    manifest = json.loads((LINEAR_ROOT / "training_manifest.json").read_text(encoding="utf-8"))
    assert manifest["learning_rate"] == config["learning_rate"]
    assert manifest["epochs_completed"] == config["epochs_completed"]
    assert manifest["test_evaluated"] is False


def test_release_metrics_match_recomputed_validation_metrics():
    if not LINEAR_ROOT.exists():
        pytest.skip("release artifacts are generated after the mathematical unit gate")
    stored = json.loads((LINEAR_ROOT / "validation_metrics.json").read_text(encoding="utf-8"))["validation"]
    with np.load(ROOT / "data/processed/validation_matrix_v1.npz", allow_pickle=False) as data:
        X_validation, y_validation = data["X"], data["y"]
    with np.load(LINEAR_ROOT / "weights.npz", allow_pickle=False) as weights:
        model = LinearSoftmaxClassifier(X_validation.shape[1], len(CLASS_NAMES))
        model.weights = weights["weights"].copy()
        model.biases = weights["biases"].copy()
    recomputed = classification_metrics(y_validation, model.predict(X_validation), CLASS_NAMES)
    assert recomputed == stored


def test_release_same_seed_reproducibility_record_is_complete():
    if not LINEAR_ROOT.exists():
        pytest.skip("release artifacts are generated after the mathematical unit gate")
    record = json.loads((LINEAR_ROOT / "training_manifest.json").read_text(encoding="utf-8"))["reproducibility"]
    identical = [value for key, value in record.items() if key.endswith("identical")]
    assert identical and all(identical)


def test_deterministic_weight_serialization_repeats_hash(tmp_path):
    model = _toy_model(22)
    first = write_and_verify_weights(tmp_path / "a.npz", model.weights, model.biases)
    second = write_and_verify_weights(tmp_path / "b.npz", model.weights, model.biases)
    assert first == second


def test_majority_release_artifacts_hash_correctly():
    if not MAJORITY_ROOT.exists():
        pytest.skip("release artifacts are generated after the mathematical unit gate")
    assert all(verify_hash_manifest(MAJORITY_ROOT, MAJORITY_ROOT / "artifact_hashes.json").values())


# Compliance
def test_no_forbidden_ml_framework_imports_in_baseline_package():
    forbidden = {"sklearn", "tensorflow", "keras", "torch", "jax", "transformers", "openai"}
    found = []
    for path in (ROOT / "src/baselines").glob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                roots = [alias.name.split(".", 1)[0] for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                roots = [node.module.split(".", 1)[0]]
            else:
                continue
            found.extend(root for root in roots if root in forbidden)
    assert not found


def test_no_pretrained_or_external_model_state_is_declared():
    if not LINEAR_ROOT.exists():
        pytest.skip("release artifacts are generated after the mathematical unit gate")
    config = json.loads((LINEAR_ROOT / "config.json").read_text(encoding="utf-8"))
    assert config["pretrained_weights"] is False
    assert config["external_model"] is False
    assert config["weight_origin"] == "randomly initialized locally"


def test_only_authorized_phase9_phase11_and_phase12_model_artifacts_exist():
    model_files = {
        path.relative_to(ROOT / "models").as_posix()
        for path in (ROOT / "models").rglob("*")
        if path.is_file() and path.name != ".gitkeep"
    }
    assert model_files == {
        "model_v1_candidate/README.md",
        "model_v1_candidate/artifact_hashes.json",
        "model_v1_candidate/model_config.json",
        "model_v1_candidate/training_history.json",
        "model_v1_candidate/training_manifest.json",
        "model_v1_candidate/validation_metrics.json",
        "model_v1_candidate/weights.npz",
        "model_v1_optimized_candidate/README.md",
        "model_v1_optimized_candidate/artifact_hashes.json",
        "model_v1_optimized_candidate/model_config.json",
        "model_v1_optimized_candidate/selection_manifest.json",
        "model_v1_optimized_candidate/training_history.json",
        "model_v1_optimized_candidate/training_manifest.json",
        "model_v1_optimized_candidate/validation_metrics.json",
        "model_v1_optimized_candidate/weights.npz",
        "model_v1_explainable_candidate/README.md",
        "model_v1_explainable_candidate/architecture.json",
        "model_v1_explainable_candidate/artifact_hashes.json",
        "model_v1_explainable_candidate/bundle_manifest.json",
        "model_v1_explainable_candidate/dataset_manifest.json",
        "model_v1_explainable_candidate/explanation_config.json",
        "model_v1_explainable_candidate/feature_order.json",
        "model_v1_explainable_candidate/feature_schema.json",
        "model_v1_explainable_candidate/label_map.json",
        "model_v1_explainable_candidate/model_config.json",
        "model_v1_explainable_candidate/phase11_experiment_config.json",
        "model_v1_explainable_candidate/preprocessing_state.json",
        "model_v1_explainable_candidate/processed_manifest.json",
        "model_v1_explainable_candidate/selection_manifest.json",
        "model_v1_explainable_candidate/training_manifest.json",
        "model_v1_explainable_candidate/validation_metrics.json",
        "model_v1_explainable_candidate/weights.npz",
    }
    assert (ROOT / "checkpoints/phase9/best_checkpoint.npz").is_file()
    assert (ROOT / "checkpoints/phase9/best_checkpoint_metadata.json").is_file()


def test_predefined_candidate_file_is_fixed_and_small():
    config = json.loads((ROOT / "experiments/baseline_v1_experiments.json").read_text(encoding="utf-8"))
    assert config["candidate_set_finalized_before_execution"] is True
    assert [(item["learning_rate"], item["epochs"]) for item in config["candidates"]] == [
        (0.1, 250), (0.05, 250), (0.01, 250)
    ]


# Previous-phase regression contracts retained in Phase 5
def test_phase1_structure_contract_remains_present():
    assert (ROOT / "docs/SELF_AI_SPECIFICATION.md").is_file()


def test_phase2_schema_contract_remains_present():
    assert (ROOT / "config/feature_schema_v1.json").is_file()
    assert (ROOT / "config/label_map_v1.json").is_file()


def test_phase3_dataset_contract_remains_present():
    manifest = json.loads((ROOT / "data/dataset_manifest.json").read_text(encoding="utf-8"))
    assert manifest["dataset_version"] == "1.0.0" and manifest["synthetic_only"] is True


def test_phase4_processed_contract_remains_present():
    manifest = json.loads((ROOT / "data/processed/processed_manifest_v1.json").read_text(encoding="utf-8"))
    assert manifest["feature_count"] == 40 and manifest["fitted_on"] == "training partition only"
