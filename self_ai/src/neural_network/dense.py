"""From-scratch Dense/Affine forward primitive: Z = XW + b."""

from __future__ import annotations

import numpy as np

from .exceptions import NumericalValidationError
from .gradients import DenseBackwardResult
from .parameters import DenseParameters
from .tensor_utils import validate_batch_matrix
from .validators import validate_dense_parameters


def dense_forward(inputs, parameters: DenseParameters) -> np.ndarray:
    """Apply one validated Dense transformation without assembling a network."""
    X = validate_batch_matrix(
        inputs,
        expected_width=parameters.input_size,
        name=f"{parameters.layer_name} input",
    )
    W, b = validate_dense_parameters(parameters)
    with np.errstate(over="ignore", invalid="ignore"):
        output = X @ W + b
    if not np.isfinite(output).all():
        raise NumericalValidationError(f"{parameters.layer_name} Dense output is not finite")
    return np.asarray(output, dtype=np.float64)


def dense_backward(upstream_gradient, layer_input, parameters: DenseParameters) -> DenseBackwardResult:
    """Calculate dX=dZW.T, dW=X.TdZ, and db=sum(dZ) without extra averaging."""
    X = validate_batch_matrix(
        layer_input,
        expected_width=parameters.input_size,
        name=f"{parameters.layer_name} cached input",
    )
    dZ = validate_batch_matrix(
        upstream_gradient,
        expected_width=parameters.output_size,
        name=f"{parameters.layer_name} upstream gradient",
    )
    if dZ.shape[0] != X.shape[0]:
        from .exceptions import ShapeValidationError

        raise ShapeValidationError("Dense backward batch dimensions do not match")
    W, _ = validate_dense_parameters(parameters)
    with np.errstate(over="ignore", invalid="ignore"):
        d_weights = X.T @ dZ
        d_biases = np.sum(dZ, axis=0)
        d_inputs = dZ @ W.T
    if not (
        np.isfinite(d_weights).all()
        and np.isfinite(d_biases).all()
        and np.isfinite(d_inputs).all()
    ):
        raise NumericalValidationError(f"{parameters.layer_name} Dense backward is not finite")
    return DenseBackwardResult(
        d_inputs=np.asarray(d_inputs, dtype=np.float64),
        d_weights=np.asarray(d_weights, dtype=np.float64),
        d_biases=np.asarray(d_biases, dtype=np.float64),
    )
