"""Signed gradient-times-input attribution implemented with NumPy."""

from __future__ import annotations

import numpy as np


def gradient_x_input(inputs, gradients) -> np.ndarray:
    """Calculate x_i * d(logit_c)/d(x_i), preserving shape and sign."""
    try:
        X = np.asarray(inputs, dtype=np.float64)
        dX = np.asarray(gradients, dtype=np.float64)
    except (TypeError, ValueError) as exc:
        raise ValueError("gradient-times-input operands must be numeric") from exc
    if X.shape != dX.shape or X.ndim not in (1, 2):
        raise ValueError("gradient-times-input operands must have equal vector/batch shapes")
    if not np.isfinite(X).all() or not np.isfinite(dX).all():
        raise ValueError("gradient-times-input operands must be finite")
    with np.errstate(over="ignore", invalid="ignore"):
        result = X * dX
    if not np.isfinite(result).all():
        raise ValueError("gradient-times-input attribution is not finite")
    return np.array(result, copy=True)
