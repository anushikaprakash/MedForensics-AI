"""Our explicit plain gradient-descent parameter update."""

from __future__ import annotations

import numpy as np

from self_ai.src.neural_network.gradients import GradientSet

from .exceptions import OptimizerError


def apply_gradient_descent(parameters, gradients: GradientSet, *, learning_rate: float) -> None:
    """Apply W_new=W_old-lr*dW and b_new=b_old-lr*db after full validation."""
    if (
        isinstance(learning_rate, bool)
        or not isinstance(learning_rate, (int, float))
        or not np.isfinite(learning_rate)
        or learning_rate <= 0.0
    ):
        raise OptimizerError("learning_rate must be finite and greater than zero")
    parameter_tuple = tuple(parameters)
    if len(parameter_tuple) != len(gradients.layers):
        raise OptimizerError("parameter and gradient layer counts differ")

    replacements = []
    for parameter, layer_gradient in zip(parameter_tuple, gradients.layers, strict=True):
        if parameter.layer_name != layer_gradient.layer_name:
            raise OptimizerError("parameter and gradient layer names differ")
        if parameter.weights.shape != layer_gradient.d_weights.shape:
            raise OptimizerError(f"{parameter.layer_name} weight gradient shape differs")
        if parameter.biases.shape != layer_gradient.d_biases.shape:
            raise OptimizerError(f"{parameter.layer_name} bias gradient shape differs")
        if not np.isfinite(layer_gradient.d_weights).all() or not np.isfinite(layer_gradient.d_biases).all():
            raise OptimizerError(f"{parameter.layer_name} gradients contain NaN or infinity")
        new_weights = parameter.weights - learning_rate * layer_gradient.d_weights
        new_biases = parameter.biases - learning_rate * layer_gradient.d_biases
        if not np.isfinite(new_weights).all() or not np.isfinite(new_biases).all():
            raise OptimizerError(f"{parameter.layer_name} update produced non-finite parameters")
        replacements.append((new_weights, new_biases))

    for parameter, (new_weights, new_biases) in zip(
        parameter_tuple, replacements, strict=True
    ):
        parameter.weights[...] = new_weights
        parameter.biases[...] = new_biases
