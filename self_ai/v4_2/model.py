"""Hierarchical GRU model with robust normal and correlation gates."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np

from self_ai.v4_1.features import sequence_summary
from self_ai.v4_1.models import DomainGeneralizedGRU, V41Spec

from .contracts import FEATURE_COUNT, MODEL_NAME, MODEL_VERSION
from .forest import BinaryExtraForest


def _temperature(probabilities: np.ndarray, value: float) -> np.ndarray:
    logits = np.log(np.clip(probabilities, 1e-12, 1.0)) / float(value)
    logits -= logits.max(axis=1, keepdims=True)
    exponential = np.exp(np.clip(logits, -60.0, 60.0))
    return exponential / exponential.sum(axis=1, keepdims=True)


class CrossDomainHierarchicalGRU:
    """GRU encoder plus explicit NORMAL/SUSPICIOUS and correlation stages."""

    def __init__(
        self,
        base: DomainGeneralizedGRU,
        gate: BinaryExtraForest,
        correlation: BinaryExtraForest,
        summary_mean: np.ndarray,
        summary_scale: np.ndarray,
        feature_mask: np.ndarray,
        metadata: dict[str, Any],
    ):
        self.base = base
        self.gate = gate
        self.correlation = correlation
        self.summary_mean = np.asarray(summary_mean, dtype=np.float64)
        self.summary_scale = np.asarray(summary_scale, dtype=np.float64)
        self.feature_mask = np.asarray(feature_mask, dtype=np.float64)
        self.metadata = metadata

    @property
    def parameter_count(self) -> int:
        return int(
            self.base.parameter_count
            + self.gate.parameter_count
            + self.correlation.parameter_count
            + self.summary_mean.size
            + self.summary_scale.size
        )

    def _prepare(self, features: np.ndarray, mask: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        values = np.asarray(features, dtype=np.float64)
        active = np.asarray(mask, dtype=np.float64)
        if values.ndim != 3 or values.shape[:2] != active.shape or values.shape[2] != FEATURE_COUNT:
            raise ValueError(f"V4.2 requires [batch, time, {FEATURE_COUNT}] features and matching mask")
        if not np.isfinite(values).all() or not np.isfinite(active).all():
            raise ValueError("V4.2 input must be finite")
        selected = values * self.feature_mask[None, None, :]
        summary = sequence_summary(selected, active)
        standardized = (summary - self.summary_mean) / self.summary_scale
        return selected, standardized

    def predict_proba(self, features: np.ndarray, mask: np.ndarray) -> dict[str, np.ndarray]:
        selected, standardized = self._prepare(features, mask)
        output = self.base.predict_proba(selected, mask)
        anomaly_probability = np.clip(self.gate.predict_proba(standardized), 1e-6, 1.0 - 1e-6)
        conditional = output["class_probabilities"][:, 1:]
        conditional /= np.maximum(conditional.sum(axis=1, keepdims=True), 1e-12)
        class_probability = np.concatenate(
            [(1.0 - anomaly_probability)[:, None], anomaly_probability[:, None] * conditional],
            axis=1,
        )
        class_probability = _temperature(class_probability, self.metadata.get("temperature", 1.0))
        related = np.clip(self.correlation.predict_proba(standardized), 1e-6, 1.0 - 1e-6)
        base_related = output["correlation_probabilities"][:, 1:]
        base_related /= np.maximum(base_related.sum(axis=1, keepdims=True), 1e-12)
        correlation_probability = np.concatenate(
            [(1.0 - related)[:, None], related[:, None] * base_related], axis=1
        )
        return {
            "class_probabilities": class_probability,
            "anomaly_probability": anomaly_probability,
            "correlation_probabilities": correlation_probability,
            "membership_probability": output["membership_probability"],
            "pooled": output["pooled"],
            "token": output["token"],
            "standardized_summary": standardized,
        }

    def save(self, directory: str | Path) -> None:
        root = Path(directory)
        root.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(root / "weights.npz", **self.base.parameters)
        np.savez_compressed(
            root / "preprocessing.npz",
            summary_mean=self.summary_mean,
            summary_scale=self.summary_scale,
            feature_mask=self.feature_mask,
        )
        (root / "gate_forest.json").write_text(
            json.dumps(self.gate.to_dict(), indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        (root / "correlation_forest.json").write_text(
            json.dumps(self.correlation.to_dict(), indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        architecture = {
            "model_name": MODEL_NAME,
            "model_version": MODEL_VERSION,
            "family": "hierarchical GRU",
            "input_features": FEATURE_COUNT,
            "hidden_size": self.base.spec.hidden_size,
            "stage_1": "domain-balanced Extra-Trees NORMAL versus SUSPICIOUS gate",
            "stage_2": "GRU pooled six-class conditional anomaly head",
            "governed_outputs": 7,
            "correlation": "separate relational-evidence Extra-Trees gate plus GRU correlation subtype",
            "membership": "GRU token membership head",
            "parameter_count": self.parameter_count,
            "pretrained": False,
        }
        (root / "architecture.json").write_text(
            json.dumps(architecture, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        (root / "metadata.json").write_text(
            json.dumps(self.metadata, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )

    @classmethod
    def load(cls, directory: str | Path) -> "CrossDomainHierarchicalGRU":
        root = Path(directory)
        architecture = json.loads((root / "architecture.json").read_text(encoding="utf-8"))
        metadata = json.loads((root / "metadata.json").read_text(encoding="utf-8"))
        arrays = np.load(root / "weights.npz")
        spec = V41Spec(
            hidden_size=int(architecture["hidden_size"]),
            seed=int(metadata["seed"]),
            epochs=int(metadata["epochs"]),
            batch_size=int(metadata["batch_size"]),
        )
        base = DomainGeneralizedGRU(
            spec, {name: np.asarray(arrays[name], dtype=np.float64) for name in arrays.files}
        )
        prep = np.load(root / "preprocessing.npz")
        model = cls(
            base,
            BinaryExtraForest.from_dict(json.loads((root / "gate_forest.json").read_text(encoding="utf-8"))),
            BinaryExtraForest.from_dict(json.loads((root / "correlation_forest.json").read_text(encoding="utf-8"))),
            prep["summary_mean"],
            prep["summary_scale"],
            prep["feature_mask"],
            metadata,
        )
        if model.parameter_count != int(architecture["parameter_count"]):
            raise ValueError("serialized V4.2 parameter count mismatch")
        return model
