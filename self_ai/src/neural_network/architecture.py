"""Versioned MFAI-Core architecture loading and programmatic parameter counts."""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
from typing import Any

from .validators import canonical_feature_count, canonical_label_count, validate_architecture_config


@dataclass(frozen=True, slots=True)
class DenseLayerSpec:
    """One validated Dense layer in the architecture contract."""

    name: str
    input_size: int
    output_size: int
    activation: str | None
    layer_type: str = "dense"


@dataclass(frozen=True, slots=True)
class NeuralArchitecture:
    """Validated, immutable architecture metadata without parameter values."""

    name: str
    version: str
    input_features: int
    output_classes: int
    layers: tuple[DenseLayerSpec, ...]
    numerical_dtype: str
    feature_schema_version: str
    label_map_version: str

    @property
    def hidden_widths(self) -> tuple[int, ...]:
        return tuple(layer.output_size for layer in self.layers[:-1])


@dataclass(frozen=True, slots=True)
class ParameterCounts:
    """Programmatically calculated trainable parameter totals."""

    weights: int
    biases: int
    total: int


def _read_json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        from .exceptions import ArchitectureValidationError

        raise ArchitectureValidationError(f"could not read architecture contract file: {path}") from exc
    if not isinstance(value, dict):
        from .exceptions import ArchitectureValidationError

        raise ArchitectureValidationError(f"contract file must contain a JSON object: {path}")
    return value


def load_architecture(
    architecture_path: str | Path,
    feature_schema_path: str | Path,
    label_map_path: str | Path,
) -> NeuralArchitecture:
    """Load and validate architecture metadata against canonical Phase 2 schemas."""
    config = _read_json(Path(architecture_path))
    feature_schema = _read_json(Path(feature_schema_path))
    label_map = _read_json(Path(label_map_path))
    validate_architecture_config(config, feature_schema, label_map)
    layers = tuple(
        DenseLayerSpec(
            name=layer["name"],
            input_size=layer["input_size"],
            output_size=layer["output_size"],
            activation=layer["activation"],
            layer_type=layer["type"],
        )
        for layer in config["layers"]
    )
    return NeuralArchitecture(
        name=config["architecture_name"],
        version=config["architecture_version"],
        input_features=canonical_feature_count(feature_schema),
        output_classes=canonical_label_count(label_map),
        layers=layers,
        numerical_dtype=config.get("numerical_dtype", "float64"),
        feature_schema_version=feature_schema["schema_version"],
        label_map_version=label_map["schema_version"],
    )


def load_canonical_architecture(self_ai_root: str | Path | None = None) -> NeuralArchitecture:
    """Load v1 using the repository's canonical feature and label contracts."""
    root = Path(self_ai_root) if self_ai_root is not None else Path(__file__).resolve().parents[2]
    return load_architecture(
        root / "config/neural_architecture_v1.json",
        root / "config/feature_schema_v1.json",
        root / "config/label_map_v1.json",
    )


def count_parameters(architecture: NeuralArchitecture) -> ParameterCounts:
    """Calculate weights, biases, and total trainable parameters from layer widths."""
    weights = sum(layer.input_size * layer.output_size for layer in architecture.layers)
    biases = sum(layer.output_size for layer in architecture.layers)
    return ParameterCounts(weights=weights, biases=biases, total=weights + biases)


def parameter_shapes(architecture: NeuralArchitecture) -> dict[str, dict[str, tuple[int, ...]]]:
    """Return the exact expected W and b shapes for every Dense layer."""
    return {
        layer.name: {
            "weights": (layer.input_size, layer.output_size),
            "biases": (layer.output_size,),
        }
        for layer in architecture.layers
    }
