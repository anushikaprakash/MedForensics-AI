"""Transient neural diagnostics; no neural parameters are serialized."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from .architecture import NeuralArchitecture, count_parameters
from .backward import loss_and_backward
from .exceptions import ArchitectureValidationError
from .gradient_check import directional_sanity_check, numerical_gradient_check
from .initializers import (
    INITIALIZATION_METHOD,
    initialization_statistics,
    initialize_architecture_parameters,
    parameters_identical,
)
from .forward import forward_shape_trace
from .network import MFAINetwork
from .prediction import predictions_from_probabilities


def _x_shape(path: Path) -> tuple[int, int]:
    """Read only X from a processed NPZ; labels remain unopened."""
    with np.load(path, allow_pickle=False) as artifact:
        shape = tuple(int(value) for value in artifact["X"].shape)
    if len(shape) != 2:
        raise ArchitectureValidationError(f"processed X is not two-dimensional: {path}")
    return shape


def build_architecture_diagnostic(
    architecture: NeuralArchitecture,
    *,
    processed_manifest_path: str | Path,
    train_matrix_path: str | Path,
    validation_matrix_path: str | Path,
    test_matrix_path: str | Path,
    seed: int,
) -> dict[str, object]:
    """Build reproducible compatibility and initialization metadata in memory."""
    manifest_path = Path(processed_manifest_path)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    paths = {
        "train": Path(train_matrix_path),
        "validation": Path(validation_matrix_path),
        "test": Path(test_matrix_path),
    }
    shapes = {split: _x_shape(path) for split, path in paths.items()}
    expected_shapes = {
        "train": tuple(manifest["training_matrix_shape"]),
        "validation": tuple(manifest["validation_matrix_shape"]),
        "test": tuple(manifest["test_matrix_shape"]),
    }
    if shapes != expected_shapes:
        raise ArchitectureValidationError("processed X shapes do not match the Phase 4 manifest")

    first = initialize_architecture_parameters(architecture, seed=seed)
    repeat = initialize_architecture_parameters(architecture, seed=seed)
    different = initialize_architecture_parameters(architecture, seed=seed + 1)
    counts = count_parameters(architecture)
    weight_shapes = {item.layer_name: list(item.weights.shape) for item in first}
    bias_shapes = {item.layer_name: list(item.biases.shape) for item in first}
    finite = all(np.isfinite(item.weights).all() and np.isfinite(item.biases).all() for item in first)
    widths_compatible = all(shape[1] == architecture.input_features for shape in shapes.values())
    return {
        "architecture_name": architecture.name,
        "architecture_version": architecture.version,
        "input_width": architecture.input_features,
        "hidden_layer_widths": list(architecture.hidden_widths),
        "output_width": architecture.output_classes,
        "numerical_dtype": architecture.numerical_dtype,
        "weight_shapes": weight_shapes,
        "bias_shapes": bias_shapes,
        "weight_parameter_count": counts.weights,
        "bias_parameter_count": counts.biases,
        "total_parameter_count": counts.total,
        "initialization_method": INITIALIZATION_METHOD,
        "initialization_formula": "W ~ Normal(0, sqrt(2 / fan_in)); b = 0",
        "initialization_seed_for_diagnostic": int(seed),
        "initialization_statistics": initialization_statistics(first),
        "finite_parameters": finite,
        "same_seed_identical": parameters_identical(first, repeat),
        "different_seed_changes_weights": any(
            not np.array_equal(left.weights, right.weights)
            for left, right in zip(first, different, strict=True)
        ),
        "architecture_valid": True,
        "processed_matrix_shapes": {key: list(value) for key, value in shapes.items()},
        "processed_training_input_compatible": shapes["train"][1] == architecture.input_features,
        "processed_validation_input_compatible": shapes["validation"][1]
        == architecture.input_features,
        "processed_locked_test_input_compatible": shapes["test"][1]
        == architecture.input_features,
        "all_processed_inputs_compatible": widths_compatible,
        "label_output_compatible": manifest["label_schema_version"]
        == architecture.label_map_version,
        "locked_test_labels_read": False,
        "baseline_weights_loaded": False,
        "baseline_parameters_copied": False,
        "training_performed": False,
    }


def build_forward_diagnostic(
    network: MFAINetwork,
    sample_batch,
    *,
    sample_source: str,
) -> dict[str, object]:
    """Measure forward-only behavior without labels, updates, or performance metrics."""
    input_before = np.array(sample_batch, copy=True)
    weight_copies = [np.array(item.weights, copy=True) for item in network.parameters]
    bias_copies = [np.array(item.biases, copy=True) for item in network.parameters]
    result = network.forward(sample_batch, include_cache=True)
    predictions = predictions_from_probabilities(
        result.probabilities,
        network.label_map,
        architecture_version=network.architecture.version,
    )
    weights_unchanged = all(
        np.array_equal(before, parameter.weights)
        for before, parameter in zip(weight_copies, network.parameters, strict=True)
    )
    biases_unchanged = all(
        np.array_equal(before, parameter.biases)
        for before, parameter in zip(bias_copies, network.parameters, strict=True)
    )
    input_unchanged = np.array_equal(input_before, np.asarray(sample_batch))
    row_sums = result.probabilities.sum(axis=1)
    return {
        "diagnostic_label": "UNTRAINED DIAGNOSTIC OUTPUT",
        "architecture_version": network.architecture.version,
        "initialization_seed": network.initialization_seed,
        "input_width": network.architecture.input_features,
        "output_width": network.architecture.output_classes,
        "sample_source": sample_source,
        "sample_batch_size": int(result.logits.shape[0]),
        "input_shape": list(input_before.shape),
        "logits_shape": list(result.logits.shape),
        "probabilities_shape": list(result.probabilities.shape),
        "shape_trace": forward_shape_trace(result),
        "finite_logits": bool(np.isfinite(result.logits).all()),
        "finite_probabilities": bool(np.isfinite(result.probabilities).all()),
        "logits_nan_count": int(np.isnan(result.logits).sum()),
        "logits_infinity_count": int(np.isinf(result.logits).sum()),
        "probabilities_nan_count": int(np.isnan(result.probabilities).sum()),
        "probabilities_infinity_count": int(np.isinf(result.probabilities).sum()),
        "minimum_probability": float(np.min(result.probabilities)),
        "maximum_probability": float(np.max(result.probabilities)),
        "maximum_probability_row_sum_error": float(np.max(np.abs(row_sums - 1.0))),
        "weights_unchanged": weights_unchanged,
        "biases_unchanged": biases_unchanged,
        "parameters_unchanged": weights_unchanged and biases_unchanged,
        "input_unchanged": input_unchanged,
        "untrained_prediction_example": predictions[0].as_dict(),
        "trained": False,
        "training_performed": False,
        "performance_metrics_calculated": False,
        "baseline_weights_loaded": False,
        "locked_test_used": False,
    }


def _gradient_arrays_equal(left, right) -> bool:
    """Compare two transparent gradient sets exactly for reproducibility checks."""
    return bool(
        np.array_equal(left.d_input, right.d_input)
        and all(
            first.layer_name == second.layer_name
            and np.array_equal(first.d_weights, second.d_weights)
            and np.array_equal(first.d_biases, second.d_biases)
            for first, second in zip(left.layers, right.layers, strict=True)
        )
    )


def build_backpropagation_diagnostic(
    toy_network: MFAINetwork,
    toy_inputs,
    toy_targets,
    full_network: MFAINetwork,
    training_inputs,
    training_targets,
    *,
    training_batch_source: str,
) -> dict[str, object]:
    """Build Phase 8 gradient evidence without updates or performance evaluation."""
    toy_X_before = np.array(toy_inputs, copy=True)
    toy_y_before = np.array(toy_targets, copy=True)
    parameter_copies = [
        (np.array(item.weights, copy=True), np.array(item.biases, copy=True))
        for item in toy_network.parameters
    ]
    toy_result = loss_and_backward(toy_network, toy_inputs, toy_targets)
    gradient_report = numerical_gradient_check(toy_network, toy_inputs, toy_targets)
    direction = directional_sanity_check(toy_network, toy_inputs, toy_targets)

    repeat_network = MFAINetwork(
        architecture=toy_network.architecture,
        parameters=initialize_architecture_parameters(
            toy_network.architecture,
            seed=toy_network.initialization_seed,
        ),
        initialization_seed=toy_network.initialization_seed,
        label_map=toy_network.label_map,
    )
    repeat_result = loss_and_backward(repeat_network, toy_inputs, toy_targets)
    full_result = loss_and_backward(full_network, training_inputs, training_targets)
    toy_gradients = toy_result.backward_result.gradients
    full_gradients = full_result.backward_result.gradients
    parameters_unchanged = all(
        np.array_equal(parameter.weights, weights)
        and np.array_equal(parameter.biases, biases)
        for parameter, (weights, biases) in zip(
            toy_network.parameters, parameter_copies, strict=True
        )
    )

    return {
        "diagnostic_label": "UNTRAINED BACKPROPAGATION MATHEMATICS DIAGNOSTIC",
        "architecture_version": full_network.architecture.version,
        "diagnostic_seed": toy_network.initialization_seed,
        "toy_architecture_widths": [
            toy_network.architecture.input_features,
            *toy_network.architecture.hidden_widths,
            toy_network.architecture.output_classes,
        ],
        "toy_batch_size": int(np.asarray(toy_inputs).shape[0]),
        "toy_loss": toy_result.loss,
        "toy_gradient_shapes": toy_gradients.shape_contract(),
        "finite_gradients": toy_gradients.all_finite() and full_gradients.all_finite(),
        "gradient_check_epsilon": gradient_report.epsilon,
        "gradient_check_tolerance": gradient_report.tolerance,
        "relative_error_formula": "|analytical-numerical| / max(1e-12, |analytical|+|numerical|)",
        "maximum_absolute_error": gradient_report.maximum_absolute_error,
        "maximum_relative_error": gradient_report.maximum_relative_error,
        "gradient_check_pass": gradient_report.passed,
        "gradient_checks": [
            {
                "layer": item.layer_name,
                "parameter": item.parameter_name,
                "index": list(item.index),
                "analytical": item.analytical,
                "numerical": item.numerical,
                "absolute_error": item.absolute_error,
                "relative_error": item.relative_error,
            }
            for item in gradient_report.checked_values
        ],
        "relu_boundary_policy": "reject fixture if any hidden |Z| <= 10 * finite-difference epsilon",
        "relu_boundary_tolerance": gradient_report.relu_boundary_tolerance,
        "minimum_absolute_hidden_pre_activation": (
            gradient_report.minimum_absolute_hidden_pre_activation
        ),
        "directional_sanity": {
            "step": direction.step,
            "base_loss": direction.base_loss,
            "negative_gradient_loss": direction.negative_gradient_loss,
            "positive_gradient_loss": direction.positive_gradient_loss,
            "pass": direction.passed,
            "updated_parameters_saved": False,
        },
        "full_architecture_training_batch_smoke": {
            "source": training_batch_source,
            "batch_size": int(np.asarray(training_inputs).shape[0]),
            "input_shape": list(np.asarray(training_inputs).shape),
            "loss": full_result.loss,
            "gradient_shapes": full_gradients.shape_contract(),
            "all_gradients_finite": full_gradients.all_finite(),
            "gradient_shapes_valid": all(
                item.d_weights.shape == parameter.weights.shape
                and item.d_biases.shape == parameter.biases.shape
                for item, parameter in zip(
                    full_gradients.layers, full_network.parameters, strict=True
                )
            ),
        },
        "parameters_unchanged": parameters_unchanged,
        "inputs_unchanged": np.array_equal(toy_X_before, np.asarray(toy_inputs)),
        "labels_unchanged": np.array_equal(toy_y_before, np.asarray(toy_targets)),
        "same_seed_loss_identical": toy_result.loss == repeat_result.loss,
        "same_seed_gradients_identical": _gradient_arrays_equal(
            toy_gradients, repeat_result.backward_result.gradients
        ),
        "training_performed": False,
        "optimizer_implemented": False,
        "production_parameter_updates_implemented": False,
        "baseline_weights_loaded": False,
        "validation_labels_used": False,
        "locked_test_labels_used": False,
        "performance_metrics_calculated": False,
    }
