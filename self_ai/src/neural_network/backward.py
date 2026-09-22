"""Complete analytical MFAI-Core backpropagation without parameter updates."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .activations import relu_backward
from .architecture import NeuralArchitecture
from .dense import dense_backward
from .exceptions import ForwardValidationError, GradientValidationError
from .forward import ForwardResult
from .gradients import GradientSet, LayerGradients
from .losses import categorical_cross_entropy, softmax_cross_entropy_gradient
from .network import MFAINetwork
from .parameters import DenseParameters


@dataclass(frozen=True, slots=True)
class BackwardPassResult:
    """Complete chain-rule result including dL/dlogits for verification."""

    gradients: GradientSet
    output_logit_gradient: np.ndarray


@dataclass(frozen=True, slots=True)
class LossBackwardResult:
    """Forward output, scalar loss, and analytical gradients with no update."""

    loss: float
    forward_result: ForwardResult
    backward_result: BackwardPassResult


def backward_propagation(
    forward_result: ForwardResult,
    targets,
    architecture: NeuralArchitecture,
    parameters: tuple[DenseParameters, ...],
) -> BackwardPassResult:
    """Propagate (P-Y)/N backward through every cached Dense/ReLU layer."""
    if forward_result.cache is None:
        raise ForwardValidationError("backpropagation requires a Phase 7 forward cache")
    parameter_tuple = tuple(parameters)
    states = forward_result.cache.layers
    if len(states) != len(architecture.layers) or len(parameter_tuple) != len(states):
        raise GradientValidationError("forward cache, architecture, and parameters are incompatible")
    output_gradient = softmax_cross_entropy_gradient(forward_result.probabilities, targets)
    upstream = output_gradient
    reversed_gradients: list[LayerGradients] = []

    for index in range(len(states) - 1, -1, -1):
        state = states[index]
        layer = architecture.layers[index]
        parameter = parameter_tuple[index]
        if state.layer_name != layer.name or parameter.layer_name != layer.name:
            raise GradientValidationError("cached layer identity does not match architecture")
        if layer.activation == "relu":
            dZ = relu_backward(upstream, state.pre_activation)
        elif layer.activation is None:
            dZ = upstream
        else:
            raise GradientValidationError(f"unsupported backward activation: {layer.activation!r}")
        dense_result = dense_backward(dZ, state.layer_input, parameter)
        reversed_gradients.append(
            LayerGradients(
                layer_name=layer.name,
                d_weights=dense_result.d_weights,
                d_biases=dense_result.d_biases,
                input_size=layer.input_size,
                output_size=layer.output_size,
            )
        )
        upstream = dense_result.d_inputs

    gradient_set = GradientSet(
        layers=tuple(reversed(reversed_gradients)),
        d_input=np.asarray(upstream, dtype=np.float64),
    )
    if gradient_set.d_input.shape != forward_result.cache.network_input.shape:
        raise GradientValidationError("d_input shape does not match the cached network input")
    return BackwardPassResult(
        gradients=gradient_set,
        output_logit_gradient=np.asarray(output_gradient, dtype=np.float64),
    )


def loss_and_backward(network: MFAINetwork, inputs, targets) -> LossBackwardResult:
    """Run forward, mean cross-entropy, and backward mathematics without updating state."""
    forward_result = network.forward(inputs, include_cache=True)
    loss = categorical_cross_entropy(forward_result.probabilities, targets)
    backward_result = backward_propagation(
        forward_result,
        targets,
        network.architecture,
        network.parameters,
    )
    return LossBackwardResult(loss, forward_result, backward_result)
