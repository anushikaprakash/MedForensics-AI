"""Transparent untrained MFAI-Core network ownership and forward/prediction API."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from .architecture import NeuralArchitecture, load_canonical_architecture
from .exceptions import ForwardValidationError
from .forward import ForwardResult, forward_propagation, forward_shape_trace
from .initializers import initialize_architecture_parameters
from .parameters import DenseParameters
from .prediction import (
    CanonicalLabelMap,
    PredictionResult,
    load_label_map,
    predictions_from_probabilities,
)


@dataclass(slots=True)
class MFAINetwork:
    """Untrained network with random parameters and read-only forward operations."""

    architecture: NeuralArchitecture
    parameters: tuple[DenseParameters, ...]
    initialization_seed: int
    label_map: CanonicalLabelMap
    trained: bool = field(default=False, init=False)

    def __post_init__(self) -> None:
        self.parameters = tuple(self.parameters)
        if self.label_map.version != self.architecture.label_map_version:
            raise ForwardValidationError("label-map version does not match architecture")
        if len(self.label_map.names) != self.architecture.output_classes:
            raise ForwardValidationError("label count does not match architecture output width")
        if len(self.parameters) != len(self.architecture.layers):
            raise ForwardValidationError("network parameters do not match architecture")

    @classmethod
    def from_architecture(
        cls,
        architecture: NeuralArchitecture,
        *,
        seed: int,
        label_map_path: str | Path,
    ) -> "MFAINetwork":
        """Create a new independent untrained network from architecture plus seed."""
        return cls(
            architecture=architecture,
            parameters=initialize_architecture_parameters(architecture, seed=seed),
            initialization_seed=int(seed),
            label_map=load_label_map(label_map_path),
        )

    @classmethod
    def from_canonical(
        cls,
        *,
        seed: int,
        self_ai_root: str | Path | None = None,
    ) -> "MFAINetwork":
        """Load canonical architecture/labels and create new ephemeral parameters."""
        root = Path(self_ai_root) if self_ai_root is not None else Path(__file__).resolve().parents[2]
        architecture = load_canonical_architecture(root)
        return cls.from_architecture(
            architecture,
            seed=seed,
            label_map_path=root / "config/label_map_v1.json",
        )

    def forward(self, inputs, *, include_cache: bool = False) -> ForwardResult:
        """Run complete forward mathematics without modifying inputs or parameters."""
        return forward_propagation(
            inputs,
            self.architecture,
            self.parameters,
            include_cache=include_cache,
        )

    def predict(self, inputs) -> tuple[PredictionResult, ...]:
        """Return deterministic untrained class selections for every input row."""
        result = self.forward(inputs)
        return predictions_from_probabilities(
            result.probabilities,
            self.label_map,
            architecture_version=self.architecture.version,
        )

    def trace_shapes(self, inputs) -> dict[str, list[int]]:
        """Return the shape-only forward trace for educational diagnostics."""
        return forward_shape_trace(self.forward(inputs, include_cache=True))
