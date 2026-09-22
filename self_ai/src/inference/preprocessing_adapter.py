"""Training-compatible feature extraction and frozen Phase 4 preprocessing."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass

import numpy as np

from self_ai.src.data_generation.features import extract_features
from self_ai.src.preprocessing.feature_extractor import COUNT_FEATURES, ordered_unscaled_vector
from self_ai.src.preprocessing.normalizer import TrainOnlyMinMax

from .input_adapter import AdaptedInput
from .validators import InferenceConfigurationError, InferenceNumericalError, immutable_json_hash


@dataclass(frozen=True, slots=True)
class PreparedFeatures:
    raw_features: dict
    unscaled_vector: np.ndarray
    processed_vector: np.ndarray


class FrozenPreprocessingAdapter:
    """Load saved training parameters without ever calling ``fit``."""

    def __init__(self, bundle):
        self.feature_names = tuple(item["name"] for item in bundle.feature_order["features"])
        self.feature_count = len(self.feature_names)
        self.state = deepcopy(bundle.preprocessing_state)
        count_parameters = self.state.get("count_features")
        if not isinstance(count_parameters, dict) or set(count_parameters) != set(COUNT_FEATURES):
            raise InferenceConfigurationError("saved count-feature preprocessing state is incompatible")
        if self.state.get("fitted_on") != "training partition only":
            raise InferenceConfigurationError("preprocessing state was not fitted on training only")
        if self.state.get("log_transform") != "log1p":
            raise InferenceConfigurationError("saved log-transform contract is incompatible")
        if "never refit or clip" not in str(self.state.get("out_of_range_policy", "")):
            raise InferenceConfigurationError("saved out-of-range policy is incompatible")
        self._normalizer = TrainOnlyMinMax(COUNT_FEATURES)
        self._normalizer.parameters = deepcopy(count_parameters)
        self._normalizer.fitted_on = self.state["fitted_on"]
        self._count_indices = tuple(self.feature_names.index(name) for name in COUNT_FEATURES)
        self._initial_state_hash = immutable_json_hash(self.state)

    @property
    def state_hash(self) -> str:
        return immutable_json_hash(self.state)

    def transform(self, adapted: AdaptedInput) -> PreparedFeatures:
        before = self.state_hash
        history = [item.extractor_event for item in adapted.prior_events]
        raw = extract_features(adapted.event.extractor_event, history)
        if set(raw) != set(self.feature_names):
            raise InferenceNumericalError("inference extractor did not produce the canonical feature set")
        record = {
            "features": raw,
            "observable": {"event_timestamp": adapted.event.canonical["event_timestamp"]},
        }
        unscaled = ordered_unscaled_vector(record, list(self.feature_names))
        processed = np.array(unscaled, dtype=np.float64, copy=True)
        count_values = processed[list(self._count_indices)].reshape(1, -1)
        processed[list(self._count_indices)] = self._normalizer.transform(count_values)[0]
        if processed.shape != (self.feature_count,):
            raise InferenceNumericalError("preprocessed feature vector has the wrong width")
        if not np.isfinite(processed).all():
            raise InferenceNumericalError("preprocessed feature vector contains NaN or infinity")
        if self.state_hash != before or self.state_hash != self._initial_state_hash:
            raise RuntimeError("inference modified frozen preprocessing state")
        unscaled.setflags(write=False)
        processed.setflags(write=False)
        return PreparedFeatures(raw_features=dict(raw), unscaled_vector=unscaled, processed_vector=processed)
