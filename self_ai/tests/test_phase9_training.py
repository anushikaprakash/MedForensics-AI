"""Phase 9 from-scratch optimizer, batching, training, checkpoint, and artifact tests."""

import ast
from dataclasses import replace
import inspect
import json
from pathlib import Path

import numpy as np
import pytest

from self_ai.src.data_generation.hashing import sha256_file
from self_ai.src.neural_network.architecture import DenseLayerSpec, NeuralArchitecture, load_canonical_architecture
from self_ai.src.neural_network.backward import loss_and_backward
from self_ai.src.neural_network.gradients import GradientSet, LayerGradients
from self_ai.src.neural_network.initializers import initialize_architecture_parameters
from self_ai.src.neural_network.losses import categorical_cross_entropy
from self_ai.src.neural_network.network import MFAINetwork
from self_ai.src.neural_network.parameters import DenseParameters
from self_ai.src.neural_network.prediction import CanonicalLabelMap
from self_ai.src.training.artifact_io import verify_candidate_hash_manifest
from self_ai.src.training.batching import epoch_permutation, iterate_minibatches
from self_ai.src.training.checkpoint import (
    assign_parameters,
    copy_parameters,
    load_best_checkpoint,
    load_parameter_file,
    save_best_checkpoint,
    write_parameter_file,
)
from self_ai.src.training.early_stopping import EarlyStopping
from self_ai.src.training.exceptions import CheckpointError, OptimizerError, TrainingDataError
from self_ai.src.training.history import EpochRecord, TrainingHistory
from self_ai.src.training.optimizer import apply_gradient_descent
from self_ai.src.training.trainer import evaluate_network, train_network
from self_ai.src.training.training_config import load_training_config
from self_ai.src.training.validators import TrainValidationData


ROOT = Path(__file__).resolve().parents[1]
TRAINING_SOURCE = ROOT / "src/training"
CONFIG_PATH = ROOT / "config/training_config_v1.json"
CANDIDATE_ROOT = ROOT / "models/model_v1_candidate"
CHECKPOINT_ROOT = ROOT / "checkpoints/phase9"


@pytest.fixture(scope="module")
def training_config():
    return load_training_config(CONFIG_PATH)


@pytest.fixture(scope="module")
def toy_architecture():
    return NeuralArchitecture(
        name="Phase 9 toy classifier",
        version="toy-training-v1",
        input_features=2,
        output_classes=2,
        layers=(
            DenseLayerSpec("dense_1", 2, 4, "relu"),
            DenseLayerSpec("dense_output", 4, 2, None),
        ),
        numerical_dtype="float64",
        feature_schema_version="toy-v1",
        label_map_version="toy-v1",
    )


def _toy_network(architecture, seed=91):
    return MFAINetwork(
        architecture,
        initialize_architecture_parameters(architecture, seed=seed),
        seed,
        CanonicalLabelMap("toy-v1", ("NEGATIVE", "POSITIVE")),
    )


@pytest.fixture(scope="module")
def toy_data():
    X_train = np.array(
        [[-2.0, -1.0], [-1.0, -2.0], [-1.5, -1.0], [-1.0, -1.5],
         [1.0, 1.0], [1.0, 2.0], [2.0, 1.0], [1.5, 1.5]],
        dtype=np.float64,
    )
    y_train = np.array([0, 0, 0, 0, 1, 1, 1, 1], dtype=np.int64)
    X_validation = np.array([[-1.75, -1.25], [-1.25, -1.75], [1.25, 1.75], [1.75, 1.25]])
    y_validation = np.array([0, 0, 1, 1], dtype=np.int64)
    return TrainValidationData(
        X_train,
        y_train,
        np.array([f"train-{i}" for i in range(8)]),
        X_validation,
        y_validation,
        np.array([f"validation-{i}" for i in range(4)]),
        2,
        2,
    )


@pytest.fixture(scope="module")
def toy_config(training_config):
    return replace(
        training_config,
        batch_size=2,
        learning_rate=0.1,
        maximum_epochs=40,
        patience=5,
        minimum_delta=1e-5,
        initialization_seed=91,
        shuffle_seed=44,
        dataset_version="toy-v1",
    )


@pytest.fixture(scope="module")
def toy_training_result(toy_architecture, toy_data, toy_config):
    network = _toy_network(toy_architecture)
    result = train_network(
        network,
        toy_data,
        toy_config,
        training_config_hash="a" * 64,
    )
    return network, result


@pytest.fixture
def single_parameter_gradient():
    parameter = DenseParameters(np.array([[1.0, 2.0], [3.0, 4.0]]), np.array([0.5, -0.5]), 2, 2, "dense")
    layer = LayerGradients("dense", np.array([[0.1, -0.2], [0.3, -0.4]]), np.array([0.2, -0.1]), 2, 2)
    gradients = GradientSet((layer,), np.zeros((1, 2)))
    return parameter, gradients


# Phase gate and frozen configuration
def test_phase8_status_is_pass():
    assert "PHASE 8 STATUS: PASS" in (ROOT / "docs/AI_RESEARCH_LOG.md").read_text(encoding="utf-8")


def test_phase8_gradient_diagnostic_passed():
    diagnostic = json.loads((ROOT / "metrics/backpropagation_v1_diagnostic.json").read_text())
    assert diagnostic["gradient_check_pass"] is True
    assert diagnostic["maximum_relative_error"] < diagnostic["gradient_check_tolerance"]


def test_training_config_was_frozen_before_training(training_config):
    assert training_config.frozen_before_first_real_training is True


def test_training_config_contains_one_predeclared_choice(training_config):
    assert training_config.batch_size == 64
    assert training_config.learning_rate == 0.05
    assert training_config.maximum_epochs == 300
    assert training_config.patience == 30
    assert training_config.minimum_delta == 1e-5


def test_selection_is_validation_loss_only(training_config):
    assert training_config.selection_metric == "validation_loss"
    assert training_config.selection_direction == "lower_is_better"


# Parameter update
def test_matching_gradient_updates_weights_correctly(single_parameter_gradient):
    parameter, gradients = single_parameter_gradient
    expected = parameter.weights - 0.5 * gradients.layers[0].d_weights
    apply_gradient_descent((parameter,), gradients, learning_rate=0.5)
    np.testing.assert_allclose(parameter.weights, expected)


def test_matching_gradient_updates_biases_correctly(single_parameter_gradient):
    parameter, gradients = single_parameter_gradient
    expected = parameter.biases - 0.5 * gradients.layers[0].d_biases
    apply_gradient_descent((parameter,), gradients, learning_rate=0.5)
    np.testing.assert_allclose(parameter.biases, expected)


def test_zero_gradient_leaves_parameters_unchanged():
    parameter = DenseParameters(np.eye(2), np.ones(2), 2, 2, "dense")
    gradients = GradientSet((LayerGradients("dense", np.zeros((2, 2)), np.zeros(2), 2, 2),), np.zeros((1, 2)))
    before = (parameter.weights.copy(), parameter.biases.copy())
    apply_gradient_descent((parameter,), gradients, learning_rate=0.1)
    np.testing.assert_array_equal(parameter.weights, before[0])
    np.testing.assert_array_equal(parameter.biases, before[1])


def test_wrong_weight_gradient_shape_is_rejected(single_parameter_gradient):
    parameter, gradients = single_parameter_gradient
    gradients.layers[0].d_weights = np.zeros((1, 2))
    with pytest.raises(OptimizerError, match="weight gradient shape"):
        apply_gradient_descent((parameter,), gradients, learning_rate=0.1)


def test_wrong_bias_gradient_shape_is_rejected(single_parameter_gradient):
    parameter, gradients = single_parameter_gradient
    gradients.layers[0].d_biases = np.zeros(1)
    with pytest.raises(OptimizerError, match="bias gradient shape"):
        apply_gradient_descent((parameter,), gradients, learning_rate=0.1)


def test_nan_gradient_is_rejected(single_parameter_gradient):
    parameter, gradients = single_parameter_gradient
    gradients.layers[0].d_weights[0, 0] = np.nan
    with pytest.raises(OptimizerError, match="NaN or infinity"):
        apply_gradient_descent((parameter,), gradients, learning_rate=0.1)


def test_infinite_gradient_is_rejected(single_parameter_gradient):
    parameter, gradients = single_parameter_gradient
    gradients.layers[0].d_biases[0] = np.inf
    with pytest.raises(OptimizerError, match="NaN or infinity"):
        apply_gradient_descent((parameter,), gradients, learning_rate=0.1)


@pytest.mark.parametrize("learning_rate", [0.0, -0.1, np.nan, np.inf])
def test_invalid_learning_rate_is_rejected(single_parameter_gradient, learning_rate):
    parameter, gradients = single_parameter_gradient
    with pytest.raises(OptimizerError, match="greater than zero"):
        apply_gradient_descent((parameter,), gradients, learning_rate=learning_rate)


def test_gradient_arrays_are_not_mutated(single_parameter_gradient):
    parameter, gradients = single_parameter_gradient
    before = (gradients.layers[0].d_weights.copy(), gradients.layers[0].d_biases.copy())
    apply_gradient_descent((parameter,), gradients, learning_rate=0.1)
    np.testing.assert_array_equal(gradients.layers[0].d_weights, before[0])
    np.testing.assert_array_equal(gradients.layers[0].d_biases, before[1])


def test_parameter_metadata_remains_unchanged(single_parameter_gradient):
    parameter, gradients = single_parameter_gradient
    metadata = (parameter.layer_name, parameter.input_size, parameter.output_size)
    apply_gradient_descent((parameter,), gradients, learning_rate=0.1)
    assert (parameter.layer_name, parameter.input_size, parameter.output_size) == metadata


# Single learning step
def test_single_appropriate_step_reduces_toy_loss(toy_architecture, toy_data):
    network = _toy_network(toy_architecture)
    before = categorical_cross_entropy(network.forward(toy_data.X_train).probabilities, toy_data.y_train)
    backward = loss_and_backward(network, toy_data.X_train, toy_data.y_train)
    apply_gradient_descent(network.parameters, backward.backward_result.gradients, learning_rate=0.01)
    after = categorical_cross_entropy(network.forward(toy_data.X_train).probabilities, toy_data.y_train)
    assert after < before


def test_single_step_changes_parameters(toy_architecture, toy_data):
    network = _toy_network(toy_architecture)
    before = [item.weights.copy() for item in network.parameters]
    backward = loss_and_backward(network, toy_data.X_train, toy_data.y_train)
    apply_gradient_descent(network.parameters, backward.backward_result.gradients, learning_rate=0.01)
    assert all(not np.array_equal(saved, item.weights) for saved, item in zip(before, network.parameters, strict=True))


# Batching
def test_every_sample_appears_once_per_epoch(toy_data):
    batches = list(iterate_minibatches(toy_data.X_train, toy_data.y_train, toy_data.sample_ids_train, batch_size=3, shuffle_seed=7, epoch=1))
    indices = np.concatenate([batch.indices for batch in batches])
    np.testing.assert_array_equal(np.sort(indices), np.arange(8))


def test_no_accidental_batch_duplication(toy_data):
    ids = np.concatenate([batch.sample_ids for batch in iterate_minibatches(toy_data.X_train, toy_data.y_train, toy_data.sample_ids_train, batch_size=3, shuffle_seed=7, epoch=1)])
    assert np.unique(ids).size == ids.size


def test_no_training_sample_is_dropped(toy_data):
    ids = np.concatenate([batch.sample_ids for batch in iterate_minibatches(toy_data.X_train, toy_data.y_train, toy_data.sample_ids_train, batch_size=3, shuffle_seed=7, epoch=1)])
    assert set(ids) == set(toy_data.sample_ids_train)


def test_batch_alignment_is_maintained():
    X = np.arange(20).reshape(10, 2)
    y = np.arange(10)
    ids = np.array([str(i) for i in range(10)])
    for batch in iterate_minibatches(X, y, ids, batch_size=4, shuffle_seed=9, epoch=2):
        for row, label, identifier in zip(batch.X, batch.y, batch.sample_ids, strict=True):
            assert row[0] // 2 == label == int(identifier)


def test_final_partial_batch_is_allowed():
    batches = list(iterate_minibatches(np.zeros((10, 2)), np.arange(10), np.array([str(i) for i in range(10)]), batch_size=4, shuffle_seed=1, epoch=1))
    assert [len(batch.y) for batch in batches] == [4, 4, 2]


def test_same_seed_gives_same_order():
    np.testing.assert_array_equal(epoch_permutation(30, shuffle_seed=14, epoch=3), epoch_permutation(30, shuffle_seed=14, epoch=3))


def test_different_seed_changes_order():
    assert not np.array_equal(epoch_permutation(30, shuffle_seed=14, epoch=3), epoch_permutation(30, shuffle_seed=15, epoch=3))


def test_different_epoch_changes_order():
    assert not np.array_equal(epoch_permutation(30, shuffle_seed=14, epoch=3), epoch_permutation(30, shuffle_seed=14, epoch=4))


def test_invalid_permutation_is_rejected():
    with pytest.raises(TrainingDataError, match="every row exactly once"):
        list(iterate_minibatches(np.zeros((4, 2)), np.arange(4), np.array(list("abcd")), batch_size=2, shuffle_seed=1, epoch=1, permutation=np.array([0, 0, 1, 2])))


# Training loop
def test_epoch_loop_runs_on_toy_dataset(toy_training_result):
    _, result = toy_training_result
    assert result.epochs_completed >= 1


def test_history_length_matches_completed_epochs(toy_training_result):
    _, result = toy_training_result
    assert len(result.history.records) == result.epochs_completed


def test_training_losses_remain_finite(toy_training_result):
    assert all(np.isfinite(item.training_loss) for item in toy_training_result[1].history.records)


def test_validation_losses_remain_finite(toy_training_result):
    assert all(np.isfinite(item.validation_loss) for item in toy_training_result[1].history.records)


def test_gradient_norms_remain_finite(toy_training_result):
    assert all(np.isfinite(item.maximum_gradient_norm) for item in toy_training_result[1].history.records)


def test_trained_parameters_remain_finite(toy_training_result):
    network, result = toy_training_result
    assert result.all_parameters_finite is True
    assert all(np.isfinite(p.weights).all() and np.isfinite(p.biases).all() for p in network.parameters)


def test_toy_training_marks_network_trained(toy_training_result):
    assert toy_training_result[0].trained is True


def test_toy_training_improves_loss(toy_training_result):
    result = toy_training_result[1]
    assert result.restored_training.loss < result.initial_training.loss


# Validation isolation and test lock
def test_validation_evaluation_does_not_call_backward(monkeypatch, toy_architecture, toy_data):
    import self_ai.src.training.trainer as trainer_module
    monkeypatch.setattr(trainer_module, "loss_and_backward", lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("backward called")))
    snapshot = evaluate_network(_toy_network(toy_architecture), toy_data.X_validation, toy_data.y_validation, class_names=("NEGATIVE", "POSITIVE"), partition_name="validation")
    assert np.isfinite(snapshot.loss)


def test_validation_evaluation_does_not_update_parameters(toy_architecture, toy_data):
    network = _toy_network(toy_architecture)
    before = [(p.weights.copy(), p.biases.copy()) for p in network.parameters]
    evaluate_network(network, toy_data.X_validation, toy_data.y_validation, class_names=("NEGATIVE", "POSITIVE"), partition_name="validation")
    assert all(np.array_equal(p.weights, w) and np.array_equal(p.biases, b) for p, (w, b) in zip(network.parameters, before, strict=True))


def test_validation_samples_never_enter_training_batches(toy_data):
    validation_ids = set(toy_data.sample_ids_validation)
    training_ids = {identifier for batch in iterate_minibatches(toy_data.X_train, toy_data.y_train, toy_data.sample_ids_train, batch_size=3, shuffle_seed=2, epoch=1) for identifier in batch.sample_ids}
    assert validation_ids.isdisjoint(training_ids)


def test_evaluation_rejects_any_partition_other_than_train_or_validation(toy_architecture, toy_data):
    with pytest.raises(TrainingDataError, match="restricted"):
        evaluate_network(_toy_network(toy_architecture), toy_data.X_validation, toy_data.y_validation, class_names=("NEGATIVE", "POSITIVE"), partition_name="locked")


def test_locked_matrix_is_never_opened_by_training_source():
    source = "\n".join(path.read_text(encoding="utf-8") for path in TRAINING_SOURCE.glob("*.py"))
    assert "test_matrix_v1.npz" not in source
    assert "X_test" not in source
    assert "y_test" not in source


def test_model_selection_api_accepts_validation_loss_only():
    parameters = inspect.signature(EarlyStopping.observe_validation_loss).parameters
    assert set(parameters) == {"self", "epoch", "validation_loss"}


def test_training_history_contains_no_test_metric(toy_training_result):
    assert all(not any(key.startswith("test") for key in record) for record in toy_training_result[1].history.as_list())


def test_config_records_locked_test_unevaluated(training_config):
    assert training_config.test_evaluated is False


# Early stopping
def test_improvement_resets_patience():
    state = EarlyStopping(3, 0.01)
    state.observe_validation_loss(epoch=1, validation_loss=1.0)
    state.observe_validation_loss(epoch=2, validation_loss=1.0)
    improved, _ = state.observe_validation_loss(epoch=3, validation_loss=0.8)
    assert improved and state.epochs_without_improvement == 0


def test_no_improvement_increments_patience():
    state = EarlyStopping(3, 0.01)
    state.observe_validation_loss(epoch=1, validation_loss=1.0)
    state.observe_validation_loss(epoch=2, validation_loss=0.995)
    assert state.epochs_without_improvement == 1


def test_patience_threshold_stops_training():
    state = EarlyStopping(2, 0.01)
    state.observe_validation_loss(epoch=1, validation_loss=1.0)
    state.observe_validation_loss(epoch=2, validation_loss=1.0)
    _, stopped = state.observe_validation_loss(epoch=3, validation_loss=1.0)
    assert stopped is True


def test_best_epoch_tracks_lowest_improving_validation_loss():
    state = EarlyStopping(3, 0.01)
    for epoch, loss in enumerate([1.0, 0.8, 0.805, 0.7], start=1):
        state.observe_validation_loss(epoch=epoch, validation_loss=loss)
    assert state.best_epoch == 4
    assert state.best_validation_loss == 0.7


def test_best_model_is_restored(toy_training_result):
    network, result = toy_training_result
    inputs = np.array([[-1.0, -1.0], [1.0, 1.0]])
    current = evaluate_network(
        network,
        inputs,
        np.array([0, 1]),
        class_names=("NEGATIVE", "POSITIVE"),
        partition_name="validation",
    )
    assert result.best_checkpoint_restored is True
    assert np.isfinite(current.loss)


# Checkpointing
def test_checkpoint_shapes_are_correct(tmp_path, toy_architecture):
    network = _toy_network(toy_architecture)
    save_best_checkpoint(tmp_path, network.parameters, toy_architecture, epoch=2, validation_loss=0.4, dataset_version="toy-v1", training_config_hash="b" * 64)
    loaded, _ = load_best_checkpoint(tmp_path, toy_architecture, expected_training_config_hash="b" * 64)
    assert [p.weights.shape for p in loaded] == [p.weights.shape for p in network.parameters]


def test_checkpoint_architecture_metadata_is_correct(tmp_path, toy_architecture):
    network = _toy_network(toy_architecture)
    metadata = save_best_checkpoint(tmp_path, network.parameters, toy_architecture, epoch=2, validation_loss=0.4, dataset_version="toy-v1", training_config_hash="b" * 64)
    assert metadata["architecture_version"] == toy_architecture.version
    assert metadata["epoch"] == 2


def test_checkpoint_hash_verifies(tmp_path, toy_architecture):
    network = _toy_network(toy_architecture)
    metadata = save_best_checkpoint(tmp_path, network.parameters, toy_architecture, epoch=2, validation_loss=0.4, dataset_version="toy-v1", training_config_hash="b" * 64)
    assert sha256_file(tmp_path / "best_checkpoint.npz") == metadata["parameter_file_sha256"]


def test_corrupted_checkpoint_is_rejected(tmp_path, toy_architecture):
    network = _toy_network(toy_architecture)
    save_best_checkpoint(tmp_path, network.parameters, toy_architecture, epoch=2, validation_loss=0.4, dataset_version="toy-v1", training_config_hash="b" * 64)
    with (tmp_path / "best_checkpoint.npz").open("ab") as stream:
        stream.write(b"corruption")
    with pytest.raises(CheckpointError, match="hash verification"):
        load_best_checkpoint(tmp_path, toy_architecture, expected_training_config_hash="b" * 64)


def test_incompatible_architecture_is_rejected(tmp_path, toy_architecture):
    network = _toy_network(toy_architecture)
    save_best_checkpoint(tmp_path, network.parameters, toy_architecture, epoch=2, validation_loss=0.4, dataset_version="toy-v1", training_config_hash="b" * 64)
    changed = replace(toy_architecture, version="other")
    with pytest.raises(CheckpointError, match="architecture version"):
        load_best_checkpoint(tmp_path, changed, expected_training_config_hash="b" * 64)


def test_parameter_file_uses_transparent_npz(tmp_path, toy_architecture):
    network = _toy_network(toy_architecture)
    path = tmp_path / "weights.npz"
    write_parameter_file(path, network.parameters)
    with np.load(path, allow_pickle=False) as artifact:
        assert set(artifact.files) == {"dense_1__weights", "dense_1__biases", "dense_output__weights", "dense_output__biases"}


def test_parameter_assignment_restores_exact_values(toy_architecture):
    network = _toy_network(toy_architecture)
    saved = copy_parameters(network.parameters)
    network.parameters[0].weights += 1.0
    assign_parameters(network.parameters, saved)
    assert np.array_equal(network.parameters[0].weights, saved[0].weights)


# From-scratch provenance and reproducibility
def test_initial_parameter_hash_can_be_recorded(tmp_path, toy_architecture):
    network = _toy_network(toy_architecture)
    digest = write_parameter_file(tmp_path / "initial.npz", network.parameters)
    assert digest == sha256_file(tmp_path / "initial.npz")


def test_trained_parameter_hash_differs_on_learnable_fixture(tmp_path, toy_training_result):
    network, result = toy_training_result
    initial = write_parameter_file(tmp_path / "initial.npz", result.initial_parameters)
    trained = write_parameter_file(tmp_path / "trained.npz", network.parameters)
    assert initial != trained


def test_baseline_weights_are_not_loaded_by_training_source():
    source = "\n".join(path.read_text(encoding="utf-8") for path in TRAINING_SOURCE.glob("*.py"))
    assert "linear_softmax_v1/weights.npz" not in source
    assert "majority_v1/weights" not in source


def test_trained_fixture_derives_from_seeded_mfai_initialization(toy_training_result):
    _, result = toy_training_result
    expected = initialize_architecture_parameters(toy_training_result[0].architecture, seed=91)
    assert all(np.array_equal(a.weights, b.weights) for a, b in zip(result.initial_parameters, expected, strict=True))


def test_same_complete_toy_run_reproduces_history(toy_architecture, toy_data, toy_config, toy_training_result):
    repeat = train_network(_toy_network(toy_architecture), toy_data, toy_config, training_config_hash="a" * 64)
    assert repeat.history.as_list() == toy_training_result[1].history.as_list()


def test_same_complete_toy_run_reproduces_parameters(toy_architecture, toy_data, toy_config, toy_training_result):
    repeat_network = _toy_network(toy_architecture)
    train_network(repeat_network, toy_data, toy_config, training_config_hash="a" * 64)
    assert all(np.array_equal(a.weights, b.weights) and np.array_equal(a.biases, b.biases) for a, b in zip(repeat_network.parameters, toy_training_result[0].parameters, strict=True))


def test_no_unsafe_pickle_loading_in_training_source():
    source = "\n".join(path.read_text(encoding="utf-8") for path in TRAINING_SOURCE.glob("*.py"))
    assert "pickle.load" not in source
    assert "allow_pickle=True" not in source


# Compliance
def test_no_prohibited_training_framework_imports():
    forbidden = {"tensorflow", "keras", "torch", "jax", "optax", "sklearn", "scipy", "transformers", "openai"}
    found = []
    for path in TRAINING_SOURCE.glob("*.py"):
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


@pytest.mark.parametrize("term", ["tensorflow", "keras", "torch.optim", "optax", "sgdclassifier", "automl", "load_pretrained"])
def test_prohibited_training_shortcut_is_absent(term):
    source = "\n".join(path.read_text(encoding="utf-8").lower() for path in TRAINING_SOURCE.glob("*.py"))
    assert term not in source


def test_no_prohibited_dependency_added():
    requirements = (ROOT / "requirements.txt").read_text(encoding="utf-8").lower()
    assert not any(name in requirements for name in ("tensorflow", "keras", "torch", "jax", "optax", "sklearn", "scipy"))


# Previous phase contracts
@pytest.mark.parametrize(
    "path",
    [
        "docs/SELF_AI_SPECIFICATION.md",
        "config/feature_schema_v1.json",
        "data/dataset_manifest.json",
        "data/processed/processed_manifest_v1.json",
        "baselines/linear_softmax_v1/weights.npz",
        "docs/NEURAL_NETWORK_MATHEMATICAL_FOUNDATION.md",
        "docs/NEURAL_NETWORK_FORWARD_PROPAGATION.md",
        "docs/BACKPROPAGATION_MATHEMATICS.md",
    ],
)
def test_previous_phase_contract_remains_present(path):
    assert (ROOT / path).is_file()


# Recorded real candidate acceptance (deselected before the first real run)
def test_recorded_candidate_contains_all_required_files():
    required = {"weights.npz", "model_config.json", "training_manifest.json", "training_history.json", "validation_metrics.json", "artifact_hashes.json", "README.md"}
    assert required == {path.name for path in CANDIDATE_ROOT.iterdir() if path.is_file()}


def test_recorded_candidate_artifact_hashes_verify():
    assert all(verify_candidate_hash_manifest(CANDIDATE_ROOT).values())


def test_recorded_candidate_manifest_proves_learning():
    manifest = json.loads((CANDIDATE_ROOT / "training_manifest.json").read_text())
    assert manifest["initial_parameter_hash"] != manifest["trained_parameter_hash"]
    assert all(value > 0.0 for value in manifest["weight_change_norms"].values())


def test_recorded_candidate_manifest_keeps_test_locked():
    manifest = json.loads((CANDIDATE_ROOT / "training_manifest.json").read_text())
    assert manifest["test_evaluated"] is False
    assert manifest["test_labels_read"] is False
    assert manifest["test_used_for_training"] is False
    assert manifest["test_used_for_tuning"] is False


def test_recorded_candidate_reproducibility_is_complete():
    values = json.loads((CANDIDATE_ROOT / "training_manifest.json").read_text())["reproducibility"]
    assert values and all(values.values())


def test_recorded_candidate_history_is_real_and_finite():
    history = json.loads((CANDIDATE_ROOT / "training_history.json").read_text())["records"]
    assert history
    assert all(np.isfinite(item["training_loss"]) and np.isfinite(item["validation_loss"]) for item in history)


def test_recorded_candidate_checkpoint_loads():
    manifest = json.loads((CANDIDATE_ROOT / "training_manifest.json").read_text())
    loaded, metadata = load_best_checkpoint(CHECKPOINT_ROOT, load_canonical_architecture(), expected_training_config_hash=manifest["training_config_hash"])
    assert len(loaded) == 3
    assert metadata["epoch"] == manifest["best_epoch"]


def test_recorded_candidate_plots_exist():
    for name in ("loss_curve.png", "accuracy_curve.png", "validation_macro_f1_curve.png"):
        assert (ROOT / "metrics/training_v1" / name).is_file()


def test_recorded_candidate_report_and_research_log_exist():
    assert (ROOT / "docs/MFAI_FIRST_TRAINING_REPORT_V1.md").is_file()
    log = (ROOT / "docs/AI_RESEARCH_LOG.md").read_text(encoding="utf-8")
    assert "PHASE 9 STATUS: PASS" in log
