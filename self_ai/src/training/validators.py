"""TRAIN/VALIDATION-only data and numerical validators."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np

from self_ai.src.neural_network.losses import validate_target_ids

from .exceptions import TrainingDataError, TrainingNumericalError


def _validated_partition(X, y, sample_ids, *, name: str, feature_count: int, class_count: int):
    if name not in {"training", "validation"}:
        raise TrainingDataError("only training and validation partitions are permitted")
    features = np.asarray(X)
    labels = np.asarray(y)
    identifiers = np.asarray(sample_ids)
    if features.ndim != 2 or features.shape[0] < 1 or features.shape[1] != feature_count:
        raise TrainingDataError(f"{name} X must have shape (N,{feature_count})")
    if not np.issubdtype(features.dtype, np.number) or not np.isfinite(features).all():
        raise TrainingDataError(f"{name} X must contain finite numeric values")
    try:
        validated_labels = validate_target_ids(
            labels,
            number_of_classes=class_count,
            expected_rows=features.shape[0],
        )
    except ValueError as exc:
        raise TrainingDataError(f"{name} labels are invalid") from exc
    if identifiers.ndim != 1 or identifiers.shape[0] != features.shape[0]:
        raise TrainingDataError(f"{name} sample IDs must align with X and y")
    identifier_strings = np.asarray(identifiers, dtype=str)
    if any(not value for value in identifier_strings.tolist()):
        raise TrainingDataError(f"{name} sample IDs must be non-empty")
    if np.unique(identifier_strings).size != identifier_strings.size:
        raise TrainingDataError(f"{name} sample IDs must be unique")
    return (
        np.array(features, dtype=np.float64, copy=True),
        validated_labels,
        np.array(identifier_strings, copy=True),
    )


@dataclass(frozen=True, slots=True)
class TrainValidationData:
    X_train: np.ndarray
    y_train: np.ndarray
    sample_ids_train: np.ndarray
    X_validation: np.ndarray
    y_validation: np.ndarray
    sample_ids_validation: np.ndarray
    feature_count: int
    class_count: int

    def __post_init__(self) -> None:
        train = _validated_partition(
            self.X_train,
            self.y_train,
            self.sample_ids_train,
            name="training",
            feature_count=self.feature_count,
            class_count=self.class_count,
        )
        validation = _validated_partition(
            self.X_validation,
            self.y_validation,
            self.sample_ids_validation,
            name="validation",
            feature_count=self.feature_count,
            class_count=self.class_count,
        )
        if np.intersect1d(train[2], validation[2]).size:
            raise TrainingDataError("training and validation sample IDs must be disjoint")
        object.__setattr__(self, "X_train", train[0])
        object.__setattr__(self, "y_train", train[1])
        object.__setattr__(self, "sample_ids_train", train[2])
        object.__setattr__(self, "X_validation", validation[0])
        object.__setattr__(self, "y_validation", validation[1])
        object.__setattr__(self, "sample_ids_validation", validation[2])


def load_train_validation_data(
    self_ai_root: str | Path,
    *,
    feature_count: int,
    class_count: int,
) -> TrainValidationData:
    """Open only the two authorized development partitions."""
    root = Path(self_ai_root)
    with np.load(root / "data/processed/train_matrix_v1.npz", allow_pickle=False) as artifact:
        X_train = artifact["X"].copy()
        y_train = artifact["y"].copy()
        sample_ids_train = artifact["sample_ids"].copy()
    with np.load(root / "data/processed/validation_matrix_v1.npz", allow_pickle=False) as artifact:
        X_validation = artifact["X"].copy()
        y_validation = artifact["y"].copy()
        sample_ids_validation = artifact["sample_ids"].copy()
    return TrainValidationData(
        X_train,
        y_train,
        sample_ids_train,
        X_validation,
        y_validation,
        sample_ids_validation,
        feature_count,
        class_count,
    )


def require_finite_scalar(value: float, *, name: str) -> float:
    result = float(value)
    if not np.isfinite(result):
        raise TrainingNumericalError(f"{name} is NaN or infinite")
    return result


def require_finite_parameters(parameters) -> None:
    for parameter in parameters:
        if not np.isfinite(parameter.weights).all() or not np.isfinite(parameter.biases).all():
            raise TrainingNumericalError(f"{parameter.layer_name} parameters are not finite")
