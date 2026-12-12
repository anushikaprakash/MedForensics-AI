"""Hash-verified inference for frozen MFAI-Core V4.2 research candidates."""

from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path
from typing import Any

import numpy as np

from self_ai.v3.feature_contract import LABELS
from self_ai.v4_1.contracts import CORRELATION_STATES
from self_ai.v4_1.features import project_v4_tensor
from self_ai.v4_1.training import _ood_scores

from .contracts import FEATURE_COUNT, MODEL_NAME, MODEL_VERSION
from .model import CrossDomainHierarchicalGRU


def _sha256(path: Path) -> str:
    digest = sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


class CrossDomainInferenceEngine:
    """Load a verified immutable bundle and expose uncertainty, never autonomy."""

    def __init__(self, bundle: str | Path):
        self.bundle = Path(bundle)
        self.freeze = json.loads(
            (self.bundle / "FREEZE_MANIFEST.json").read_text(encoding="utf-8")
        )
        for name, expected in self.freeze["files"].items():
            if _sha256(self.bundle / name) != expected:
                raise ValueError(f"MFAI-Core V4.2 bundle verification failed: {name}")
        self.model = CrossDomainHierarchicalGRU.load(self.bundle)
        self.metadata = self.model.metadata
        self.ood = json.loads((self.bundle / "ood_state.json").read_text(encoding="utf-8"))
        self.model_hash = str(self.freeze["model_hash"])

    @staticmethod
    def _project(features: np.ndarray) -> np.ndarray:
        values = np.asarray(features)
        if values.ndim != 3:
            raise ValueError("V4.2 inference requires a [batch, time, feature] tensor")
        if values.shape[2] == 53:
            return project_v4_tensor(values)
        if values.shape[2] == FEATURE_COUNT:
            if not np.isfinite(values).all():
                raise ValueError("V4.2 inference input must be finite")
            return np.asarray(values, dtype=np.float32)
        raise ValueError(f"V4.2 inference requires 53 raw or {FEATURE_COUNT} projected features")

    def predict(self, features: np.ndarray, mask: np.ndarray) -> list[dict[str, Any]]:
        projected = self._project(features)
        active = np.asarray(mask, dtype=np.float32)
        output = self.model.predict_proba(projected, active)
        probabilities = output["class_probabilities"]
        predicted = np.where(
            output["anomaly_probability"] >= float(self.metadata["normal_gate_threshold"]),
            1 + np.argmax(probabilities[:, 1:], axis=1),
            0,
        )
        ood_score = _ood_scores(
            self.ood["method"],
            probabilities,
            output["pooled"],
            output["standardized_summary"],
            self.ood,
        )
        related = output["correlation_probabilities"][:, 1:].sum(axis=1)
        related_type = np.argmax(output["correlation_probabilities"][:, 1:], axis=1) + 1
        correlation = np.where(
            related >= float(self.metadata["correlation_threshold"]), related_type, 0
        )
        rows: list[dict[str, Any]] = []
        for index in range(probabilities.shape[0]):
            confidence = float(probabilities[index].max())
            score = float(ood_score[index])
            threshold = float(self.ood["threshold"])
            if score > threshold:
                state = "OUT_OF_DISTRIBUTION"
            elif score > threshold * float(self.ood["low_confidence_multiplier"]) or confidence < float(
                self.ood["softmax_low_confidence_threshold"]
            ):
                state = "LOW_CONFIDENCE"
            else:
                state = "IN_DISTRIBUTION"
            membership = output["membership_probability"][index]
            rows.append(
                {
                    "model_name": MODEL_NAME,
                    "model_version": MODEL_VERSION,
                    "model_hash": self.model_hash,
                    "model_assessment": state,
                    "predicted_incident_class": LABELS[int(predicted[index])],
                    "class_scores": {
                        name: float(probabilities[index, class_id])
                        for class_id, name in enumerate(LABELS)
                    },
                    "normal_suspicious_probability": float(output["anomaly_probability"][index]),
                    "confidence": confidence,
                    "ood_method": self.ood["method"],
                    "ood_score": score,
                    "attack_chain_probability": float(related[index]),
                    "correlation_state": CORRELATION_STATES[int(correlation[index])],
                    "event_membership_probability": [float(value) for value in membership],
                    "event_membership": [
                        "YES"
                        if value >= float(self.metadata["membership_threshold"])
                        else ("UNCERTAIN" if value >= 0.35 else "NO")
                        for value in membership
                    ],
                    "recommendation": "Human review required.",
                    "review_required": True,
                }
            )
        return rows
