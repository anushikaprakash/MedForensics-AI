"""Transparent analytical gradient containers and validation."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .exceptions import GradientValidationError


def _finite_float64(value, *, name: str) -> np.ndarray:
    try:
        array = np.asarray(value)
    except (TypeError, ValueError) as exc:
        raise GradientValidationError(f"{name} must be a numeric array") from exc
    if not np.issubdtype(array.dtype, np.number) or np.issubdtype(
        array.dtype, np.complexfloating
    ):
        raise GradientValidationError(f"{name} must use a real numeric dtype")
    result = np.array(array, dtype=np.float64, copy=True)
    if not np.isfinite(result).all():
        raise GradientValidationError(f"{name} must contain only finite values")
    return result


@dataclass(frozen=True, slots=True)
class DenseBackwardResult:
    """Dense derivative outputs for Z=XW+b."""

    d_inputs: np.ndarray
    d_weights: np.ndarray
    d_biases: np.ndarray


@dataclass(slots=True)
class LayerGradients:
    """Directly inspectable dW/db for one named Dense layer."""

    layer_name: str
    d_weights: np.ndarray
    d_biases: np.ndarray
    input_size: int
    output_size: int

    def __post_init__(self) -> None:
        if not isinstance(self.layer_name, str) or not self.layer_name:
            raise GradientValidationError("gradient layer_name must be non-empty")
        self.d_weights = _finite_float64(self.d_weights, name=f"{self.layer_name} d_weights")
        self.d_biases = _finite_float64(self.d_biases, name=f"{self.layer_name} d_biases")
        if self.d_weights.shape != (self.input_size, self.output_size):
            raise GradientValidationError(
                f"{self.layer_name} dW shape {self.d_weights.shape} does not match parameter shape"
            )
        if self.d_biases.shape != (self.output_size,):
            raise GradientValidationError(
                f"{self.layer_name} db shape {self.d_biases.shape} does not match parameter shape"
            )


@dataclass(slots=True)
class GradientSet:
    """Ordered gradients for every layer plus the derivative with respect to X."""

    layers: tuple[LayerGradients, ...]
    d_input: np.ndarray

    def __post_init__(self) -> None:
        self.layers = tuple(self.layers)
        if not self.layers:
            raise GradientValidationError("gradient set must contain at least one layer")
        names = [item.layer_name for item in self.layers]
        if len(set(names)) != len(names):
            raise GradientValidationError("gradient layer names must be unique")
        self.d_input = _finite_float64(self.d_input, name="d_input")
        if self.d_input.ndim != 2:
            raise GradientValidationError("d_input must be a two-dimensional batch matrix")

    def for_layer(self, layer_name: str) -> LayerGradients:
        for gradients in self.layers:
            if gradients.layer_name == layer_name:
                return gradients
        raise GradientValidationError(f"no gradients exist for layer {layer_name!r}")

    def shape_contract(self) -> dict[str, dict[str, list[int]]]:
        return {
            item.layer_name: {
                "d_weights": list(item.d_weights.shape),
                "d_biases": list(item.d_biases.shape),
            }
            for item in self.layers
        }

    def all_finite(self) -> bool:
        return bool(
            np.isfinite(self.d_input).all()
            and all(
                np.isfinite(item.d_weights).all() and np.isfinite(item.d_biases).all()
                for item in self.layers
            )
        )
