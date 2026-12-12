"""Verified inference and uncertainty reporting for frozen MFAI-Core v4.1."""

from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path
from typing import Any

import numpy as np

from self_ai.v3.feature_contract import LABELS

from .contracts import CORRELATION_STATES, FEATURE_COUNT, MODEL_NAME, MODEL_VERSION
from .features import project_v4_tensor, sequence_summary
from .models import DomainGeneralizedGRU
from .training import _ood_scores, class_predictions, temperature_scale


def _sha256(path: Path) -> str:
    digest = sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


class DomainGeneralizedInferenceEngine:
    """Load only a hash-verified frozen bundle and preserve uncertainty."""

    def __init__(self, bundle: str | Path):
        self.bundle = Path(bundle)
        self.freeze = json.loads((self.bundle / "FREEZE_MANIFEST.json").read_text(encoding="utf-8"))
        for name, expected in self.freeze["files"].items():
            if _sha256(self.bundle / name) != expected:
                raise ValueError(f"MFAI-Core v4.1 bundle verification failed: {name}")
        self.model, self.metadata = DomainGeneralizedGRU.load(self.bundle)
        self.ood = json.loads((self.bundle / "ood_state.json").read_text(encoding="utf-8"))
        self.model_hash = str(self.freeze["model_hash"])

    @staticmethod
    def _project(features: np.ndarray) -> np.ndarray:
        values = np.asarray(features)
        if values.ndim != 3:
            raise ValueError("V4.1 inference requires a [batch, time, feature] tensor")
        if values.shape[2] == 53:
            return project_v4_tensor(values)
        if values.shape[2] == FEATURE_COUNT:
            if not np.isfinite(values).all():
                raise ValueError("V4.1 inference input must be finite")
            return np.asarray(values, dtype=np.float32)
        raise ValueError(f"V4.1 inference requires 53 raw or {FEATURE_COUNT} projected features")

    def predict(self, features: np.ndarray, mask: np.ndarray) -> list[dict[str, Any]]:
        projected = self._project(features)
        active = np.asarray(mask, dtype=np.float32)
        output = self.model.predict_proba(projected, active)
        probability = temperature_scale(output["class_probabilities"], self.metadata["temperature"])
        predicted = class_predictions(
            probability,
            self.metadata["normal_threshold"],
            output["anomaly_probability"],
        )
        summaries = sequence_summary(projected, active)
        ood_score = _ood_scores(self.ood["method"], probability, output["pooled"], summaries, self.ood)
        attack_probability = output["correlation_probabilities"][:, 1:].sum(axis=1)
        correlation_argmax = np.argmax(output["correlation_probabilities"][:, 1:], axis=1) + 1
        correlation_state = np.where(
            attack_probability >= self.metadata["correlation_threshold"], correlation_argmax, 0
        )
        results = []
        for index in range(probability.shape[0]):
            confidence = float(probability[index].max())
            score = float(ood_score[index])
            if score > float(self.ood["threshold"]):
                distribution_state = "OUT_OF_DISTRIBUTION"
            elif score > float(self.ood["threshold"]) * float(self.ood["low_confidence_multiplier"]) or confidence < float(self.ood["softmax_low_confidence_threshold"]):
                distribution_state = "LOW_CONFIDENCE"
            else:
                distribution_state = "IN_DISTRIBUTION"
            top_class = int(np.argmax(probability[index]))
            membership = output["membership_probability"][index]
            results.append(
                {
                    "model_name": MODEL_NAME,
                    "model_version": MODEL_VERSION,
                    "model_hash": self.model_hash,
                    "model_assessment": distribution_state,
                    "top_class": LABELS[top_class],
                    "predicted_incident_class": LABELS[int(predicted[index])],
                    "class_scores": {
                        name: float(probability[index, class_id])
                        for class_id, name in enumerate(LABELS)
                    },
                    "normal_anomaly_gate_probability": float(output["anomaly_probability"][index]),
                    "confidence": confidence,
                    "ood_method": self.ood["method"],
                    "ood_score": score,
                    "attack_chain_probability": float(attack_probability[index]),
                    "correlation_state": CORRELATION_STATES[int(correlation_state[index])],
                    "event_membership_probability": [float(value) for value in membership],
                    "event_membership": [
                        "YES" if value >= self.metadata["membership_threshold"]
                        else ("UNCERTAIN" if value >= 0.35 else "NO")
                        for value in membership
                    ],
                    "recommendation": "Human review required." if distribution_state != "IN_DISTRIBUTION" else "Human review supported.",
                    "review_required": True,
                }
            )
        return results
