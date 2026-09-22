"""Phase 6 architecture, initialization, Dense, ReLU, and boundary tests."""

import ast
import copy
import hashlib
import json
import math
from pathlib import Path

import numpy as np
import pytest

from self_ai.src.neural_network.activations import relu_forward
from self_ai.src.neural_network.architecture import (
    count_parameters,
    load_canonical_architecture,
    parameter_shapes,
)
from self_ai.src.neural_network.dense import dense_forward
from self_ai.src.neural_network.diagnostics import build_architecture_diagnostic
from self_ai.src.neural_network.exceptions import (
    ArchitectureValidationError,
    NumericalValidationError,
    ParameterValidationError,
    ShapeValidationError,
    TensorValidationError,
)
from self_ai.src.neural_network.initializers import (
    he_scale,
    initialization_statistics,
    initialize_architecture_parameters,
    parameters_identical,
)
from self_ai.src.neural_network.parameters import DenseParameters
from self_ai.src.neural_network.tensor_utils import (
    validate_batch_matrix,
    validate_vector,
)
from self_ai.src.neural_network.validators import validate_architecture_config


ROOT = Path(__file__).resolve().parents[1]
ARCHITECTURE_PATH = ROOT / "config/neural_architecture_v1.json"
FEATURE_SCHEMA_PATH = ROOT / "config/feature_schema_v1.json"
LABEL_MAP_PATH = ROOT / "config/label_map_v1.json"
NEURAL_SOURCE = ROOT / "src/neural_network"
DIAGNOSTIC_PATH = ROOT / "metrics/neural_architecture_v1_diagnostic.json"
BASELINE_ROOT = ROOT / "baselines/linear_softmax_v1"
SEED = 260816


@pytest.fixture(scope="module")
def raw_contracts():
    return (
        json.loads(ARCHITECTURE_PATH.read_text(encoding="utf-8")),
        json.loads(FEATURE_SCHEMA_PATH.read_text(encoding="utf-8")),
        json.loads(LABEL_MAP_PATH.read_text(encoding="utf-8")),
    )


@pytest.fixture(scope="module")
def architecture():
    return load_canonical_architecture()


@pytest.fixture(scope="module")
def parameters(architecture):
    return initialize_architecture_parameters(architecture, seed=SEED)


def _validate_changed(raw_contracts, change):
    config, feature_schema, label_map = copy.deepcopy(raw_contracts)
    change(config)
    return validate_architecture_config(config, feature_schema, label_map)


def _sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


# Architecture contract
def test_valid_architecture_loads(architecture):
    assert architecture.name == "MFAI-Core Event Classifier"
    assert architecture.version == "1.0.0"


def test_input_width_equals_canonical_feature_count(architecture, raw_contracts):
    assert architecture.input_features == raw_contracts[1]["feature_count"] == 40


def test_output_width_equals_canonical_label_count(architecture, raw_contracts):
    assert architecture.output_classes == len(raw_contracts[2]["labels"]) == 7


def test_intermediate_dimensions_are_compatible(architecture):
    assert all(
        left.output_size == right.input_size
        for left, right in zip(architecture.layers, architecture.layers[1:])
    )


def test_invalid_first_layer_width_is_rejected(raw_contracts):
    with pytest.raises(ArchitectureValidationError, match="first layer input"):
        _validate_changed(raw_contracts, lambda config: config["layers"][0].update(input_size=39))


def test_unsupported_hidden_activation_is_rejected(raw_contracts):
    with pytest.raises(ArchitectureValidationError, match="unsupported hidden activation"):
        _validate_changed(raw_contracts, lambda config: config["layers"][0].update(activation="sigmoid"))


def test_nonpositive_layer_width_is_rejected(raw_contracts):
    with pytest.raises(ArchitectureValidationError, match="positive integer"):
        _validate_changed(raw_contracts, lambda config: config["layers"][1].update(output_size=0))


def test_unsupported_layer_type_is_rejected(raw_contracts):
    with pytest.raises(ArchitectureValidationError, match="unsupported layer type"):
        _validate_changed(raw_contracts, lambda config: config["layers"][0].update(type="convolution"))


def test_output_activation_must_remain_null(raw_contracts):
    with pytest.raises(ArchitectureValidationError, match="produce logits"):
        _validate_changed(raw_contracts, lambda config: config["layers"][-1].update(activation="relu"))


def test_missing_architecture_version_is_rejected(raw_contracts):
    def remove_version(config):
        config.pop("architecture_version")

    with pytest.raises(ArchitectureValidationError, match="architecture_version"):
        _validate_changed(raw_contracts, remove_version)


def test_duplicate_layer_names_are_rejected(raw_contracts):
    with pytest.raises(ArchitectureValidationError, match="unique"):
        _validate_changed(
            raw_contracts,
            lambda config: config["layers"][1].update(name=config["layers"][0]["name"]),
        )


def test_architecture_declares_float64(architecture):
    assert architecture.numerical_dtype == "float64"


# Parameter counts and shapes
def test_weight_count_is_calculated_from_layers(architecture):
    assert count_parameters(architecture).weights == 1904


def test_bias_count_is_calculated_from_layers(architecture):
    assert count_parameters(architecture).biases == 55


def test_total_parameter_count_is_calculated(architecture):
    counts = count_parameters(architecture)
    assert counts.total == counts.weights + counts.biases == 1959


def test_parameter_shape_utility_reports_every_layer(architecture):
    assert parameter_shapes(architecture) == {
        "dense_1": {"weights": (40, 32), "biases": (32,)},
        "dense_2": {"weights": (32, 16), "biases": (16,)},
        "dense_output": {"weights": (16, 7), "biases": (7,)},
    }


# Independent He initialization
def test_layer1_weight_shape(parameters):
    assert parameters[0].weights.shape == (40, 32)


def test_layer1_bias_shape(parameters):
    assert parameters[0].biases.shape == (32,)


def test_layer2_parameter_shapes(parameters):
    assert parameters[1].weights.shape == (32, 16)
    assert parameters[1].biases.shape == (16,)


def test_output_layer_parameter_shapes(parameters):
    assert parameters[2].weights.shape == (16, 7)
    assert parameters[2].biases.shape == (7,)


def test_all_biases_initialize_to_zero(parameters):
    assert all(np.count_nonzero(item.biases) == 0 for item in parameters)


def test_weights_do_not_initialize_to_all_zero(parameters):
    assert all(np.any(item.weights != 0.0) for item in parameters)


def test_initialized_parameters_are_finite(parameters):
    assert all(np.isfinite(item.weights).all() and np.isfinite(item.biases).all() for item in parameters)


def test_initialized_parameters_use_float64(parameters):
    assert all(item.weights.dtype == np.float64 and item.biases.dtype == np.float64 for item in parameters)


def test_same_seed_reproduces_identical_parameters(architecture):
    first = initialize_architecture_parameters(architecture, seed=SEED)
    second = initialize_architecture_parameters(architecture, seed=SEED)
    assert parameters_identical(first, second)


def test_different_seed_changes_weights(architecture):
    first = initialize_architecture_parameters(architecture, seed=SEED)
    second = initialize_architecture_parameters(architecture, seed=SEED + 1)
    assert any(not np.array_equal(a.weights, b.weights) for a, b in zip(first, second, strict=True))


def test_initialization_approximately_matches_he_scale(parameters):
    for item, statistics in zip(parameters, initialization_statistics(parameters), strict=True):
        expected = he_scale(item.input_size)
        assert statistics["expected_he_scale"] == pytest.approx(expected)
        assert statistics["standard_deviation"] == pytest.approx(expected, rel=0.20)


def test_he_scale_matches_formula():
    assert he_scale(40) == pytest.approx(math.sqrt(2.0 / 40.0))


def test_invalid_fan_in_is_rejected():
    with pytest.raises(ParameterValidationError, match="fan_in"):
        he_scale(0)


def test_invalid_seed_is_rejected(architecture):
    with pytest.raises(ParameterValidationError, match="seed"):
        initialize_architecture_parameters(architecture, seed=-1)


def test_parameter_container_retains_metadata(parameters):
    assert [(item.layer_name, item.input_size, item.output_size) for item in parameters] == [
        ("dense_1", 40, 32),
        ("dense_2", 32, 16),
        ("dense_output", 16, 7),
    ]


# Phase 5 baseline independence
def test_neural_initializer_does_not_load_any_artifact(monkeypatch, architecture):
    def reject_load(*_args, **_kwargs):
        raise AssertionError("initializer attempted artifact loading")

    monkeypatch.setattr(np, "load", reject_load)
    initialized = initialize_architecture_parameters(architecture, seed=SEED)
    assert len(initialized) == 3


def test_neural_package_has_no_baseline_import():
    imported = []
    for path in NEURAL_SOURCE.glob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported.extend(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.append(node.module)
    assert not [name for name in imported if "baseline" in name]


def test_neural_shapes_cannot_blindly_copy_linear_baseline(parameters):
    with np.load(BASELINE_ROOT / "weights.npz", allow_pickle=False) as artifact:
        baseline_shape = artifact["weights"].shape
    assert baseline_shape == (40, 7)
    assert all(item.weights.shape != baseline_shape for item in parameters)


def test_phase5_baseline_weight_hash_remains_frozen():
    declared = json.loads((BASELINE_ROOT / "artifact_hashes.json").read_text(encoding="utf-8"))
    assert declared["sha256"]["weights.npz"] == "173db803a44c59fb6267a458a2a010f3bd63c4b5997e2bf06ef09966dec6ba89"
    assert _sha256(BASELINE_ROOT / "weights.npz") == declared["sha256"]["weights.npz"]


def test_all_phase5_linear_artifacts_remain_hash_valid():
    declared = json.loads((BASELINE_ROOT / "artifact_hashes.json").read_text(encoding="utf-8"))["sha256"]
    assert all(_sha256(BASELINE_ROOT / name) == digest for name, digest in declared.items())


# Dense/Affine primitive
def test_dense_known_small_matrix_result():
    parameters = DenseParameters([[3, 4], [5, 6]], [1, 1], 2, 2, "manual")
    np.testing.assert_array_equal(dense_forward([[1, 2]], parameters), [[14, 17]])


def test_dense_bias_broadcasting_is_correct():
    parameters = DenseParameters(np.eye(2), [10, -10], 2, 2, "broadcast")
    np.testing.assert_array_equal(dense_forward([[1, 2], [3, 4]], parameters), [[11, -8], [13, -6]])


def test_dense_preserves_batch_dimension():
    parameters = DenseParameters(np.ones((3, 4)), np.zeros(4), 3, 4, "shape")
    assert dense_forward(np.ones((5, 3)), parameters).shape == (5, 4)


def test_dense_output_uses_float64():
    parameters = DenseParameters(np.ones((2, 1)), np.zeros(1), 2, 1, "dtype")
    assert dense_forward(np.ones((1, 2), dtype=np.int16), parameters).dtype == np.float64


def test_dense_invalid_input_width_is_rejected():
    parameters = DenseParameters(np.ones((2, 1)), np.zeros(1), 2, 1, "width")
    with pytest.raises(ShapeValidationError, match="expected width"):
        dense_forward(np.ones((1, 3)), parameters)


def test_invalid_weight_shape_is_rejected():
    with pytest.raises(ParameterValidationError, match="weight shape"):
        DenseParameters(np.ones((3, 2)), np.zeros(2), 2, 2, "bad_W")


def test_invalid_bias_shape_is_rejected():
    with pytest.raises(ParameterValidationError, match="bias shape"):
        DenseParameters(np.ones((2, 2)), np.zeros(3), 2, 2, "bad_b")


def test_dense_nan_input_is_rejected():
    parameters = DenseParameters(np.ones((2, 1)), np.zeros(1), 2, 1, "nan")
    with pytest.raises(NumericalValidationError, match="finite"):
        dense_forward([[np.nan, 1.0]], parameters)


def test_dense_infinity_input_is_rejected():
    parameters = DenseParameters(np.ones((2, 1)), np.zeros(1), 2, 1, "infinity")
    with pytest.raises(NumericalValidationError, match="finite"):
        dense_forward([[np.inf, 1.0]], parameters)


def test_dense_revalidates_mutated_parameters():
    parameters = DenseParameters(np.ones((2, 1)), np.zeros(1), 2, 1, "mutated")
    parameters.weights = np.ones((3, 1))
    with pytest.raises(ParameterValidationError, match="weight shape"):
        dense_forward([[1.0, 2.0]], parameters)


def test_dense_rejects_nonfinite_arithmetic_output():
    maximum = np.finfo(np.float64).max
    parameters = DenseParameters([[maximum]], [maximum], 1, 1, "overflow")
    with pytest.raises(NumericalValidationError, match="output"):
        dense_forward([[maximum]], parameters)


# ReLU primitive
def test_relu_negative_values_become_zero():
    assert np.array_equal(relu_forward([-5, -1]), [0, 0])


def test_relu_zero_remains_zero():
    assert relu_forward([0]).item() == 0.0


def test_relu_positive_values_are_unchanged():
    assert np.array_equal(relu_forward([2, 9]), [2, 9])


def test_relu_output_shape_is_unchanged():
    fixture = np.arange(-6, 6).reshape(3, 4)
    assert relu_forward(fixture).shape == fixture.shape


def test_relu_known_fixture_is_exact():
    np.testing.assert_array_equal(relu_forward([-5, -1, 0, 2, 9]), [0, 0, 0, 2, 9])


def test_relu_output_uses_float64():
    assert relu_forward(np.array([-1, 2], dtype=np.int8)).dtype == np.float64


def test_relu_nan_is_rejected():
    with pytest.raises(NumericalValidationError, match="finite"):
        relu_forward([np.nan])


def test_relu_infinity_is_rejected():
    with pytest.raises(NumericalValidationError, match="finite"):
        relu_forward([np.inf])


def test_relu_nonnumeric_input_is_rejected():
    with pytest.raises(TensorValidationError, match="numeric"):
        relu_forward(["forensic"])


# Tensor utilities
def test_valid_n_by_40_batch_is_accepted():
    assert validate_batch_matrix(np.zeros((2, 40)), expected_width=40).shape == (2, 40)


def test_wrong_feature_width_is_rejected():
    with pytest.raises(ShapeValidationError, match="expected width"):
        validate_batch_matrix(np.zeros((2, 39)), expected_width=40)


def test_one_dimensional_network_batch_is_rejected():
    with pytest.raises(ShapeValidationError, match="two-dimensional"):
        validate_batch_matrix(np.zeros(40), expected_width=40)


def test_empty_network_batch_is_rejected():
    with pytest.raises(ShapeValidationError, match="at least one row"):
        validate_batch_matrix(np.empty((0, 40)), expected_width=40)


def test_nonnumeric_network_batch_is_rejected():
    with pytest.raises(TensorValidationError, match="numeric"):
        validate_batch_matrix([["not", "numeric"]])


def test_valid_one_dimensional_vector_is_accepted():
    assert validate_vector([1, 2, 3], expected_length=3).shape == (3,)


def test_vector_wrong_length_is_rejected():
    with pytest.raises(ShapeValidationError, match="expected shape"):
        validate_vector([1, 2], expected_length=3)


def test_matrix_is_rejected_as_vector():
    with pytest.raises(ShapeValidationError, match="one-dimensional"):
        validate_vector([[1, 2]])


# Processed-data and output compatibility (shape only; no performance)
@pytest.mark.parametrize(
    ("split", "expected_rows"),
    (("train", 9850), ("validation", 2090), ("test", 2060)),
)
def test_processed_matrix_width_matches_architecture(split, expected_rows, architecture):
    with np.load(ROOT / f"data/processed/{split}_matrix_v1.npz", allow_pickle=False) as artifact:
        shape = artifact["X"].shape
    assert shape == (expected_rows, architecture.input_features)


def test_final_dense_output_contract_is_exactly_seven_logits(architecture):
    output = architecture.layers[-1]
    assert output.output_size == architecture.output_classes == 7
    assert output.activation is None


def test_diagnostic_rebuild_matches_stored_artifact(architecture):
    processed = ROOT / "data/processed"
    rebuilt = build_architecture_diagnostic(
        architecture,
        processed_manifest_path=processed / "processed_manifest_v1.json",
        train_matrix_path=processed / "train_matrix_v1.npz",
        validation_matrix_path=processed / "validation_matrix_v1.npz",
        test_matrix_path=processed / "test_matrix_v1.npz",
        seed=SEED,
    )
    stored = json.loads(DIAGNOSTIC_PATH.read_text(encoding="utf-8"))
    assert rebuilt == stored
    assert stored["training_performed"] is False
    assert stored["locked_test_labels_read"] is False


# Phase boundaries and prohibited dependencies
def test_no_training_or_backward_api_exists_in_neural_package():
    prohibited = {"fit", "train", "backward", "cross_entropy", "update_parameters"}
    definitions = set()
    for path in NEURAL_SOURCE.glob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        definitions.update(
            node.name for node in ast.walk(tree) if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        )
    assert not definitions.intersection(prohibited)


def test_no_optimizer_exists():
    assert not (NEURAL_SOURCE / "optimizer.py").exists()
    assert not (NEURAL_SOURCE / "optimizers.py").exists()


def test_phase7_forward_extension_remains_untrained():
    source = "\n".join(path.read_text(encoding="utf-8") for path in NEURAL_SOURCE.glob("*.py"))
    tree = ast.parse(source)
    names = {node.name for node in ast.walk(tree) if isinstance(node, (ast.FunctionDef, ast.ClassDef))}
    assert "stable_softmax" in names
    assert "MFAINetwork" in names
    assert not {"backward", "fit", "train", "cross_entropy"}.intersection(names)


def test_phase9_candidate_model_weight_artifact_is_isolated():
    assert (ROOT / "models/model_v1_candidate/weights.npz").is_file()
    assert (ROOT / "models/model_v1_candidate/training_manifest.json").is_file()


def test_phase9_best_checkpoint_exists():
    assert (ROOT / "checkpoints/phase9/best_checkpoint.npz").is_file()
    assert (ROOT / "checkpoints/phase9/best_checkpoint_metadata.json").is_file()


def test_neural_training_histories_exist_only_in_authorized_candidate_bundles():
    candidates = list((ROOT / "models").rglob("*training*history*"))
    candidates += list((ROOT / "checkpoints").rglob("*training*history*"))
    candidates += list((ROOT / "metrics").glob("neural*training*history*"))
    assert set(candidates) == {
        ROOT / "models/model_v1_candidate/training_history.json",
        ROOT / "models/model_v1_optimized_candidate/training_history.json",
    }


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


def test_no_prohibited_framework_dependency_was_added():
    requirements = (ROOT / "requirements.txt").read_text(encoding="utf-8").lower()
    assert "numpy==" in requirements
    assert not any(name in requirements for name in ("tensorflow", "keras", "torch", "jax", "sklearn"))


def test_phase6_documentation_states_training_has_not_happened():
    document = (ROOT / "docs/NEURAL_NETWORK_MATHEMATICAL_FOUNDATION.md").read_text(encoding="utf-8")
    assert "How I can explain this to my professor" in document
    assert "have not happened yet" in document


def test_readme_preserves_phase6_as_historical_untrained_status():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "Phase 6 established the mathematical foundation" in readme
    assert "At that milestone, no neural-network training had occurred" in readme


def test_phase5_status_gate_is_durably_recorded():
    report = (ROOT / "docs/BASELINE_BENCHMARK_REPORT_V1.md").read_text(encoding="utf-8")
    assert "PHASE 5 STATUS: PASS" in report


def test_phase6_research_log_entry_is_complete():
    log = (ROOT / "docs/AI_RESEARCH_LOG.md").read_text(encoding="utf-8")
    assert "Phase 6 — From-Scratch Neural-Network Mathematical Foundation" in log
    assert "MFAI architecture implemented: PARTIAL / FOUNDATION ONLY" in log
    assert "PHASE 6 STATUS: PASS" in log


# Previous phase contracts remain present; their full suites are also rerun separately.
def test_phase1_contract_remains_present():
    assert (ROOT / "docs/SELF_AI_SPECIFICATION.md").is_file()


def test_phase2_contract_remains_present():
    assert FEATURE_SCHEMA_PATH.is_file() and LABEL_MAP_PATH.is_file()


def test_phase3_contract_remains_present():
    manifest = json.loads((ROOT / "data/dataset_manifest.json").read_text(encoding="utf-8"))
    assert manifest["synthetic_only"] is True and manifest["dataset_version"] == "1.0.0"


def test_phase4_contract_remains_present():
    manifest = json.loads((ROOT / "data/processed/processed_manifest_v1.json").read_text(encoding="utf-8"))
    assert manifest["feature_count"] == 40 and manifest["fitted_on"] == "training partition only"


def test_phase5_contract_remains_present_and_frozen():
    config = json.loads((BASELINE_ROOT / "config.json").read_text(encoding="utf-8"))
    assert config["baseline_name"] == "linear_softmax"
    assert config["baseline_parameter_notice"].startswith("Baseline parameters only")
