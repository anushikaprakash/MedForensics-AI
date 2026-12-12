"""Verified runtime loading and inference for the frozen V4 research candidate."""

from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path
from typing import Any

import numpy as np

from .contracts import CORRELATION_STATES, LABELS, MODEL_NAME, MODEL_VERSION
from .models import SequenceCandidate


def _sha256(path: Path) -> str:
    digest = sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


class SequenceInferenceEngine:
    def __init__(self, bundle: str | Path):
        self.bundle = Path(bundle)
        self.freeze = json.loads((self.bundle / "FREEZE_MANIFEST.json").read_text(encoding="utf-8"))
        for name, expected in self.freeze["files"].items():
            actual = _sha256(self.bundle / name)
            if actual != expected:
                raise ValueError(f"MFAI-Core v4 bundle verification failed: {name}")
        self.model, self.metadata = SequenceCandidate.load(self.bundle)
        self.model_hash = self.freeze["model_hash"]

    @staticmethod
    def _temperature_scale(probabilities: np.ndarray, temperature: float) -> np.ndarray:
        logits = np.log(np.clip(probabilities, 1e-12, 1.0)) / temperature
        logits -= logits.max(axis=1, keepdims=True)
        exponential = np.exp(logits)
        return exponential / exponential.sum(axis=1, keepdims=True)

    def predict(self, features: np.ndarray, mask: np.ndarray) -> list[dict[str, Any]]:
        output = self.model.predict_proba(features, mask)
        class_probability = self._temperature_scale(output["class_probabilities"], self.metadata["temperature"])
        anomaly = 1 + np.argmax(class_probability[:, 1:], axis=1)
        predicted = np.where(class_probability[:, 0] >= self.metadata["normal_threshold"], 0, anomaly)
        attack_probability = output["correlation_probabilities"][:, 1:].sum(axis=1)
        correlation_argmax = np.argmax(output["correlation_probabilities"][:, 1:], axis=1) + 1
        correlation_state = np.where(attack_probability >= self.metadata["correlation_threshold"], correlation_argmax, 0)
        results = []
        for index in range(class_probability.shape[0]):
            membership = output["membership_probability"][index]
            results.append(
                {
                    "model_name": MODEL_NAME,
                    "model_version": MODEL_VERSION,
                    "model_hash": self.model_hash,
                    "predicted_incident_class": LABELS[int(predicted[index])],
                    "class_scores": {name: float(class_probability[index, class_id]) for class_id, name in enumerate(LABELS)},
                    "attack_chain_probability": float(attack_probability[index]),
                    "correlation_state": CORRELATION_STATES[int(correlation_state[index])],
                    "event_membership_probability": [float(value) for value in membership],
                    "event_membership": [
                        "YES" if value >= self.metadata["membership_threshold"] else ("UNCERTAIN" if value >= 0.35 else "NO")
                        for value in membership
                    ],
                    "confidence": float(class_probability[index].max()),
                    "review_required": True,
                }
            )
        return results
