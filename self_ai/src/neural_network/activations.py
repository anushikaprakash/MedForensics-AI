"""From-scratch Phase 6 activation primitives."""

from __future__ import annotations

import numpy as np

from .exceptions import ShapeValidationError
from .tensor_utils import validate_numeric_tensor


def relu_forward(values) -> np.ndarray:
    """Apply ReLU(x)=max(0,x) elementwise to a finite numeric tensor."""
    tensor = validate_numeric_tensor(values, name="ReLU input")
    return np.maximum(0.0, tensor)


def relu_backward(upstream_gradient, pre_activation) -> np.ndarray:
    """Return dA*(Z>0), using derivative zero for Z exactly equal to zero."""
    dA = validate_numeric_tensor(upstream_gradient, name="ReLU upstream gradient")
    Z = validate_numeric_tensor(pre_activation, name="ReLU cached pre-activation")
    if dA.shape != Z.shape:
        raise ShapeValidationError(
            f"ReLU backward shapes differ: upstream {dA.shape}, pre-activation {Z.shape}"
        )
    return np.asarray(dA * (Z > 0.0), dtype=np.float64)
