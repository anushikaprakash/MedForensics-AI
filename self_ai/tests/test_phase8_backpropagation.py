"""Phase 8 from-scratch loss, analytical backpropagation, and gradient checks."""

import ast
import json
from pathlib import Path

import numpy as np
import pytest

from self_ai.src.neural_network.activations import relu_backward
from self_ai.src.neural_network.architecture import (
    DenseLayerSpec,
    NeuralArchitecture,
    load_canonical_architecture,
)
from self_ai.src.neural_network.backward import backward_propagation, loss_and_backward
from self_ai.src.neural_network.dense import dense_backward
from self_ai.src.neural_network.diagnostics import build_backpropagation_diagnostic
from self_ai.src.neural_network.exceptions import (
    ForwardValidationError,
    GradientCheckError,
    GradientValidationError,
    NumericalValidationError,
    ProbabilityValidationError,
    ShapeValidationError,
    TargetValidationError,
)
from self_ai.src.neural_network.gradient_check import (
    GRADIENT_CHECK_EPSILON,
    GRADIENT_CHECK_TOLERANCE,
    directional_sanity_check,
    numerical_gradient_check,
)
from self_ai.src.neural_network.gradients import GradientSet, LayerGradients
from self_ai.src.neural_network.initializers import initialize_architecture_parameters
from self_ai.src.neural_network.losses import (
    LOSS_EPSILON,
    categorical_cross_entropy,
    one_hot_targets,
    softmax_cross_entropy_gradient,
)
from self_ai.src.neural_network.network import MFAINetwork
from self_ai.src.neural_network.parameters import DenseParameters
from self_ai.src.neural_network.prediction import CanonicalLabelMap
from self_ai.src.neural_network.softmax import stable_softmax


ROOT = Path(__file__).resolve().parents[1]
NEURAL_SOURCE = ROOT / "src/neural_network"
DIAGNOSTIC_PATH = ROOT / "metrics/backpropagation_v1_diagnostic.json"
TOY_SEED = 260817
FULL_SEED = 260816


@pytest.fixture(scope="module")
def toy_architecture():
    return NeuralArchitecture(
        name="Phase 8 gradient fixture",
        version="phase8-fixture-v1",
        input_features=3,
        output_classes=2,
        layers=(
            DenseLayerSpec("dense_1", 3, 4, "relu"),
            DenseLayerSpec("dense_2", 4, 3, "relu"),
            DenseLayerSpec("dense_output", 3, 2, None),
        ),
        numerical_dtype="float64",
        feature_schema_version="fixture-v1",
        label_map_version="fixture-v1",
    )


@pytest.fixture(scope="module")
def toy_network(toy_architecture):
    return MFAINetwork(
        architecture=toy_architecture,
        parameters=initialize_architecture_parameters(toy_architecture, seed=TOY_SEED),
        initialization_seed=TOY_SEED,
        label_map=CanonicalLabelMap("fixture-v1", ("FIRST", "SECOND")),
    )


@pytest.fixture(scope="module")
def toy_batch():
    return (
        np.array(
            [[0.6, -1.2, 0.8], [-0.7, 0.9, 1.1], [1.3, 0.4, -0.5]],
            dtype=np.float64,
        ),
        np.array([0, 1, 0], dtype=np.int64),
    )


@pytest.fixture(scope="module")
def toy_result(toy_network, toy_batch):
    return loss_and_backward(toy_network, *toy_batch)


@pytest.fixture(scope="module")
def gradient_report(toy_network, toy_batch):
    return numerical_gradient_check(toy_network, *toy_batch)


@pytest.fixture(scope="module")
def full_network():
    return MFAINetwork.from_canonical(seed=FULL_SEED)


@pytest.fixture(scope="module")
def training_batch():
    with np.load(ROOT / "data/processed/train_matrix_v1.npz", allow_pickle=False) as artifact:
        return artifact["X"][:8].copy(), artifact["y"][:8].copy()


@pytest.fixture(scope="module")
def full_result(full_network, training_batch):
    return loss_and_backward(full_network, *training_batch)


@pytest.fixture(scope="module")
def dense_fixture():
    parameters = DenseParameters(
        weights=np.array([[5.0, 6.0], [7.0, 8.0]]),
        biases=np.array([0.0, 0.0]),
        input_size=2,
        output_size=2,
        layer_name="fixture_dense",
    )
    X = np.array([[1.0, 2.0]])
    dZ = np.array([[3.0, 4.0]])
    return dense_backward(dZ, X, parameters)


def _entries(report, layer_name, parameter_name):
    return [
        item
        for item in report.checked_values
        if item.layer_name == layer_name and item.parameter_name == parameter_name
    ]


def _phase8_diagnostic(toy_network, toy_batch, full_network, training_batch):
    return build_backpropagation_diagnostic(
        toy_network,
        *toy_batch,
        full_network,
        *training_batch,
        training_batch_source="first 8 rows of Phase 4 processed TRAIN matrix",
    )


# Phase gate
def test_phase7_gate_status_is_pass():
    log = (ROOT / "docs/AI_RESEARCH_LOG.md").read_text(encoding="utf-8")
    assert "PHASE 7 STATUS: PASS" in log


def test_phase7_forward_config_remains_valid():
    config = json.loads((ROOT / "config/neural_architecture_v1.json").read_text())
    assert config["complete_forward_network_assembled"] is True
    assert load_canonical_architecture().version == config["architecture_version"]


# One-hot targets
def test_valid_target_ids_encode_correctly():
    np.testing.assert_array_equal(
        one_hot_targets(np.array([0, 2, 1]), number_of_classes=3),
        [[1.0, 0.0, 0.0], [0.0, 0.0, 1.0], [0.0, 1.0, 0.0]],
    )


def test_one_hot_shape_is_correct():
    assert one_hot_targets(np.array([1, 0]), number_of_classes=4).shape == (2, 4)


def test_one_hot_has_one_active_class_per_row():
    encoded = one_hot_targets(np.array([3, 1, 2]), number_of_classes=4)
    np.testing.assert_array_equal(encoded.sum(axis=1), np.ones(3))


def test_one_hot_uses_float64():
    assert one_hot_targets(np.array([0]), number_of_classes=2).dtype == np.float64


def test_negative_class_id_is_rejected():
    with pytest.raises(TargetValidationError, match="range"):
        one_hot_targets(np.array([-1]), number_of_classes=2)


def test_out_of_range_class_id_is_rejected():
    with pytest.raises(TargetValidationError, match="range"):
        one_hot_targets(np.array([2]), number_of_classes=2)


def test_float_target_is_rejected():
    with pytest.raises(TargetValidationError, match="integer dtype"):
        one_hot_targets(np.array([0.0]), number_of_classes=2)


def test_two_dimensional_target_is_rejected():
    with pytest.raises(TargetValidationError, match="one-dimensional"):
        one_hot_targets(np.array([[0]]), number_of_classes=2)


def test_empty_target_is_rejected():
    with pytest.raises(TargetValidationError, match="empty"):
        one_hot_targets(np.array([], dtype=np.int64), number_of_classes=2)


# Cross-entropy
def test_known_probability_fixture_produces_expected_loss():
    probabilities = np.array([[0.8, 0.2], [0.25, 0.75]])
    expected = -0.5 * (np.log(0.8) + np.log(0.75))
    assert categorical_cross_entropy(probabilities, np.array([0, 1])) == pytest.approx(expected)


def test_higher_true_class_probability_lowers_loss():
    low = categorical_cross_entropy([[0.4, 0.6]], np.array([0]))
    high = categorical_cross_entropy([[0.9, 0.1]], np.array([0]))
    assert high < low


def test_loss_is_scalar_float():
    assert isinstance(categorical_cross_entropy([[0.7, 0.3]], np.array([0])), float)


def test_loss_is_finite():
    assert np.isfinite(categorical_cross_entropy([[0.7, 0.3]], np.array([0])))


def test_epsilon_protects_log_zero():
    loss = categorical_cross_entropy([[0.0, 1.0]], np.array([0]))
    assert loss == pytest.approx(-np.log(LOSS_EPSILON))


def test_malformed_probability_rank_is_rejected():
    with pytest.raises(ShapeValidationError, match="two-dimensional"):
        categorical_cross_entropy([0.4, 0.6], np.array([0]))


def test_probability_target_row_mismatch_is_rejected():
    with pytest.raises(TargetValidationError, match="shape"):
        categorical_cross_entropy([[0.4, 0.6], [0.3, 0.7]], np.array([0]))


def test_nan_probability_is_rejected():
    with pytest.raises(NumericalValidationError, match="finite"):
        categorical_cross_entropy([[np.nan, 1.0]], np.array([0]))


def test_infinite_probability_is_rejected():
    with pytest.raises(NumericalValidationError, match="finite"):
        categorical_cross_entropy([[np.inf, 0.0]], np.array([0]))


def test_empty_probability_batch_is_rejected():
    with pytest.raises(ShapeValidationError, match="at least one row"):
        categorical_cross_entropy(np.empty((0, 2)), np.array([], dtype=np.int64))


def test_probability_rows_must_sum_to_one():
    with pytest.raises(ProbabilityValidationError, match="sum to one"):
        categorical_cross_entropy([[0.2, 0.2]], np.array([0]))


# ReLU backward
def test_relu_negative_pre_activation_blocks_gradient():
    np.testing.assert_array_equal(relu_backward([[5.0]], [[-1.0]]), [[0.0]])


def test_relu_positive_pre_activation_passes_gradient():
    np.testing.assert_array_equal(relu_backward([[5.0]], [[1.0]]), [[5.0]])


def test_relu_zero_uses_derivative_zero():
    np.testing.assert_array_equal(relu_backward([[5.0]], [[0.0]]), [[0.0]])


def test_relu_backward_preserves_shape():
    assert relu_backward(np.ones((2, 3)), np.ones((2, 3))).shape == (2, 3)


def test_relu_known_fixture_exact_result():
    upstream = np.array([[2.0, -3.0, 4.0, 5.0]])
    values = np.array([[-2.0, 3.0, 0.0, 7.0]])
    np.testing.assert_array_equal(relu_backward(upstream, values), [[0.0, -3.0, 0.0, 5.0]])


def test_relu_backward_rejects_mismatched_shapes():
    with pytest.raises(ShapeValidationError, match="shapes differ"):
        relu_backward(np.ones((1, 2)), np.ones((2, 1)))


# Dense backward
def test_dense_dweights_shape_is_correct(dense_fixture):
    assert dense_fixture.d_weights.shape == (2, 2)


def test_dense_dbiases_shape_is_correct(dense_fixture):
    assert dense_fixture.d_biases.shape == (2,)


def test_dense_dinputs_shape_is_correct(dense_fixture):
    assert dense_fixture.d_inputs.shape == (1, 2)


def test_dense_known_fixture_dweights(dense_fixture):
    np.testing.assert_array_equal(dense_fixture.d_weights, [[3.0, 4.0], [6.0, 8.0]])


def test_dense_known_fixture_dbiases(dense_fixture):
    np.testing.assert_array_equal(dense_fixture.d_biases, [3.0, 4.0])


def test_dense_known_fixture_dinputs(dense_fixture):
    np.testing.assert_array_equal(dense_fixture.d_inputs, [[39.0, 53.0]])


def test_dense_backward_does_not_average_again():
    parameters = DenseParameters(np.eye(2), np.zeros(2), 2, 2, "dense")
    result = dense_backward(np.ones((2, 2)) / 2.0, np.ones((2, 2)), parameters)
    np.testing.assert_array_equal(result.d_biases, [1.0, 1.0])


def test_dense_backward_rejects_mismatched_batch():
    parameters = DenseParameters(np.eye(2), np.zeros(2), 2, 2, "dense")
    with pytest.raises(ShapeValidationError, match="batch dimensions"):
        dense_backward(np.ones((2, 2)), np.ones((1, 2)), parameters)


# Complete backward pass and gradient containers
@pytest.mark.parametrize("layer_index", [0, 1, 2])
def test_each_dweights_shape_matches_parameter(toy_result, toy_network, layer_index):
    gradient = toy_result.backward_result.gradients.layers[layer_index]
    assert gradient.d_weights.shape == toy_network.parameters[layer_index].weights.shape


@pytest.mark.parametrize("layer_index", [0, 1, 2])
def test_each_dbiases_shape_matches_parameter(toy_result, toy_network, layer_index):
    gradient = toy_result.backward_result.gradients.layers[layer_index]
    assert gradient.d_biases.shape == toy_network.parameters[layer_index].biases.shape


def test_complete_backward_returns_all_three_layers(toy_result):
    assert [item.layer_name for item in toy_result.backward_result.gradients.layers] == [
        "dense_1", "dense_2", "dense_output"
    ]


def test_complete_backward_dinput_matches_input_shape(toy_result, toy_batch):
    assert toy_result.backward_result.gradients.d_input.shape == toy_batch[0].shape


def test_all_gradients_are_finite(toy_result):
    assert toy_result.backward_result.gradients.all_finite()


def test_no_gradient_contains_nan(toy_result):
    arrays = [toy_result.backward_result.gradients.d_input]
    for layer in toy_result.backward_result.gradients.layers:
        arrays.extend((layer.d_weights, layer.d_biases))
    assert not any(np.isnan(value).any() for value in arrays)


def test_no_gradient_contains_infinity(toy_result):
    arrays = [toy_result.backward_result.gradients.d_input]
    for layer in toy_result.backward_result.gradients.layers:
        arrays.extend((layer.d_weights, layer.d_biases))
    assert not any(np.isinf(value).any() for value in arrays)


def test_all_gradient_arrays_use_float64(toy_result):
    gradients = toy_result.backward_result.gradients
    assert gradients.d_input.dtype == np.float64
    assert all(
        item.d_weights.dtype == np.float64 and item.d_biases.dtype == np.float64
        for item in gradients.layers
    )


def test_invalid_gradient_shape_is_rejected():
    with pytest.raises(GradientValidationError, match="shape"):
        LayerGradients("dense", np.zeros((1, 1)), np.zeros(2), 2, 2)


def test_nonfinite_gradient_is_rejected():
    with pytest.raises(GradientValidationError, match="finite"):
        LayerGradients("dense", np.full((2, 2), np.nan), np.zeros(2), 2, 2)


def test_duplicate_gradient_layer_name_is_rejected():
    layer = LayerGradients("dense", np.zeros((2, 2)), np.zeros(2), 2, 2)
    with pytest.raises(GradientValidationError, match="unique"):
        GradientSet((layer, layer), np.zeros((1, 2)))


def test_backward_requires_forward_cache(toy_network, toy_batch):
    result = toy_network.forward(toy_batch[0], include_cache=False)
    with pytest.raises(ForwardValidationError, match="cache"):
        backward_propagation(result, toy_batch[1], toy_network.architecture, toy_network.parameters)


# Numerical gradient checking
@pytest.mark.parametrize(
    ("layer_name", "parameter_name"),
    [
        ("dense_1", "weights"),
        ("dense_1", "biases"),
        ("dense_2", "weights"),
        ("dense_2", "biases"),
        ("dense_output", "weights"),
        ("dense_output", "biases"),
    ],
)
def test_each_parameter_type_passes_numerical_check(gradient_report, layer_name, parameter_name):
    entries = _entries(gradient_report, layer_name, parameter_name)
    assert entries
    assert all(item.relative_error < GRADIENT_CHECK_TOLERANCE for item in entries)


def test_gradient_check_uses_documented_epsilon(gradient_report):
    assert gradient_report.epsilon == GRADIENT_CHECK_EPSILON == 1e-5


def test_gradient_check_uses_documented_tolerance(gradient_report):
    assert gradient_report.tolerance == GRADIENT_CHECK_TOLERANCE == 1e-5


def test_maximum_relative_error_is_below_tolerance(gradient_report):
    assert gradient_report.maximum_relative_error < gradient_report.tolerance


def test_gradient_check_overall_passes(gradient_report):
    assert gradient_report.passed is True


def test_gradient_check_restores_parameters(gradient_report):
    assert gradient_report.parameters_unchanged is True


def test_relu_boundary_fixture_is_rejected_honestly(toy_architecture, toy_batch):
    zero_parameters = tuple(
        DenseParameters(
            np.zeros((layer.input_size, layer.output_size)),
            np.zeros(layer.output_size),
            layer.input_size,
            layer.output_size,
            layer.name,
        )
        for layer in toy_architecture.layers
    )
    network = MFAINetwork(
        toy_architecture,
        zero_parameters,
        0,
        CanonicalLabelMap("fixture-v1", ("FIRST", "SECOND")),
    )
    with pytest.raises(GradientCheckError, match="ReLU boundary"):
        numerical_gradient_check(network, *toy_batch)


# Combined softmax/cross-entropy derivative
def test_combined_output_derivative_matches_formula():
    probabilities = np.array([[0.7, 0.2, 0.1], [0.1, 0.3, 0.6]])
    targets = np.array([0, 2])
    expected = (probabilities - one_hot_targets(targets, number_of_classes=3)) / 2
    np.testing.assert_allclose(softmax_cross_entropy_gradient(probabilities, targets), expected)


def test_combined_output_derivative_matches_numerical_logits_derivative():
    logits = np.array([[0.2, -0.3, 0.7], [-0.5, 0.4, 0.1]], dtype=np.float64)
    targets = np.array([2, 1])
    analytical = softmax_cross_entropy_gradient(stable_softmax(logits), targets)
    numerical = np.zeros_like(logits)
    for index in np.ndindex(logits.shape):
        plus = logits.copy()
        minus = logits.copy()
        plus[index] += GRADIENT_CHECK_EPSILON
        minus[index] -= GRADIENT_CHECK_EPSILON
        numerical[index] = (
            categorical_cross_entropy(stable_softmax(plus), targets)
            - categorical_cross_entropy(stable_softmax(minus), targets)
        ) / (2 * GRADIENT_CHECK_EPSILON)
    np.testing.assert_allclose(analytical, numerical, atol=1e-10, rtol=1e-8)


def test_combined_output_derivative_rows_sum_to_zero(toy_result):
    np.testing.assert_allclose(
        toy_result.backward_result.output_logit_gradient.sum(axis=1),
        0.0,
        atol=1e-15,
    )


# Immutability
@pytest.mark.parametrize(("layer_index", "attribute"), [(0, "weights"), (0, "biases"), (1, "weights"), (1, "biases"), (2, "weights"), (2, "biases")])
def test_backward_does_not_modify_any_parameter(toy_network, toy_batch, layer_index, attribute):
    before = np.array(getattr(toy_network.parameters[layer_index], attribute), copy=True)
    loss_and_backward(toy_network, *toy_batch)
    assert np.array_equal(before, getattr(toy_network.parameters[layer_index], attribute))


def test_backward_does_not_modify_input(toy_network, toy_batch):
    X, y = toy_batch
    before = X.copy()
    loss_and_backward(toy_network, X, y)
    assert np.array_equal(X, before)


def test_backward_does_not_modify_labels(toy_network, toy_batch):
    X, y = toy_batch
    before = y.copy()
    loss_and_backward(toy_network, X, y)
    assert np.array_equal(y, before)


# Reproducibility and direction
def test_same_seed_and_batch_produce_same_loss(toy_architecture, toy_batch):
    first = MFAINetwork(toy_architecture, initialize_architecture_parameters(toy_architecture, seed=TOY_SEED), TOY_SEED, CanonicalLabelMap("fixture-v1", ("FIRST", "SECOND")))
    second = MFAINetwork(toy_architecture, initialize_architecture_parameters(toy_architecture, seed=TOY_SEED), TOY_SEED, CanonicalLabelMap("fixture-v1", ("FIRST", "SECOND")))
    assert loss_and_backward(first, *toy_batch).loss == loss_and_backward(second, *toy_batch).loss


def test_same_seed_and_batch_produce_same_gradients(toy_architecture, toy_batch):
    first = MFAINetwork(toy_architecture, initialize_architecture_parameters(toy_architecture, seed=TOY_SEED), TOY_SEED, CanonicalLabelMap("fixture-v1", ("FIRST", "SECOND")))
    second = MFAINetwork(toy_architecture, initialize_architecture_parameters(toy_architecture, seed=TOY_SEED), TOY_SEED, CanonicalLabelMap("fixture-v1", ("FIRST", "SECOND")))
    left = loss_and_backward(first, *toy_batch).backward_result.gradients
    right = loss_and_backward(second, *toy_batch).backward_result.gradients
    assert all(np.array_equal(a.d_weights, b.d_weights) and np.array_equal(a.d_biases, b.d_biases) for a, b in zip(left.layers, right.layers, strict=True))


def test_negative_gradient_direction_has_lower_loss_than_positive(toy_network, toy_batch):
    result = directional_sanity_check(toy_network, *toy_batch)
    assert result.negative_gradient_loss < result.base_loss < result.positive_gradient_loss
    assert result.passed is True


def test_directional_sanity_saves_no_updated_parameters(toy_network, toy_batch):
    before = [(p.weights.copy(), p.biases.copy()) for p in toy_network.parameters]
    result = directional_sanity_check(toy_network, *toy_batch)
    assert result.original_parameters_unchanged is True
    assert all(np.array_equal(p.weights, w) and np.array_equal(p.biases, b) for p, (w, b) in zip(toy_network.parameters, before, strict=True))


# Canonical TRAIN-only backward smoke test
def test_training_batch_forward_completes(full_result):
    assert full_result.forward_result.probabilities.shape == (8, 7)


def test_training_batch_cross_entropy_is_finite(full_result):
    assert np.isfinite(full_result.loss)


def test_training_batch_backward_completes(full_result):
    assert len(full_result.backward_result.gradients.layers) == 3


def test_full_architecture_gradients_are_finite(full_result):
    assert full_result.backward_result.gradients.all_finite()


def test_full_architecture_gradient_shapes_match(full_result, full_network):
    for gradient, parameter in zip(full_result.backward_result.gradients.layers, full_network.parameters, strict=True):
        assert gradient.d_weights.shape == parameter.weights.shape
        assert gradient.d_biases.shape == parameter.biases.shape


def test_full_architecture_uses_only_eight_training_rows(training_batch):
    assert training_batch[0].shape == (8, 40)
    assert training_batch[1].shape == (8,)


# Stored diagnostic
def test_backpropagation_diagnostic_rebuild_matches_stored(toy_network, toy_batch, full_network, training_batch):
    rebuilt = _phase8_diagnostic(toy_network, toy_batch, full_network, training_batch)
    stored = json.loads(DIAGNOSTIC_PATH.read_text(encoding="utf-8"))
    assert rebuilt == stored


def test_diagnostic_records_no_nontraining_partition_labels(toy_network, toy_batch, full_network, training_batch):
    diagnostic = _phase8_diagnostic(toy_network, toy_batch, full_network, training_batch)
    assert diagnostic["validation_labels_used"] is False
    assert diagnostic["locked_test_labels_used"] is False


def test_diagnostic_records_no_performance_metrics(toy_network, toy_batch, full_network, training_batch):
    assert _phase8_diagnostic(toy_network, toy_batch, full_network, training_batch)["performance_metrics_calculated"] is False


# No optimizer, production training, artifacts, or prohibited dependencies
def test_neural_optimizer_does_not_exist():
    assert not (NEURAL_SOURCE / "optimizer.py").exists()
    assert not (NEURAL_SOURCE / "optimizers.py").exists()


def test_production_parameter_update_api_does_not_exist():
    prohibited = {"fit", "train", "step", "apply_gradients", "update_parameters"}
    definitions = set()
    for path in NEURAL_SOURCE.glob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        definitions.update(node.name for node in ast.walk(tree) if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)))
    assert not definitions.intersection(prohibited)


def test_epoch_training_loop_does_not_exist():
    source = "\n".join(path.read_text(encoding="utf-8").lower() for path in NEURAL_SOURCE.glob("*.py"))
    assert "for epoch" not in source


def test_phase9_trained_mfai_weights_exist_outside_neural_math_package():
    assert (ROOT / "models/model_v1_candidate/weights.npz").is_file()
    assert (ROOT / "models/model_v1_candidate/training_manifest.json").is_file()


def test_phase9_mfai_checkpoint_exists():
    assert (ROOT / "checkpoints/phase9/best_checkpoint.npz").is_file()
    assert (ROOT / "checkpoints/phase9/best_checkpoint_metadata.json").is_file()


def test_neural_training_histories_exist_only_in_authorized_candidate_bundles():
    assert set((ROOT / "models").rglob("*training*history*")) == {
        ROOT / "models/model_v1_candidate/training_history.json",
        ROOT / "models/model_v1_optimized_candidate/training_history.json",
    }
    assert not list((ROOT / "checkpoints").rglob("*training*history*"))
    assert not list((ROOT / "metrics").glob("neural*training*history*"))


def test_no_prohibited_framework_imports():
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


def test_no_pretrained_weight_file_in_neural_area():
    assert not [path for path in NEURAL_SOURCE.rglob("*") if path.suffix in {".npz", ".pt", ".pth", ".h5"}]


def test_phase8_architecture_math_flags_and_phase9_lifecycle_are_recorded():
    config = json.loads((ROOT / "config/neural_architecture_v1.json").read_text())
    assert config["cross_entropy_implemented"] is True
    assert config["complete_backpropagation_implemented"] is True
    assert config["numerical_gradient_checking_implemented"] is True
    assert config["optimizer_implemented"] is True
    assert config["production_parameter_updates_implemented"] is True
    assert config["training_performed"] is True


# Documentation and prior phase contracts
def test_backpropagation_mathematics_document_exists():
    assert (ROOT / "docs/BACKPROPAGATION_MATHEMATICS.md").is_file()


def test_readme_records_phase8_as_historical_untrained_status():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "Phase 8 established the following historical mathematics-only milestone" in readme
    assert "At that milestone gradients could be calculated but were not yet applied" in readme


def test_phase8_research_log_entry_is_complete():
    log = (ROOT / "docs/AI_RESEARCH_LOG.md").read_text(encoding="utf-8")
    assert "Phase 8" in log
    assert "Complete MFAI backpropagation implemented: YES" in log
    assert "PHASE 8 STATUS: PASS" in log


def test_phase1_contract_remains_present():
    assert (ROOT / "docs/SELF_AI_SPECIFICATION.md").is_file()


def test_phase2_contract_remains_present():
    assert (ROOT / "config/feature_schema_v1.json").is_file()
    assert (ROOT / "config/label_map_v1.json").is_file()


def test_phase3_contract_remains_present():
    manifest = json.loads((ROOT / "data/dataset_manifest.json").read_text())
    assert manifest["synthetic_only"] is True


def test_phase4_contract_remains_present():
    manifest = json.loads((ROOT / "data/processed/processed_manifest_v1.json").read_text())
    assert manifest["feature_count"] == 40


def test_phase5_contract_remains_present():
    assert (ROOT / "baselines/linear_softmax_v1/weights.npz").is_file()


def test_phase6_contract_remains_present():
    assert (ROOT / "docs/NEURAL_NETWORK_MATHEMATICAL_FOUNDATION.md").is_file()


def test_phase7_contract_remains_present():
    assert (ROOT / "docs/NEURAL_NETWORK_FORWARD_PROPAGATION.md").is_file()
    assert (ROOT / "metrics/neural_forward_v1_diagnostic.json").is_file()
