"""Architecture and parameter contract validation for MFAI-Core."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import numpy as np

from .exceptions import (
    ArchitectureValidationError,
    NumericalValidationError,
    ParameterValidationError,
)


SUPPORTED_LAYER_TYPES = frozenset({"dense"})
SUPPORTED_HIDDEN_ACTIVATIONS = frozenset({"relu"})


def _positive_integer(value: Any, *, field: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ArchitectureValidationError(f"{field} must be a positive integer")
    return value


def canonical_feature_count(feature_schema: Mapping[str, Any]) -> int:
    """Return and validate the canonical feature count from the Phase 2 schema."""
    count = _positive_integer(feature_schema.get("feature_count"), field="feature_count")
    features = feature_schema.get("features")
    if not isinstance(features, list) or len(features) != count:
        raise ArchitectureValidationError("feature schema entries do not match feature_count")
    orders = [item.get("order") for item in features if isinstance(item, Mapping)]
    if orders != list(range(1, count + 1)):
        raise ArchitectureValidationError("feature schema order is not canonical and contiguous")
    return count


def canonical_label_count(label_map: Mapping[str, Any]) -> int:
    """Return and validate the canonical class count from the Phase 2 label map."""
    labels = label_map.get("labels")
    if not isinstance(labels, list) or not labels:
        raise ArchitectureValidationError("label map must contain at least one label")
    ids = [item.get("id") for item in labels if isinstance(item, Mapping)]
    if ids != list(range(len(labels))):
        raise ArchitectureValidationError("label IDs must be unique and contiguous from zero")
    return len(labels)


def validate_architecture_config(
    config: Mapping[str, Any],
    feature_schema: Mapping[str, Any],
    label_map: Mapping[str, Any],
) -> bool:
    """Validate a raw architecture against canonical feature and label contracts."""
    if not isinstance(config, Mapping):
        raise ArchitectureValidationError("architecture configuration must be an object")
    version = config.get("architecture_version")
    if not isinstance(version, str) or not version.strip():
        raise ArchitectureValidationError("architecture_version must exist")
    name = config.get("architecture_name")
    if not isinstance(name, str) or not name.strip():
        raise ArchitectureValidationError("architecture_name must exist")

    feature_count = canonical_feature_count(feature_schema)
    label_count = canonical_label_count(label_map)
    input_width = _positive_integer(config.get("input_features"), field="input_features")
    output_width = _positive_integer(config.get("output_classes"), field="output_classes")
    if input_width != feature_count:
        raise ArchitectureValidationError(
            f"architecture input width {input_width} does not match canonical feature count {feature_count}"
        )
    if output_width != label_count:
        raise ArchitectureValidationError(
            f"architecture output width {output_width} does not match canonical label count {label_count}"
        )

    layers = config.get("layers")
    if not isinstance(layers, list) or not layers:
        raise ArchitectureValidationError("architecture must contain at least one layer")
    names: list[str] = []
    for index, layer in enumerate(layers):
        if not isinstance(layer, Mapping):
            raise ArchitectureValidationError(f"layer {index} must be an object")
        layer_type = layer.get("type")
        if layer_type not in SUPPORTED_LAYER_TYPES:
            raise ArchitectureValidationError(f"unsupported layer type: {layer_type!r}")
        layer_name = layer.get("name")
        if not isinstance(layer_name, str) or not layer_name.strip():
            raise ArchitectureValidationError(f"layer {index} must have a name")
        names.append(layer_name)
        layer_input = _positive_integer(layer.get("input_size"), field=f"layer {index} input_size")
        layer_output = _positive_integer(
            layer.get("output_size"), field=f"layer {index} output_size"
        )
        if index == 0 and layer_input != input_width:
            raise ArchitectureValidationError("first layer input does not match architecture input")
        if index > 0 and layer_input != layers[index - 1].get("output_size"):
            raise ArchitectureValidationError("adjacent layer dimensions are incompatible")
        activation = layer.get("activation")
        if index < len(layers) - 1 and activation not in SUPPORTED_HIDDEN_ACTIVATIONS:
            raise ArchitectureValidationError(f"unsupported hidden activation: {activation!r}")
        if index == len(layers) - 1 and activation is not None:
            raise ArchitectureValidationError("output Dense layer must produce logits with null activation")
        if index == len(layers) - 1 and layer_output != output_width:
            raise ArchitectureValidationError("final layer output does not match architecture output")
    if len(set(names)) != len(names):
        raise ArchitectureValidationError("layer names must be unique")
    return True


def validate_parameter_arrays(
    weights,
    biases,
    *,
    input_size: int,
    output_size: int,
    layer_name: str,
) -> tuple[np.ndarray, np.ndarray]:
    """Validate one Dense layer's transparent arrays and return float64 copies."""
    try:
        weight_array = np.asarray(weights)
        bias_array = np.asarray(biases)
    except (TypeError, ValueError) as exc:
        raise ParameterValidationError(f"{layer_name} parameters must be numeric arrays") from exc
    for name, array in (("weights", weight_array), ("biases", bias_array)):
        if not np.issubdtype(array.dtype, np.number) or np.issubdtype(
            array.dtype, np.complexfloating
        ):
            raise ParameterValidationError(f"{layer_name} {name} must use a real numeric dtype")
    W = np.array(weight_array, dtype=np.float64, copy=True)
    b = np.array(bias_array, dtype=np.float64, copy=True)
    if W.ndim != 2:
        raise ParameterValidationError(f"{layer_name} weights must be two-dimensional")
    if b.ndim != 1:
        raise ParameterValidationError(f"{layer_name} biases must be one-dimensional")
    if W.shape != (input_size, output_size):
        raise ParameterValidationError(
            f"{layer_name} weight shape {W.shape} does not match ({input_size}, {output_size})"
        )
    if b.shape != (output_size,):
        raise ParameterValidationError(
            f"{layer_name} bias shape {b.shape} does not match ({output_size},)"
        )
    if not np.isfinite(W).all() or not np.isfinite(b).all():
        raise NumericalValidationError(f"{layer_name} parameters must contain only finite values")
    return W, b


def validate_dense_parameters(parameters) -> tuple[np.ndarray, np.ndarray]:
    """Revalidate a Dense parameter container immediately before arithmetic."""
    return validate_parameter_arrays(
        parameters.weights,
        parameters.biases,
        input_size=parameters.input_size,
        output_size=parameters.output_size,
        layer_name=parameters.layer_name,
    )
