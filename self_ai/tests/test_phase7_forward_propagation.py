"""Phase 7 stable softmax, complete forward path, prediction, and boundary tests."""

import ast
import hashlib
import json
from pathlib import Path

import numpy as np
import pytest

from self_ai.src.neural_network.architecture import (
    DenseLayerSpec,
    NeuralArchitecture,
    load_canonical_architecture,
)
from self_ai.src.neural_network.diagnostics import build_forward_diagnostic
from self_ai.src.neural_network.exceptions import (
    NumericalValidationError,
    ProbabilityValidationError,
    ShapeValidationError,
    TensorValidationError,
)
from self_ai.src.neural_network.forward import forward_shape_trace
from self_ai.src.neural_network.network import MFAINetwork
from self_ai.src.neural_network.parameters import DenseParameters
from self_ai.src.neural_network.prediction import (
    CanonicalLabelMap,
    load_label_map,
    predictions_from_probabilities,
)
from self_ai.src.neural_network.softmax import stable_softmax, validate_probabilities


ROOT = Path(__file__).resolve().parents[1]
NEURAL_SOURCE = ROOT / "src/neural_network"
LABEL_MAP_PATH = ROOT / "config/label_map_v1.json"
DIAGNOSTIC_PATH = ROOT / "metrics/neural_forward_v1_diagnostic.json"
BASELINE_ROOT = ROOT / "baselines/linear_softmax_v1"
SEED = 260816


@pytest.fixture(scope="module")
def architecture():
    return load_canonical_architecture()


@pytest.fixture(scope="module")
def network():
    return MFAINetwork.from_canonical(seed=SEED)


@pytest.fixture(scope="module")
def canonical_labels():
    return load_label_map(LABEL_MAP_PATH)


@pytest.fixture(scope="module")
def real_training_batch():
    with np.load(ROOT / "data/processed/train_matrix_v1.npz", allow_pickle=False) as artifact:
        return artifact["X"][:5].copy()


@pytest.fixture(scope="module")
def manual_network():
    tiny_architecture = NeuralArchitecture(
        name="Manual forward fixture",
        version="fixture-1",
        input_features=2,
        output_classes=2,
        layers=(
            DenseLayerSpec("dense_hidden", 2, 2, "relu"),
            DenseLayerSpec("dense_output", 2, 2, None),
        ),
        numerical_dtype="float64",
        feature_schema_version="fixture",
        label_map_version="fixture",
    )
    parameters = (
        DenseParameters(
            weights=np.array([[1.0, -2.0], [1.0, -1.0]]),
            biases=np.array([0.0, 0.0]),
            input_size=2,
            output_size=2,
            layer_name="dense_hidden",
        ),
        DenseParameters(
            weights=np.array([[1.0, 2.0], [-1.0, 1.0]]),
            biases=np.array([0.5, -0.5]),
            input_size=2,
            output_size=2,
            layer_name="dense_output",
        ),
    )
    return MFAINetwork(
        architecture=tiny_architecture,
        parameters=parameters,
        initialization_seed=0,
        label_map=CanonicalLabelMap("fixture", ("FIRST", "SECOND")),
    )


def _sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


# Phase gate
def test_phase6_architecture_exists_and_is_valid(architecture):
    log = (ROOT / "docs/AI_RESEARCH_LOG.md").read_text(encoding="utf-8")
    assert architecture.version == "1.0.0"
    assert "PHASE 6 STATUS: PASS" in log


# Stable softmax
def test_softmax_output_shape_is_preserved():
    logits = np.arange(21, dtype=np.float64).reshape(3, 7)
    assert stable_softmax(logits).shape == logits.shape


def test_softmax_probabilities_are_nonnegative():
    assert (stable_softmax([[-4.0, 0.0, 9.0]]) >= 0.0).all()


def test_softmax_probabilities_do_not_exceed_one():
    assert (stable_softmax([[-4.0, 0.0, 9.0]]) <= 1.0).all()


def test_softmax_rows_sum_to_one():
    probabilities = stable_softmax([[1.0, 2.0, 3.0], [-2.0, 0.0, 4.0]])
    np.testing.assert_allclose(probabilities.sum(axis=1), 1.0, atol=1e-12, rtol=0.0)


def test_large_positive_logits_remain_finite():
    probabilities = stable_softmax([[1000.0, 1001.0, 1002.0]])
    assert np.isfinite(probabilities).all()


def test_large_negative_logits_remain_finite():
    probabilities = stable_softmax([[-1002.0, -1001.0, -1000.0]])
    assert np.isfinite(probabilities).all()


def test_softmax_is_shift_invariant():
    first = stable_softmax([[1.0, 2.0, 3.0]])
    shifted = stable_softmax([[101.0, 102.0, 103.0]])
    np.testing.assert_allclose(first, shifted, atol=1e-15, rtol=0.0)


def test_softmax_rejects_malformed_rank():
    with pytest.raises(ShapeValidationError, match="two-dimensional"):
        stable_softmax([1.0, 2.0, 3.0])


def test_softmax_rejects_nan():
    with pytest.raises(NumericalValidationError, match="finite"):
        stable_softmax([[1.0, np.nan]])


def test_softmax_rejects_infinity():
    with pytest.raises(NumericalValidationError, match="finite"):
        stable_softmax([[1.0, np.inf]])


def test_softmax_rejects_empty_input():
    with pytest.raises(ShapeValidationError, match="at least one row"):
        stable_softmax(np.empty((0, 7)))


def test_softmax_rejects_wrong_expected_width():
    with pytest.raises(ShapeValidationError, match="expected width"):
        stable_softmax([[1.0, 2.0, 3.0]], expected_width=7)


def test_identical_logits_produce_uniform_probabilities():
    np.testing.assert_allclose(stable_softmax([[5.0, 5.0, 5.0]]), [[1 / 3, 1 / 3, 1 / 3]])


def test_probability_validator_rejects_invalid_range():
    with pytest.raises(ProbabilityValidationError, match="within"):
        validate_probabilities([[1.1, -0.1]])


def test_probability_validator_rejects_invalid_sum():
    with pytest.raises(ProbabilityValidationError, match="sum to one"):
        validate_probabilities([[0.2, 0.2]])


# Complete canonical forward pass
def test_forward_logits_shape_is_correct(network):
    assert network.forward(np.zeros((4, 40))).logits.shape == (4, 7)


def test_forward_probability_shape_is_correct(network):
    assert network.forward(np.zeros((4, 40))).probabilities.shape == (4, 7)


def test_dense1_intermediate_shape_is_correct(network):
    result = network.forward(np.zeros((3, 40)), include_cache=True)
    assert result.cache.layers[0].pre_activation.shape == (3, 32)


def test_relu1_intermediate_shape_is_correct(network):
    result = network.forward(np.zeros((3, 40)), include_cache=True)
    assert result.cache.layers[0].output.shape == (3, 32)


def test_dense2_intermediate_shape_is_correct(network):
    result = network.forward(np.zeros((3, 40)), include_cache=True)
    assert result.cache.layers[1].pre_activation.shape == (3, 16)


def test_relu2_intermediate_shape_is_correct(network):
    result = network.forward(np.zeros((3, 40)), include_cache=True)
    assert result.cache.layers[1].output.shape == (3, 16)


def test_final_output_width_matches_canonical_class_count(network):
    result = network.forward(np.zeros((2, 40)))
    assert result.logits.shape[1] == len(network.label_map.names) == 7


def test_shape_trace_matches_architecture(network):
    assert network.trace_shapes(np.zeros((5, 40))) == {
        "input": [5, 40],
        "dense_1": [5, 32],
        "relu_1": [5, 32],
        "dense_2": [5, 16],
        "relu_2": [5, 16],
        "dense_output": [5, 7],
        "softmax": [5, 7],
    }


def test_shape_trace_requires_explicit_cache(network):
    with pytest.raises(Exception, match="include_cache"):
        forward_shape_trace(network.forward(np.zeros((1, 40))))


# Tiny independently verifiable complete fixture
def test_manual_fixture_z1_matches_expected(manual_network):
    result = manual_network.forward([[1.0, 2.0]], include_cache=True)
    np.testing.assert_array_equal(result.cache.layers[0].pre_activation, [[3.0, -4.0]])


def test_manual_fixture_a1_matches_expected(manual_network):
    result = manual_network.forward([[1.0, 2.0]], include_cache=True)
    np.testing.assert_array_equal(result.cache.layers[0].output, [[3.0, 0.0]])


def test_manual_fixture_logits_match_expected(manual_network):
    result = manual_network.forward([[1.0, 2.0]])
    np.testing.assert_array_equal(result.logits, [[3.5, 5.5]])


def test_manual_fixture_softmax_matches_expected(manual_network):
    result = manual_network.forward([[1.0, 2.0]])
    expected = np.array([[0.11920292202211755, 0.8807970779778823]])
    np.testing.assert_allclose(result.probabilities, expected, atol=1e-15, rtol=0.0)


# Prediction and canonical label mapping
def test_argmax_returns_correct_known_class_id(canonical_labels):
    probabilities = [[0.05, 0.10, 0.65, 0.05, 0.05, 0.05, 0.05]]
    prediction = predictions_from_probabilities(
        probabilities, canonical_labels, architecture_version="1.0.0"
    )[0]
    assert prediction.predicted_class_id == 2


def test_class_id_maps_to_canonical_label_name(canonical_labels):
    probabilities = [[0.05, 0.10, 0.65, 0.05, 0.05, 0.05, 0.05]]
    prediction = predictions_from_probabilities(
        probabilities, canonical_labels, architecture_version="1.0.0"
    )[0]
    assert prediction.predicted_class_name == "NETWORK_ANOMALY"


def test_batch_prediction_preserves_row_order(canonical_labels):
    probabilities = np.eye(7)[[3, 1, 6]]
    predictions = predictions_from_probabilities(
        probabilities, canonical_labels, architecture_version="1.0.0"
    )
    assert [item.predicted_class_id for item in predictions] == [3, 1, 6]


def test_argmax_tie_uses_first_canonical_id(canonical_labels):
    probabilities = [[0.5, 0.5, 0.0, 0.0, 0.0, 0.0, 0.0]]
    prediction = predictions_from_probabilities(
        probabilities, canonical_labels, architecture_version="1.0.0"
    )[0]
    assert prediction.predicted_class_id == 0


def test_predicted_class_ids_are_valid(network):
    predictions = network.predict(np.arange(120, dtype=np.float64).reshape(3, 40) / 120.0)
    assert all(0 <= item.predicted_class_id < 7 for item in predictions)


def test_prediction_contract_is_explicitly_untrained(network):
    value = network.predict(np.zeros((1, 40)))[0].as_dict()
    assert value["trained"] is False
    assert "UNTRAINED" in value["score_interpretation"]
    assert "confidence" not in value
    assert set(value["probabilities"]) == set(network.label_map.names)


def test_network_itself_is_explicitly_untrained(network):
    assert network.trained is False


# Input validation
def test_correct_n_by_40_input_is_accepted(network):
    assert network.forward(np.ones((2, 40))).logits.shape == (2, 7)


def test_wrong_feature_width_is_rejected(network):
    with pytest.raises(ShapeValidationError, match="expected width"):
        network.forward(np.ones((2, 39)))


def test_empty_batch_is_rejected(network):
    with pytest.raises(ShapeValidationError, match="at least one row"):
        network.forward(np.empty((0, 40)))


def test_nan_input_is_rejected(network):
    fixture = np.zeros((1, 40))
    fixture[0, 0] = np.nan
    with pytest.raises(NumericalValidationError, match="finite"):
        network.forward(fixture)


def test_infinite_input_is_rejected(network):
    fixture = np.zeros((1, 40))
    fixture[0, 0] = np.inf
    with pytest.raises(NumericalValidationError, match="finite"):
        network.forward(fixture)


def test_one_dimensional_input_is_rejected_without_ambiguous_broadcast(network):
    with pytest.raises(ShapeValidationError, match="two-dimensional"):
        network.forward(np.zeros(40))


def test_nonnumeric_input_is_rejected(network):
    with pytest.raises(TensorValidationError, match="numeric"):
        network.forward([["x"] * 40])


def test_extra_feature_is_not_silently_truncated(network):
    with pytest.raises(ShapeValidationError, match="expected width"):
        network.forward(np.zeros((1, 41)))


# Reproducibility
def test_same_seed_and_input_give_identical_logits():
    X = np.arange(80, dtype=np.float64).reshape(2, 40) / 80.0
    first = MFAINetwork.from_canonical(seed=SEED).forward(X)
    second = MFAINetwork.from_canonical(seed=SEED).forward(X)
    assert np.array_equal(first.logits, second.logits)


def test_same_seed_and_input_give_identical_probabilities():
    X = np.arange(80, dtype=np.float64).reshape(2, 40) / 80.0
    first = MFAINetwork.from_canonical(seed=SEED).forward(X)
    second = MFAINetwork.from_canonical(seed=SEED).forward(X)
    assert np.array_equal(first.probabilities, second.probabilities)


def test_same_seed_and_input_give_identical_predictions():
    X = np.arange(80, dtype=np.float64).reshape(2, 40) / 80.0
    first = MFAINetwork.from_canonical(seed=SEED).predict(X)
    second = MFAINetwork.from_canonical(seed=SEED).predict(X)
    assert first == second


def test_different_seed_changes_logits():
    X = np.arange(80, dtype=np.float64).reshape(2, 40) / 80.0
    first = MFAINetwork.from_canonical(seed=SEED).forward(X)
    second = MFAINetwork.from_canonical(seed=SEED + 1).forward(X)
    assert not np.array_equal(first.logits, second.logits)


# Immutability
def test_forward_does_not_modify_weights(network):
    before = [item.weights.copy() for item in network.parameters]
    network.forward(np.ones((2, 40)))
    assert all(np.array_equal(saved, item.weights) for saved, item in zip(before, network.parameters, strict=True))


def test_forward_does_not_modify_biases(network):
    before = [item.biases.copy() for item in network.parameters]
    network.forward(np.ones((2, 40)))
    assert all(np.array_equal(saved, item.biases) for saved, item in zip(before, network.parameters, strict=True))


def test_forward_does_not_modify_input(network):
    X = np.arange(80, dtype=np.float64).reshape(2, 40)
    before = X.copy()
    network.forward(X)
    assert np.array_equal(X, before)


# Real processed-training X smoke test: y is never opened.
def test_real_training_batch_forward_succeeds(network, real_training_batch):
    assert network.forward(real_training_batch).logits.shape == (5, 7)


def test_real_training_batch_logits_are_finite(network, real_training_batch):
    assert np.isfinite(network.forward(real_training_batch).logits).all()


def test_real_training_batch_probabilities_sum_to_one(network, real_training_batch):
    probabilities = network.forward(real_training_batch).probabilities
    np.testing.assert_allclose(probabilities.sum(axis=1), 1.0, atol=1e-12, rtol=0.0)


def test_forward_diagnostic_rebuild_matches_stored(network, real_training_batch):
    rebuilt = build_forward_diagnostic(
        network,
        real_training_batch,
        sample_source="first 5 rows of Phase 4 X_train; labels not read",
    )
    stored = json.loads(DIAGNOSTIC_PATH.read_text(encoding="utf-8"))
    assert rebuilt == stored
    assert stored["performance_metrics_calculated"] is False
    assert stored["locked_test_used"] is False


# No training, prohibited frameworks, or baseline state
def test_no_neural_optimizer_exists():
    assert not (NEURAL_SOURCE / "optimizer.py").exists()
    assert not (NEURAL_SOURCE / "optimizers.py").exists()


def test_no_neural_training_or_backward_api_exists():
    prohibited = {"fit", "train", "backward", "cross_entropy", "update_parameters"}
    definitions = set()
    for path in NEURAL_SOURCE.glob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        definitions.update(
            node.name for node in ast.walk(tree) if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        )
    assert not definitions.intersection(prohibited)


def test_forward_source_has_no_in_place_parameter_update():
    for filename in ("forward.py", "network.py", "softmax.py", "prediction.py"):
        tree = ast.parse((NEURAL_SOURCE / filename).read_text(encoding="utf-8"), filename=filename)
        parameter_updates = [
            node
            for node in ast.walk(tree)
            if isinstance(node, ast.AugAssign)
            and isinstance(node.target, ast.Attribute)
            and node.target.attr in {"weights", "biases"}
        ]
        assert not parameter_updates


def test_phase9_neural_checkpoint_exists_outside_forward_package():
    assert (ROOT / "checkpoints/phase9/best_checkpoint.npz").is_file()
    assert (ROOT / "checkpoints/phase9/best_checkpoint_metadata.json").is_file()


def test_phase9_trained_mfai_candidate_exists_outside_forward_package():
    assert (ROOT / "models/model_v1_candidate/weights.npz").is_file()
    assert (ROOT / "models/model_v1_candidate/training_manifest.json").is_file()


def test_neural_training_histories_exist_only_in_authorized_candidate_bundles():
    assert set((ROOT / "models").rglob("*training*history*")) == {
        ROOT / "models/model_v1_candidate/training_history.json",
        ROOT / "models/model_v1_optimized_candidate/training_history.json",
    }
    assert not list((ROOT / "checkpoints").rglob("*training*history*"))
    assert not list((ROOT / "metrics").glob("neural*training*history*"))


def test_no_prohibited_framework_imports_in_neural_package():
    forbidden = {"tensorflow", "keras", "torch", "jax", "sklearn", "transformers", "openai"}
    found = []
    for path in NEURAL_SOURCE.glob("*.py"):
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


def test_no_prohibited_framework_dependencies():
    requirements = (ROOT / "requirements.txt").read_text(encoding="utf-8").lower()
    assert not any(name in requirements for name in ("tensorflow", "keras", "torch", "jax", "sklearn"))


def test_no_baseline_import_in_neural_package():
    assert "self_ai.src.baselines" not in "\n".join(
        path.read_text(encoding="utf-8") for path in NEURAL_SOURCE.glob("*.py")
    )


def test_phase5_baseline_weights_remain_frozen():
    declared = json.loads((BASELINE_ROOT / "artifact_hashes.json").read_text(encoding="utf-8"))
    assert _sha256(BASELINE_ROOT / "weights.npz") == declared["sha256"]["weights.npz"]


def test_architecture_records_forward_and_phase9_training_lifecycle():
    config = json.loads((ROOT / "config/neural_architecture_v1.json").read_text(encoding="utf-8"))
    assert config["complete_forward_network_assembled"] is True
    assert config["stable_softmax_implemented"] is True
    assert config["training_performed"] is True


def test_forward_document_warns_random_predictions_are_meaningless():
    document = (ROOT / "docs/NEURAL_NETWORK_FORWARD_PROPAGATION.md").read_text(encoding="utf-8")
    assert "How I can explain Phase 7 to my professor" in document
    assert "no learned forensic meaning" in document.lower()
    assert "not calibrated confidence" in document.lower()


def test_readme_records_phase7_as_historical_untrained_status():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "Phase 7 established the following historical forward-only milestone" in readme
    assert "At that milestone its parameters remained randomly initialized" in readme


def test_phase7_research_log_entry_is_complete():
    log = (ROOT / "docs/AI_RESEARCH_LOG.md").read_text(encoding="utf-8")
    assert "Phase 7 — Complete From-Scratch Forward Propagation" in log
    assert "Complete forward propagation implemented: YES" in log
    assert "PHASE 7 STATUS: PASS" in log


# Previous phase contracts remain present; full suites are rerun separately.
def test_phase1_contract_remains_present():
    assert (ROOT / "docs/SELF_AI_SPECIFICATION.md").is_file()


def test_phase2_contract_remains_present():
    assert (ROOT / "config/feature_schema_v1.json").is_file()
    assert LABEL_MAP_PATH.is_file()


def test_phase3_contract_remains_present():
    manifest = json.loads((ROOT / "data/dataset_manifest.json").read_text(encoding="utf-8"))
    assert manifest["synthetic_only"] is True


def test_phase4_contract_remains_present():
    manifest = json.loads((ROOT / "data/processed/processed_manifest_v1.json").read_text(encoding="utf-8"))
    assert manifest["feature_count"] == 40


def test_phase5_contract_remains_present():
    assert (BASELINE_ROOT / "weights.npz").is_file()


def test_phase6_contract_remains_present():
    assert (ROOT / "docs/NEURAL_NETWORK_MATHEMATICAL_FOUNDATION.md").is_file()
    assert (ROOT / "metrics/neural_architecture_v1_diagnostic.json").is_file()
