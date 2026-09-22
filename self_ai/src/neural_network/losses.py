"""From-scratch one-hot targets and categorical cross-entropy mathematics."""

from __future__ import annotations

import numpy as np

from .exceptions import LossValidationError, TargetValidationError
from .softmax import validate_probabilities


LOSS_EPSILON = 1e-12


def validate_target_ids(
    targets,
    *,
    number_of_classes: int,
    expected_rows: int | None = None,
) -> np.ndarray:
    """Validate one-dimensional integer class IDs and return an int64 copy."""
    if (
        isinstance(number_of_classes, bool)
        or not isinstance(number_of_classes, int)
        or number_of_classes < 2
    ):
        raise TargetValidationError("number_of_classes must be an integer of at least two")
    try:
        values = np.asarray(targets)
    except (TypeError, ValueError) as exc:
        raise TargetValidationError("targets must be a one-dimensional integer vector") from exc
    if values.ndim != 1:
        raise TargetValidationError("targets must be a one-dimensional integer vector")
    if values.size < 1:
        raise TargetValidationError("targets must not be empty")
    if not np.issubdtype(values.dtype, np.integer) or np.issubdtype(values.dtype, np.bool_):
        raise TargetValidationError("target IDs must use an integer dtype")
    result = np.array(values, dtype=np.int64, copy=True)
    if expected_rows is not None and result.shape != (expected_rows,):
        raise TargetValidationError(
            f"target shape {result.shape} does not match expected shape ({expected_rows},)"
        )
    if (result < 0).any() or (result >= number_of_classes).any():
        raise TargetValidationError("target ID is outside the canonical class range")
    return result


def one_hot_targets(targets, *, number_of_classes: int) -> np.ndarray:
    """Encode canonical integer IDs using our own transparent NumPy indexing."""
    target_ids = validate_target_ids(targets, number_of_classes=number_of_classes)
    encoded = np.zeros((target_ids.size, number_of_classes), dtype=np.float64)
    encoded[np.arange(target_ids.size), target_ids] = 1.0
    return encoded


def categorical_cross_entropy(
    probabilities,
    targets,
    *,
    epsilon: float = LOSS_EPSILON,
) -> float:
    """Return mean -log(P[i,y_i]) with clipping used for loss evaluation only."""
    if not np.isfinite(epsilon) or epsilon <= 0.0 or epsilon >= 1.0:
        raise LossValidationError("loss epsilon must be finite and strictly between zero and one")
    values = validate_probabilities(probabilities)
    target_ids = validate_target_ids(
        targets,
        number_of_classes=values.shape[1],
        expected_rows=values.shape[0],
    )
    correct_probabilities = values[np.arange(target_ids.size), target_ids]
    safe_probabilities = np.clip(correct_probabilities, epsilon, 1.0)
    loss = float(-np.mean(np.log(safe_probabilities)))
    if not np.isfinite(loss):
        raise LossValidationError("cross-entropy produced a non-finite value")
    return loss


def softmax_cross_entropy_gradient(probabilities, targets) -> np.ndarray:
    """Return the combined output-logit gradient (P-Y)/N exactly once."""
    values = validate_probabilities(probabilities)
    target_ids = validate_target_ids(
        targets,
        number_of_classes=values.shape[1],
        expected_rows=values.shape[0],
    )
    encoded = one_hot_targets(target_ids, number_of_classes=values.shape[1])
    gradient = (values - encoded) / target_ids.size
    if not np.isfinite(gradient).all():
        raise LossValidationError("softmax-cross-entropy gradient is not finite")
    return np.asarray(gradient, dtype=np.float64)
