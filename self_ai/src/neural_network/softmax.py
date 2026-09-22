"""From-scratch numerically stable softmax for row-wise logits."""

from __future__ import annotations

import numpy as np

from .exceptions import NumericalValidationError, ProbabilityValidationError
from .tensor_utils import validate_batch_matrix


PROBABILITY_TOLERANCE = 1e-12


def validate_probabilities(
    probabilities,
    *,
    expected_width: int | None = None,
    tolerance: float = PROBABILITY_TOLERANCE,
) -> np.ndarray:
    """Validate finite row-wise probabilities and return float64 values."""
    if tolerance < 0 or not np.isfinite(tolerance):
        raise ProbabilityValidationError("probability tolerance must be finite and non-negative")
    values = validate_batch_matrix(
        probabilities,
        expected_width=expected_width,
        name="probabilities",
    )
    if (values < -tolerance).any() or (values > 1.0 + tolerance).any():
        raise ProbabilityValidationError("probabilities must remain within [0, 1]")
    row_sums = values.sum(axis=1)
    if not np.allclose(row_sums, 1.0, atol=tolerance, rtol=0.0):
        raise ProbabilityValidationError("each probability row must sum to one")
    return values


def stable_softmax(logits, *, expected_width: int | None = None) -> np.ndarray:
    """Compute exp(z-max(z))/sum(exp(z-max(z))) independently for each row."""
    values = validate_batch_matrix(logits, expected_width=expected_width, name="logits")
    shifted = values - np.max(values, axis=1, keepdims=True)
    with np.errstate(over="ignore", under="ignore", invalid="ignore"):
        exponentials = np.exp(shifted)
        denominators = np.sum(exponentials, axis=1, keepdims=True)
        probabilities = exponentials / denominators
    if not np.isfinite(probabilities).all():
        raise NumericalValidationError("stable softmax produced NaN or infinity")
    validated = validate_probabilities(probabilities, expected_width=expected_width)
    return np.asarray(validated, dtype=np.float64)
