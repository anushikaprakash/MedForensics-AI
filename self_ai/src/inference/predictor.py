"""Read-only prediction orchestration over the existing MFAI forward implementation."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from self_ai.src.explainability.validators import assert_parameters_unchanged, parameter_snapshots
from self_ai.src.neural_network.softmax import validate_probabilities

from .validators import InferenceNumericalError, require_finite_vector


@dataclass(frozen=True, slots=True)
class PredictionComputation:
    logits: np.ndarray
    probabilities: np.ndarray
    class_id: int
    class_name: str
    top_softmax_score: float
    scores: dict[str, float]
    probability_row_sum_error: float


class LocalPredictor:
    def __init__(self, network, *, probability_tolerance: float):
        self.network = network
        self.probability_tolerance = float(probability_tolerance)

    def predict(self, processed_vector) -> PredictionComputation:
        width = self.network.architecture.input_features
        vector = require_finite_vector(processed_vector, width=width, name="processed vector")
        snapshots = parameter_snapshots(self.network)
        try:
            forward = self.network.forward(vector.reshape(1, -1))
        except Exception as exc:
            raise InferenceNumericalError("local model forward propagation failed") from exc
        logits = np.asarray(forward.logits, dtype=np.float64)
        probabilities = np.asarray(forward.probabilities, dtype=np.float64)
        expected = (1, self.network.architecture.output_classes)
        if logits.shape != expected or not np.isfinite(logits).all():
            raise InferenceNumericalError("model logits failed shape or finiteness validation")
        try:
            validate_probabilities(
                probabilities,
                expected_width=expected[1],
                tolerance=self.probability_tolerance,
            )
        except Exception as exc:
            raise InferenceNumericalError("softmax scores failed runtime validation") from exc
        class_id = int(np.argmax(probabilities[0]))
        names = self.network.label_map.names
        if not 0 <= class_id < len(names):
            raise InferenceNumericalError("predicted class ID is outside the label map")
        assert_parameters_unchanged(self.network, snapshots)
        logits = np.array(logits, copy=True)
        probabilities = np.array(probabilities, copy=True)
        logits.setflags(write=False)
        probabilities.setflags(write=False)
        return PredictionComputation(
            logits=logits,
            probabilities=probabilities,
            class_id=class_id,
            class_name=names[class_id],
            top_softmax_score=float(probabilities[0, class_id]),
            scores={name: float(probabilities[0, index]) for index, name in enumerate(names)},
            probability_row_sum_error=abs(float(probabilities[0].sum()) - 1.0),
        )
