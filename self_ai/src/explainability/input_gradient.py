"""Direct predicted-class logit gradients with respect to model inputs."""

from __future__ import annotations

import numpy as np

from .validators import (
    assert_parameters_unchanged,
    parameter_snapshots,
    validated_class_ids,
    validated_inputs,
)


def input_gradient(network, inputs, class_ids) -> np.ndarray:
    """Return d(logit_c)/d(input) without parameter gradients or updates."""
    X, single = validated_inputs(inputs, network.architecture.input_features)
    original = np.array(X, copy=True)
    snapshots = parameter_snapshots(network)
    forward = network.forward(X, include_cache=True)
    if forward.cache is None:
        raise RuntimeError("input-gradient calculation requires a forward cache")
    selected = validated_class_ids(
        class_ids, X.shape[0], network.architecture.output_classes
    )
    upstream = np.zeros_like(forward.logits, dtype=np.float64)
    upstream[np.arange(X.shape[0]), selected] = 1.0

    for state, parameter in zip(
        reversed(forward.cache.layers), reversed(network.parameters), strict=True
    ):
        if state.activation == "relu":
            upstream = upstream * (state.pre_activation > 0.0)
        elif state.activation is not None:
            raise ValueError(f"unsupported activation for input gradient: {state.activation}")
        with np.errstate(over="ignore", invalid="ignore"):
            upstream = upstream @ np.asarray(parameter.weights, dtype=np.float64).T
        if not np.isfinite(upstream).all():
            raise ValueError("input gradient is not finite")

    if upstream.shape != X.shape:
        raise RuntimeError("input-gradient shape does not match the model input")
    if not np.array_equal(X, original):
        raise RuntimeError("input-gradient calculation modified its input")
    assert_parameters_unchanged(network, snapshots)
    result = np.array(upstream, copy=True)
    return result[0] if single else result
