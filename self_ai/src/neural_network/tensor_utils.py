"""Reusable float64 tensor validation for the MFAI-Core foundation."""

from __future__ import annotations

import numpy as np

from .exceptions import NumericalValidationError, ShapeValidationError, TensorValidationError


def _as_numeric_float64(value, *, name: str) -> np.ndarray:
    """Return a numeric array as float64 without accepting string/object coercion."""
    try:
        array = np.asarray(value)
    except (TypeError, ValueError) as exc:
        raise TensorValidationError(f"{name} must be a numeric tensor") from exc
    if not np.issubdtype(array.dtype, np.number) or np.issubdtype(
        array.dtype, np.complexfloating
    ):
        raise TensorValidationError(f"{name} must use a real numeric dtype")
    values = np.asarray(array, dtype=np.float64)
    if not np.isfinite(values).all():
        raise NumericalValidationError(f"{name} must contain only finite values")
    return values


def validate_batch_matrix(value, *, expected_width: int | None = None, name: str = "X") -> np.ndarray:
    """Validate a non-empty two-dimensional batch matrix and return float64 values."""
    values = _as_numeric_float64(value, name=name)
    if values.ndim != 2:
        raise ShapeValidationError(f"{name} must be a two-dimensional batch matrix")
    if values.shape[0] < 1 or values.shape[1] < 1:
        raise ShapeValidationError(f"{name} must contain at least one row and one column")
    if expected_width is not None and values.shape[1] != expected_width:
        raise ShapeValidationError(
            f"{name} width {values.shape[1]} does not match expected width {expected_width}"
        )
    return values


def validate_vector(value, *, expected_length: int | None = None, name: str = "vector") -> np.ndarray:
    """Validate a non-empty one-dimensional numeric vector and return float64 values."""
    values = _as_numeric_float64(value, name=name)
    if values.ndim != 1:
        raise ShapeValidationError(f"{name} must be one-dimensional")
    if values.size < 1:
        raise ShapeValidationError(f"{name} must not be empty")
    if expected_length is not None and values.shape != (expected_length,):
        raise ShapeValidationError(
            f"{name} shape {values.shape} does not match expected shape ({expected_length},)"
        )
    return values


def validate_numeric_tensor(value, *, name: str = "tensor") -> np.ndarray:
    """Validate a non-empty finite real-valued tensor of any rank."""
    values = _as_numeric_float64(value, name=name)
    if values.size < 1:
        raise ShapeValidationError(f"{name} must not be empty")
    return values
