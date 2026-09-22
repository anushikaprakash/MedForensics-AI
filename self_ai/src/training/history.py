"""Machine-readable, test-metric-free training history."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field

import numpy as np

from .exceptions import TrainingNumericalError


@dataclass(frozen=True, slots=True)
class EpochRecord:
    epoch: int
    training_loss: float
    validation_loss: float
    training_accuracy: float
    validation_accuracy: float
    validation_macro_f1: float
    learning_rate: float
    mean_gradient_norm: float
    maximum_gradient_norm: float
    batch_order_hash: str

    def __post_init__(self) -> None:
        numerical = (
            self.training_loss,
            self.validation_loss,
            self.training_accuracy,
            self.validation_accuracy,
            self.validation_macro_f1,
            self.learning_rate,
            self.mean_gradient_norm,
            self.maximum_gradient_norm,
        )
        if not all(np.isfinite(value) for value in numerical):
            raise TrainingNumericalError("training history contains NaN or infinity")


@dataclass(slots=True)
class TrainingHistory:
    records: list[EpochRecord] = field(default_factory=list)

    def append(self, record: EpochRecord) -> None:
        if self.records and record.epoch != self.records[-1].epoch + 1:
            raise ValueError("training history epochs must be contiguous")
        if not self.records and record.epoch != 1:
            raise ValueError("training history must begin at epoch 1")
        self.records.append(record)

    def as_list(self) -> list[dict[str, object]]:
        values = [asdict(item) for item in self.records]
        if any(any(key.startswith("test") for key in value) for value in values):
            raise ValueError("training history must not contain locked-test metrics")
        return values
