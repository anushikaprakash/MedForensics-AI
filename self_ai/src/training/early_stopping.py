"""Validation-loss-only early stopping state machine."""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .exceptions import TrainingConfigError, TrainingNumericalError


@dataclass(slots=True)
class EarlyStopping:
    patience: int
    minimum_delta: float
    best_validation_loss: float = field(default=float("inf"), init=False)
    best_epoch: int = field(default=0, init=False)
    epochs_without_improvement: int = field(default=0, init=False)
    stopped: bool = field(default=False, init=False)

    def __post_init__(self) -> None:
        if isinstance(self.patience, bool) or not isinstance(self.patience, int) or self.patience < 1:
            raise TrainingConfigError("early-stopping patience must be positive")
        if not np.isfinite(self.minimum_delta) or self.minimum_delta < 0.0:
            raise TrainingConfigError("early-stopping minimum_delta must be finite and non-negative")

    def observe_validation_loss(self, *, epoch: int, validation_loss: float) -> tuple[bool, bool]:
        """Record validation loss only and return (improved, should_stop)."""
        if isinstance(epoch, bool) or not isinstance(epoch, int) or epoch < 1:
            raise TrainingConfigError("epoch must be a positive integer")
        if not np.isfinite(validation_loss):
            raise TrainingNumericalError("validation loss is NaN or infinite")
        improved = validation_loss < self.best_validation_loss - self.minimum_delta
        if improved:
            self.best_validation_loss = float(validation_loss)
            self.best_epoch = epoch
            self.epochs_without_improvement = 0
        else:
            self.epochs_without_improvement += 1
        self.stopped = self.epochs_without_improvement >= self.patience
        return improved, self.stopped
