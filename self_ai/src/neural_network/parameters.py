"""Transparent NumPy parameter containers for MFAI-Core Dense layers."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .exceptions import ParameterValidationError
from .validators import validate_parameter_arrays


@dataclass(slots=True)
class DenseParameters:
    """Directly inspectable weights, biases, and structural layer metadata."""

    weights: np.ndarray
    biases: np.ndarray
    input_size: int
    output_size: int
    layer_name: str

    def __post_init__(self) -> None:
        if isinstance(self.input_size, bool) or not isinstance(self.input_size, int) or self.input_size <= 0:
            raise ParameterValidationError("input_size must be a positive integer")
        if (
            isinstance(self.output_size, bool)
            or not isinstance(self.output_size, int)
            or self.output_size <= 0
        ):
            raise ParameterValidationError("output_size must be a positive integer")
        if not isinstance(self.layer_name, str) or not self.layer_name.strip():
            raise ParameterValidationError("layer_name must be a non-empty string")
        self.weights, self.biases = validate_parameter_arrays(
            self.weights,
            self.biases,
            input_size=self.input_size,
            output_size=self.output_size,
            layer_name=self.layer_name,
        )
