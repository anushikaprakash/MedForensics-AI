"""Load and validate the immutable Phase 9 training configuration."""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path

import numpy as np

from .exceptions import TrainingConfigError


@dataclass(frozen=True, slots=True)
class TrainingConfig:
    training_config_name: str
    training_config_version: str
    experiment_id: str
    model_name: str
    candidate_version: str
    architecture_config: str
    dataset_version: str
    processed_manifest: str
    train_matrix: str
    validation_matrix: str
    initialization_method: str
    initialization_seed: int
    shuffle_seed: int
    shuffle_policy: str
    optimizer: str
    batch_size: int
    learning_rate: float
    maximum_epochs: int
    early_stopping: bool
    patience: int
    minimum_delta: float
    selection_metric: str
    selection_direction: str
    training_metrics_cadence: str
    validation_metrics_cadence: str
    gradient_clipping: bool
    test_evaluated: bool
    pretrained_model_used: bool
    pretrained_weights_used: bool
    external_AI_used: bool
    external_dataset_used: bool
    real_patient_data_used: bool
    frozen_before_first_real_training: bool


def _positive_integer(value, *, field: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise TrainingConfigError(f"{field} must be a positive integer")
    return value


def _nonnegative_seed(value, *, field: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise TrainingConfigError(f"{field} must be a non-negative integer")
    return value


def _required_text(value, *, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise TrainingConfigError(f"{field} must be non-empty text")
    return value


def load_training_config(path: str | Path) -> TrainingConfig:
    """Load the one predeclared configuration and reject unsafe substitutions."""
    try:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise TrainingConfigError(f"could not read training config: {path}") from exc
    if not isinstance(raw, dict):
        raise TrainingConfigError("training config must be a JSON object")
    try:
        config = TrainingConfig(**raw)
    except TypeError as exc:
        raise TrainingConfigError("training config fields do not match the v1 contract") from exc

    for field in (
        "training_config_name", "training_config_version", "experiment_id", "model_name",
        "candidate_version", "architecture_config", "dataset_version", "processed_manifest",
        "train_matrix", "validation_matrix", "initialization_method", "shuffle_policy",
        "optimizer", "selection_metric", "selection_direction", "training_metrics_cadence",
        "validation_metrics_cadence",
    ):
        _required_text(getattr(config, field), field=field)
    _nonnegative_seed(config.initialization_seed, field="initialization_seed")
    _nonnegative_seed(config.shuffle_seed, field="shuffle_seed")
    _positive_integer(config.batch_size, field="batch_size")
    _positive_integer(config.maximum_epochs, field="maximum_epochs")
    _positive_integer(config.patience, field="patience")
    if (
        isinstance(config.learning_rate, bool)
        or not isinstance(config.learning_rate, (int, float))
        or not np.isfinite(config.learning_rate)
        or config.learning_rate <= 0.0
    ):
        raise TrainingConfigError("learning_rate must be finite and greater than zero")
    if (
        isinstance(config.minimum_delta, bool)
        or not isinstance(config.minimum_delta, (int, float))
        or not np.isfinite(config.minimum_delta)
        or config.minimum_delta < 0.0
    ):
        raise TrainingConfigError("minimum_delta must be finite and non-negative")
    if config.initialization_method != "He normal":
        raise TrainingConfigError("Phase 9 must use the verified He-normal initializer")
    if config.optimizer != "plain mini-batch gradient descent":
        raise TrainingConfigError("Phase 9 supports only our plain mini-batch gradient descent")
    if config.selection_metric != "validation_loss" or config.selection_direction != "lower_is_better":
        raise TrainingConfigError("model selection must use lower validation loss only")
    if not config.early_stopping:
        raise TrainingConfigError("the predeclared Phase 9 run requires early stopping")
    if config.gradient_clipping:
        raise TrainingConfigError("gradient clipping is not authorized for the first Phase 9 run")
    prohibited_true = {
        "test_evaluated": config.test_evaluated,
        "pretrained_model_used": config.pretrained_model_used,
        "pretrained_weights_used": config.pretrained_weights_used,
        "external_AI_used": config.external_AI_used,
        "external_dataset_used": config.external_dataset_used,
        "real_patient_data_used": config.real_patient_data_used,
    }
    if any(prohibited_true.values()):
        raise TrainingConfigError(f"prohibited Phase 9 configuration flag enabled: {prohibited_true}")
    if not config.frozen_before_first_real_training:
        raise TrainingConfigError("training configuration must be frozen before the first run")
    return config
