"""Final hierarchical GRU with calibrated normal gate and link graph."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np

from self_ai.v4_1.features import sequence_summary
from self_ai.v4_1.models import DomainGeneralizedGRU, V41Spec
from self_ai.v4_2.forest import BinaryExtraForest
from self_ai.v4_2.model import _temperature

from .contracts import FEATURE_COUNT, MODEL_NAME, MODEL_VERSION
from .correlation import LinkPolicy, graph_features


class FinalMFAIModel:
    def __init__(
        self,
        base: DomainGeneralizedGRU,
        normal_gate: BinaryExtraForest,
        correlation_gate: BinaryExtraForest,
        summary_mean: np.ndarray,
        summary_scale: np.ndarray,
        feature_mask: np.ndarray,
        graph_mean: np.ndarray,
        graph_scale: np.ndarray,
        policy: LinkPolicy,
        metadata: dict[str, Any],
    ):
        self.base = base
        self.normal_gate = normal_gate
        self.correlation_gate = correlation_gate
        self.summary_mean = np.asarray(summary_mean, dtype=np.float64)
        self.summary_scale = np.asarray(summary_scale, dtype=np.float64)
        self.feature_mask = np.asarray(feature_mask, dtype=np.float64)
        self.graph_mean = np.asarray(graph_mean, dtype=np.float64)
        self.graph_scale = np.asarray(graph_scale, dtype=np.float64)
        self.policy = policy
        self.metadata = metadata

    @property
    def parameter_count(self) -> int:
        return int(
            self.base.parameter_count
            + self.normal_gate.parameter_count
            + self.correlation_gate.parameter_count
            + self.summary_mean.size
            + self.summary_scale.size
            + self.graph_mean.size
            + self.graph_scale.size
            + len(self.policy.weights)
        )

    def predict_proba(self, features: np.ndarray, mask: np.ndarray) -> dict[str, Any]:
        values = np.asarray(features, dtype=np.float64)
        active = np.asarray(mask, dtype=np.float64)
        if values.ndim != 3 or values.shape[:2] != active.shape or values.shape[2] != FEATURE_COUNT:
            raise ValueError(f"final MFAI requires [batch, time, {FEATURE_COUNT}] features")
        if not np.isfinite(values).all() or not np.isfinite(active).all():
            raise ValueError("final MFAI inputs must be finite")
        selected = values * self.feature_mask[None, None, :]
        base_output = self.base.predict_proba(selected, active)
        summary = sequence_summary(selected, active)
        standardized = (summary - self.summary_mean) / self.summary_scale
        suspicious = np.clip(self.normal_gate.predict_proba(standardized), 1e-6, 1.0 - 1e-6)
        conditional = base_output["class_probabilities"][:, 1:]
        conditional /= np.maximum(conditional.sum(axis=1, keepdims=True), 1e-12)
        class_probability = np.concatenate(
            [(1.0 - suspicious)[:, None], suspicious[:, None] * conditional], axis=1
        )
        class_probability = _temperature(class_probability, self.metadata.get("temperature", 1.0))
        graph, graph_diagnostics = graph_features(selected, active, suspicious, self.policy)
        graph_standardized = (graph - self.graph_mean) / self.graph_scale
        related = np.clip(self.correlation_gate.predict_proba(graph_standardized), 1e-6, 1.0 - 1e-6)
        subtype = base_output["correlation_probabilities"][:, 1:]
        subtype /= np.maximum(subtype.sum(axis=1, keepdims=True), 1e-12)
        correlation = np.concatenate([(1.0 - related)[:, None], related[:, None] * subtype], axis=1)
        return {
            "class_probabilities": class_probability,
            "anomaly_probability": suspicious,
            "correlation_probabilities": correlation,
            "membership_probability": base_output["membership_probability"],
            "pooled": base_output["pooled"],
            "token": base_output["token"],
            "standardized_summary": standardized,
            "graph_features": graph,
            "graph_diagnostics": graph_diagnostics,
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
            graph_mean=self.graph_mean,
            graph_scale=self.graph_scale,
        )
        (root / "normal_gate_forest.json").write_text(
            json.dumps(self.normal_gate.to_dict(), indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        (root / "correlation_graph_forest.json").write_text(
            json.dumps(self.correlation_gate.to_dict(), indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        correlation_logic = {
            "method": "multi-signal adjacent-event link graph with bridge events",
            "window_minutes": self.policy.window_minutes,
            "maximum_events": self.policy.maximum_events,
            "pair_threshold": self.policy.pair_threshold,
            "weights": list(self.policy.weights),
            "signals": [
                "temporal proximity", "identity overlap", "host overlap", "source overlap",
                "session overlap", "resource proxy", "event-category compatibility", "causal order",
            ],
            "bridge_policy": "normal-looking successful authentication may link failed authentication to later EHR/network/file activity",
        }
        (root / "correlation_logic.json").write_text(
            json.dumps(correlation_logic, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        architecture = {
            "model_name": MODEL_NAME,
            "model_version": MODEL_VERSION,
            "family": "hierarchical GRU final correction",
            "hidden_size": self.base.spec.hidden_size,
            "input_features": FEATURE_COUNT,
            "governed_outputs": 7,
            "normal_gate": "calibrated domain/class-balanced Extra-Trees",
            "correlation": correlation_logic["method"],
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
    def load(cls, directory: str | Path) -> "FinalMFAIModel":
        root = Path(directory)
        architecture = json.loads((root / "architecture.json").read_text(encoding="utf-8"))
        metadata = json.loads((root / "metadata.json").read_text(encoding="utf-8"))
        arrays = np.load(root / "weights.npz")
        base = DomainGeneralizedGRU(
            V41Spec(
                hidden_size=int(architecture["hidden_size"]),
                seed=int(metadata["seed"]),
                epochs=int(metadata["epochs"]),
                batch_size=int(metadata["batch_size"]),
            ),
            {name: np.asarray(arrays[name], dtype=np.float64) for name in arrays.files},
        )
        prep = np.load(root / "preprocessing.npz")
        logic = json.loads((root / "correlation_logic.json").read_text(encoding="utf-8"))
        model = cls(
            base,
            BinaryExtraForest.from_dict(json.loads((root / "normal_gate_forest.json").read_text(encoding="utf-8"))),
            BinaryExtraForest.from_dict(json.loads((root / "correlation_graph_forest.json").read_text(encoding="utf-8"))),
            prep["summary_mean"],
            prep["summary_scale"],
            prep["feature_mask"],
            prep["graph_mean"],
            prep["graph_scale"],
            LinkPolicy(
                window_minutes=int(logic["window_minutes"]),
                maximum_events=int(logic["maximum_events"]),
                pair_threshold=float(logic["pair_threshold"]),
                weights=tuple(float(value) for value in logic["weights"]),
            ),
            metadata,
        )
        if model.parameter_count != int(architecture["parameter_count"]):
            raise ValueError("final MFAI parameter count mismatch")
        return model
