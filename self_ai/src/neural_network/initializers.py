"""Independent from-scratch He initialization for MFAI-Core parameters."""

from __future__ import annotations

import math

import numpy as np

from .architecture import NeuralArchitecture
from .exceptions import ParameterValidationError
from .parameters import DenseParameters


INITIALIZATION_METHOD = "He normal"


def he_scale(fan_in: int) -> float:
    """Return sqrt(2 / fan_in) for a ReLU-connected Dense layer."""
    if isinstance(fan_in, bool) or not isinstance(fan_in, int) or fan_in <= 0:
        raise ParameterValidationError("fan_in must be a positive integer")
    return math.sqrt(2.0 / fan_in)


def initialize_dense_parameters(
    input_size: int,
    output_size: int,
    layer_name: str,
    rng: np.random.Generator,
) -> DenseParameters:
    """Create one Dense parameter set as W~Normal(0,sqrt(2/fan_in)), b=0."""
    if not isinstance(rng, np.random.Generator):
        raise ParameterValidationError("rng must be numpy.random.Generator")
    scale = he_scale(input_size)
    weights = rng.normal(0.0, scale, size=(input_size, output_size)).astype(np.float64)
    biases = np.zeros(output_size, dtype=np.float64)
    return DenseParameters(weights, biases, input_size, output_size, layer_name)


def initialize_architecture_parameters(
    architecture: NeuralArchitecture,
    *,
    seed: int,
) -> tuple[DenseParameters, ...]:
    """Initialize all layers from one explicit local seed without reading artifacts."""
    if isinstance(seed, bool) or not isinstance(seed, (int, np.integer)) or int(seed) < 0:
        raise ParameterValidationError("seed must be a non-negative integer")
    rng = np.random.default_rng(int(seed))
    return tuple(
        initialize_dense_parameters(
            layer.input_size,
            layer.output_size,
            layer.name,
            rng,
        )
        for layer in architecture.layers
    )


def initialization_statistics(parameters: tuple[DenseParameters, ...]) -> list[dict[str, object]]:
    """Measure finite sample statistics without claiming exact theoretical equality."""
    statistics: list[dict[str, object]] = []
    for parameter in parameters:
        W = parameter.weights
        statistics.append(
            {
                "layer_name": parameter.layer_name,
                "shape": list(W.shape),
                "mean": float(np.mean(W)),
                "standard_deviation": float(np.std(W)),
                "expected_he_scale": he_scale(parameter.input_size),
                "finite_count": int(np.isfinite(W).sum()),
                "element_count": int(W.size),
                "finite": bool(np.isfinite(W).all() and np.isfinite(parameter.biases).all()),
            }
        )
    return statistics


def parameters_identical(
    first: tuple[DenseParameters, ...], second: tuple[DenseParameters, ...]
) -> bool:
    """Compare ordered parameter sets exactly for deterministic diagnostics."""
    if len(first) != len(second):
        return False
    return all(
        left.layer_name == right.layer_name
        and np.array_equal(left.weights, right.weights)
        and np.array_equal(left.biases, right.biases)
        for left, right in zip(first, second, strict=True)
    )
