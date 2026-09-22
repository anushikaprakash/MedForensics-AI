"""Complete read-only MFAI-Core forward propagation assembled from Phase 6 primitives."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .activations import relu_forward
from .architecture import NeuralArchitecture
from .dense import dense_forward
from .exceptions import ForwardValidationError, ShapeValidationError
from .parameters import DenseParameters
from .softmax import stable_softmax
from .tensor_utils import validate_batch_matrix
from .validators import validate_dense_parameters


@dataclass(frozen=True, slots=True)
class LayerForwardState:
    """One layer's values retained for Phase 8 analytical backpropagation."""

    layer_name: str
    layer_input: np.ndarray
    pre_activation: np.ndarray
    output: np.ndarray
    activation: str | None


@dataclass(frozen=True, slots=True)
class ForwardCache:
    """Internal mathematical cache kept separate from prediction output."""

    network_input: np.ndarray
    layers: tuple[LayerForwardState, ...]


@dataclass(frozen=True, slots=True)
class ForwardResult:
    """Complete forward result with raw logits and normalized softmax scores."""

    logits: np.ndarray
    probabilities: np.ndarray
    cache: ForwardCache | None = None


def _validate_forward_contract(
    architecture: NeuralArchitecture,
    parameters: tuple[DenseParameters, ...],
) -> None:
    if not architecture.layers:
        raise ForwardValidationError("forward architecture must contain at least one Dense layer")
    if len(parameters) != len(architecture.layers):
        raise ForwardValidationError("parameter count does not match architecture layer count")
    for index, (layer, parameter) in enumerate(
        zip(architecture.layers, parameters, strict=True)
    ):
        if layer.layer_type != "dense":
            raise ForwardValidationError(f"unsupported forward layer type: {layer.layer_type!r}")
        if parameter.layer_name != layer.name:
            raise ForwardValidationError(f"parameter name does not match layer {layer.name}")
        if parameter.input_size != layer.input_size or parameter.output_size != layer.output_size:
            raise ForwardValidationError(f"parameter dimensions do not match layer {layer.name}")
        if index < len(architecture.layers) - 1 and layer.activation != "relu":
            raise ForwardValidationError("every hidden layer must use ReLU")
        if index == len(architecture.layers) - 1 and layer.activation is not None:
            raise ForwardValidationError("final Dense layer must produce unactivated logits")
        validate_dense_parameters(parameter)


def _require_shape(values: np.ndarray, expected: tuple[int, int], *, stage: str) -> None:
    if values.shape != expected:
        raise ShapeValidationError(
            f"{stage} shape {values.shape} does not match architecture shape {expected}"
        )


def forward_propagation(
    inputs,
    architecture: NeuralArchitecture,
    parameters: tuple[DenseParameters, ...],
    *,
    include_cache: bool = False,
) -> ForwardResult:
    """Run Dense/ReLU hidden layers, output Dense, and stable softmax without updates."""
    parameter_tuple = tuple(parameters)
    _validate_forward_contract(architecture, parameter_tuple)
    X = validate_batch_matrix(
        inputs,
        expected_width=architecture.input_features,
        name="network input",
    )
    batch_size = X.shape[0]
    current = X
    states: list[LayerForwardState] = []
    for layer, parameter in zip(architecture.layers, parameter_tuple, strict=True):
        layer_input = current
        pre_activation = dense_forward(layer_input, parameter)
        _require_shape(
            pre_activation,
            (batch_size, layer.output_size),
            stage=f"{layer.name} pre-activation",
        )
        if layer.activation == "relu":
            output = relu_forward(pre_activation)
        elif layer.activation is None:
            output = pre_activation
        else:
            raise ForwardValidationError(f"unsupported forward activation: {layer.activation!r}")
        _require_shape(output, (batch_size, layer.output_size), stage=f"{layer.name} output")
        if include_cache:
            states.append(
                LayerForwardState(
                    layer_name=layer.name,
                    layer_input=np.array(layer_input, copy=True),
                    pre_activation=np.array(pre_activation, copy=True),
                    output=np.array(output, copy=True),
                    activation=layer.activation,
                )
            )
        current = output

    logits = np.asarray(current, dtype=np.float64)
    _require_shape(logits, (batch_size, architecture.output_classes), stage="logits")
    probabilities = stable_softmax(logits, expected_width=architecture.output_classes)
    cache = (
        ForwardCache(network_input=np.array(X, copy=True), layers=tuple(states))
        if include_cache
        else None
    )
    return ForwardResult(
        logits=np.array(logits, copy=True),
        probabilities=np.array(probabilities, copy=True),
        cache=cache,
    )


def forward_shape_trace(result: ForwardResult) -> dict[str, list[int]]:
    """Return educational shapes only; raw intermediate values are not exposed."""
    if result.cache is None:
        raise ForwardValidationError("shape tracing requires include_cache=True")
    trace: dict[str, list[int]] = {"input": list(result.cache.network_input.shape)}
    hidden_number = 0
    for state in result.cache.layers:
        trace[state.layer_name] = list(state.pre_activation.shape)
        if state.activation == "relu":
            hidden_number += 1
            trace[f"relu_{hidden_number}"] = list(state.output.shape)
    trace["softmax"] = list(result.probabilities.shape)
    return trace
