"""Canonical untrained prediction mapping for Phase 7 diagnostics."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
import json
from pathlib import Path

import numpy as np

from .exceptions import PredictionValidationError
from .softmax import validate_probabilities


UNTRAINED_SCORE_WARNING = (
    "UNTRAINED random-initialization softmax score; not calibrated confidence"
)


@dataclass(frozen=True, slots=True)
class CanonicalLabelMap:
    """Validated label version and ordered names loaded from the canonical JSON map."""

    version: str
    names: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class PredictionResult:
    """One transparent class selection from an explicitly untrained network."""

    predicted_class_id: int
    predicted_class_name: str
    top_softmax_score: float
    probabilities: dict[str, float]
    architecture_version: str
    trained: bool = field(default=False, init=False)
    score_interpretation: str = field(default=UNTRAINED_SCORE_WARNING, init=False)

    def as_dict(self) -> dict[str, object]:
        return asdict(self)


def load_label_map(path: str | Path) -> CanonicalLabelMap:
    """Load ordered class names without hardcoding them in neural source."""
    try:
        value = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise PredictionValidationError(f"could not read canonical label map: {path}") from exc
    labels = value.get("labels") if isinstance(value, dict) else None
    version = value.get("schema_version") if isinstance(value, dict) else None
    if not isinstance(version, str) or not version or not isinstance(labels, list) or not labels:
        raise PredictionValidationError("canonical label map is malformed")
    ids = [item.get("id") for item in labels if isinstance(item, dict)]
    names = [item.get("name") for item in labels if isinstance(item, dict)]
    if ids != list(range(len(labels))):
        raise PredictionValidationError("canonical label IDs must be contiguous from zero")
    if any(not isinstance(name, str) or not name for name in names) or len(set(names)) != len(names):
        raise PredictionValidationError("canonical label names must be non-empty and unique")
    return CanonicalLabelMap(version=version, names=tuple(names))


def predictions_from_probabilities(
    probabilities,
    label_map: CanonicalLabelMap,
    *,
    architecture_version: str,
) -> tuple[PredictionResult, ...]:
    """Map each probability row by deterministic first-index argmax."""
    values = validate_probabilities(probabilities, expected_width=len(label_map.names))
    class_ids = np.argmax(values, axis=1).astype(np.int64)
    results = []
    for row, class_id_value in zip(values, class_ids, strict=True):
        class_id = int(class_id_value)
        results.append(
            PredictionResult(
                predicted_class_id=class_id,
                predicted_class_name=label_map.names[class_id],
                top_softmax_score=float(row[class_id]),
                probabilities={
                    name: float(row[index]) for index, name in enumerate(label_map.names)
                },
                architecture_version=architecture_version,
            )
        )
    return tuple(results)
