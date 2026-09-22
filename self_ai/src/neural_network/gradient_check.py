"""Finite-difference and directional diagnostics for verified analytical gradients."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .backward import loss_and_backward
from .exceptions import GradientCheckError
from .losses import categorical_cross_entropy
from .network import MFAINetwork
from .parameters import DenseParameters


GRADIENT_CHECK_EPSILON = 1e-5
GRADIENT_CHECK_TOLERANCE = 1e-5
RELU_BOUNDARY_MULTIPLIER = 10.0


@dataclass(frozen=True, slots=True)
class GradientCheckEntry:
    layer_name: str
    parameter_name: str
    index: tuple[int, ...]
    analytical: float
    numerical: float
    absolute_error: float
    relative_error: float


@dataclass(frozen=True, slots=True)
class GradientCheckReport:
    epsilon: float
    tolerance: float
    relu_boundary_tolerance: float
    minimum_absolute_hidden_pre_activation: float
    checked_values: tuple[GradientCheckEntry, ...]
    maximum_absolute_error: float
    maximum_relative_error: float
    passed: bool
    parameters_unchanged: bool


@dataclass(frozen=True, slots=True)
class DirectionalSanityResult:
    step: float
    base_loss: float
    negative_gradient_loss: float
    positive_gradient_loss: float
    passed: bool
    original_parameters_unchanged: bool


def _loss(network: MFAINetwork, inputs, targets) -> float:
    """Evaluate only the forward/loss path so finite differences stay independent."""
    return categorical_cross_entropy(network.forward(inputs).probabilities, targets)


def _largest_gradient_indices(gradient: np.ndarray, count: int) -> tuple[tuple[int, ...], ...]:
    flat = np.abs(gradient).reshape(-1)
    selected = np.argsort(flat, kind="stable")[-min(count, flat.size) :][::-1]
    return tuple(tuple(int(value) for value in np.unravel_index(int(index), gradient.shape)) for index in selected)


def numerical_gradient_check(
    network: MFAINetwork,
    inputs,
    targets,
    *,
    epsilon: float = GRADIENT_CHECK_EPSILON,
    tolerance: float = GRADIENT_CHECK_TOLERANCE,
    checks_per_array: int = 2,
) -> GradientCheckReport:
    """Compare selected analytical dW/db values with central finite differences."""
    if not np.isfinite(epsilon) or epsilon <= 0.0:
        raise GradientCheckError("gradient-check epsilon must be finite and positive")
    if not np.isfinite(tolerance) or tolerance <= 0.0:
        raise GradientCheckError("gradient-check tolerance must be finite and positive")
    if checks_per_array < 1:
        raise GradientCheckError("checks_per_array must be positive")

    analytical_result = loss_and_backward(network, inputs, targets)
    cache = analytical_result.forward_result.cache
    hidden_values = [
        np.abs(state.pre_activation).reshape(-1)
        for state in cache.layers
        if state.activation == "relu"
    ]
    minimum_boundary_distance = (
        float(min(np.min(values) for values in hidden_values))
        if hidden_values
        else float("inf")
    )
    boundary_tolerance = RELU_BOUNDARY_MULTIPLIER * epsilon
    if minimum_boundary_distance <= boundary_tolerance:
        raise GradientCheckError(
            "gradient-check fixture is too close to the non-differentiable ReLU boundary"
        )

    parameter_copies = [
        (np.array(item.weights, copy=True), np.array(item.biases, copy=True))
        for item in network.parameters
    ]
    entries: list[GradientCheckEntry] = []
    try:
        for parameter, layer_gradient in zip(
            network.parameters,
            analytical_result.backward_result.gradients.layers,
            strict=True,
        ):
            for parameter_name, array, analytical in (
                ("weights", parameter.weights, layer_gradient.d_weights),
                ("biases", parameter.biases, layer_gradient.d_biases),
            ):
                for index in _largest_gradient_indices(analytical, checks_per_array):
                    original = float(array[index])
                    array[index] = original + epsilon
                    plus_loss = _loss(network, inputs, targets)
                    array[index] = original - epsilon
                    minus_loss = _loss(network, inputs, targets)
                    array[index] = original
                    numerical = (plus_loss - minus_loss) / (2.0 * epsilon)
                    analytical_value = float(analytical[index])
                    absolute_error = abs(analytical_value - numerical)
                    relative_error = absolute_error / max(
                        1e-12, abs(analytical_value) + abs(numerical)
                    )
                    entries.append(
                        GradientCheckEntry(
                            parameter.layer_name,
                            parameter_name,
                            index,
                            analytical_value,
                            float(numerical),
                            float(absolute_error),
                            float(relative_error),
                        )
                    )
    finally:
        for parameter, (weights, biases) in zip(
            network.parameters, parameter_copies, strict=True
        ):
            parameter.weights[...] = weights
            parameter.biases[...] = biases

    unchanged = all(
        np.array_equal(parameter.weights, weights)
        and np.array_equal(parameter.biases, biases)
        for parameter, (weights, biases) in zip(
            network.parameters, parameter_copies, strict=True
        )
    )
    maximum_absolute = max(item.absolute_error for item in entries)
    maximum_relative = max(item.relative_error for item in entries)
    return GradientCheckReport(
        epsilon=float(epsilon),
        tolerance=float(tolerance),
        relu_boundary_tolerance=float(boundary_tolerance),
        minimum_absolute_hidden_pre_activation=minimum_boundary_distance,
        checked_values=tuple(entries),
        maximum_absolute_error=float(maximum_absolute),
        maximum_relative_error=float(maximum_relative),
        passed=bool(maximum_relative < tolerance and unchanged),
        parameters_unchanged=unchanged,
    )


def _temporary_network(
    network: MFAINetwork,
    gradient_direction: float,
    gradients,
    step: float,
) -> MFAINetwork:
    parameters = tuple(
        DenseParameters(
            parameter.weights + gradient_direction * step * layer_gradient.d_weights,
            parameter.biases + gradient_direction * step * layer_gradient.d_biases,
            parameter.input_size,
            parameter.output_size,
            parameter.layer_name,
        )
        for parameter, layer_gradient in zip(network.parameters, gradients.layers, strict=True)
    )
    return MFAINetwork(
        architecture=network.architecture,
        parameters=parameters,
        initialization_seed=network.initialization_seed,
        label_map=network.label_map,
    )


def directional_sanity_check(
    network: MFAINetwork,
    inputs,
    targets,
    *,
    step: float = 1e-4,
) -> DirectionalSanityResult:
    """Compare temporary negative/positive gradient perturbations without saving either."""
    if not np.isfinite(step) or step <= 0.0:
        raise GradientCheckError("directional step must be finite and positive")
    parameter_copies = [
        (np.array(item.weights, copy=True), np.array(item.biases, copy=True))
        for item in network.parameters
    ]
    result = loss_and_backward(network, inputs, targets)
    gradients = result.backward_result.gradients
    negative = _temporary_network(network, -1.0, gradients, step)
    positive = _temporary_network(network, 1.0, gradients, step)
    negative_loss = _loss(negative, inputs, targets)
    positive_loss = _loss(positive, inputs, targets)
    unchanged = all(
        np.array_equal(parameter.weights, weights)
        and np.array_equal(parameter.biases, biases)
        for parameter, (weights, biases) in zip(
            network.parameters, parameter_copies, strict=True
        )
    )
    return DirectionalSanityResult(
        step=float(step),
        base_loss=result.loss,
        negative_gradient_loss=negative_loss,
        positive_gradient_loss=positive_loss,
        passed=bool(negative_loss < result.loss < positive_loss and unchanged),
        original_parameters_unchanged=unchanged,
    )
