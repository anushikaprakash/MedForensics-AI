"""Small from-scratch GRU used by MFAI-Core v4.1 research."""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
from typing import Any

import numpy as np

from self_ai.v3.feature_contract import LABELS
from self_ai.v4.contracts import CORRELATION_STATES

from .contracts import FEATURE_COUNT


def _sigmoid(value: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-np.clip(value, -30.0, 30.0)))


def _softmax(value: np.ndarray) -> np.ndarray:
    shifted = value - np.max(value, axis=1, keepdims=True)
    exponential = np.exp(np.clip(shifted, -60.0, 60.0))
    return exponential / exponential.sum(axis=1, keepdims=True)


@dataclass(frozen=True)
class V41Spec:
    hidden_size: int = 12
    seed: int = 451101
    epochs: int = 34
    batch_size: int = 48
    head_learning_rate: float = 0.14
    encoder_learning_rate: float = 0.002
    perturbation: float = 0.012


class DomainGeneralizedGRU:
    def __init__(self, spec: V41Spec, parameters: dict[str, np.ndarray] | None = None):
        self.spec = spec
        self.rng = np.random.default_rng(spec.seed)
        self.parameters = parameters or self._initialise()

    @property
    def parameter_count(self) -> int:
        return int(sum(value.size for value in self.parameters.values()))

    @property
    def encoder_names(self) -> tuple[str, ...]:
        return ("enc_Wx", "enc_Wh", "enc_b")

    def _normal(self, shape: tuple[int, ...], fan_in: int) -> np.ndarray:
        return self.rng.normal(0.0, np.sqrt(1.0 / max(1, fan_in)), shape).astype(np.float64)

    def _initialise(self) -> dict[str, np.ndarray]:
        hidden = self.spec.hidden_size
        pooled = hidden + 2 * FEATURE_COUNT + 1
        return {
            "enc_Wx": self._normal((FEATURE_COUNT, 3 * hidden), FEATURE_COUNT),
            "enc_Wh": self._normal((hidden, 3 * hidden), hidden),
            "enc_b": np.zeros(3 * hidden),
            "head_W_class": self._normal((pooled, len(LABELS)), pooled),
            "head_b_class": np.zeros(len(LABELS)),
            "head_W_anomaly_hidden": self._normal((pooled, 16), pooled),
            "head_b_anomaly_hidden": np.zeros(16),
            "head_W_anomaly": self._normal((16, 1), 16),
            "head_b_anomaly": np.zeros(1),
            "head_W_correlation": self._normal((pooled, len(CORRELATION_STATES)), pooled),
            "head_b_correlation": np.zeros(len(CORRELATION_STATES)),
            "head_W_membership": self._normal((hidden, 1), hidden),
            "head_b_membership": np.zeros(1),
        }

    def encode(self, features: np.ndarray, mask: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        values = np.asarray(features, dtype=np.float64)
        active = np.asarray(mask, dtype=np.float64)
        if values.ndim != 3 or values.shape[:2] != active.shape or values.shape[2] != FEATURE_COUNT:
            raise ValueError(f"V4.1 GRU requires [batch, time, {FEATURE_COUNT}] features and matching mask")
        if not np.isfinite(values).all() or not np.isfinite(active).all():
            raise ValueError("V4.1 sequence input must be finite")
        batch, steps, _ = values.shape
        hidden = self.spec.hidden_size
        state = np.zeros((batch, hidden))
        token = np.zeros((batch, steps, hidden))
        wx_z, wx_r, wx_n = np.split(self.parameters["enc_Wx"], 3, axis=1)
        wh_z, wh_r, wh_n = np.split(self.parameters["enc_Wh"], 3, axis=1)
        b_z, b_r, b_n = np.split(self.parameters["enc_b"], 3)
        for step in range(steps):
            value = values[:, step]
            update = _sigmoid(value @ wx_z + state @ wh_z + b_z)
            reset = _sigmoid(value @ wx_r + state @ wh_r + b_r)
            candidate = np.tanh(value @ wx_n + (reset * state) @ wh_n + b_n)
            proposed = (1.0 - update) * candidate + update * state
            present = active[:, step:step + 1]
            state = present * proposed + (1.0 - present) * state
            token[:, step] = state * present
        denominator = np.maximum(active.sum(axis=1, keepdims=True), 1.0)
        recurrent_pool = np.sum(token * active[:, :, None], axis=1) / denominator
        feature_mean = np.sum(values * active[:, :, None], axis=1) / denominator
        feature_maximum = np.max(np.where(active[:, :, None] > 0, values, -np.inf), axis=1)
        feature_maximum[~np.isfinite(feature_maximum)] = 0.0
        length_fraction = active.sum(axis=1, keepdims=True) / active.shape[1]
        pooled = np.concatenate([recurrent_pool, feature_mean, feature_maximum, length_fraction], axis=1)
        return pooled, token

    def predict_proba(self, features: np.ndarray, mask: np.ndarray) -> dict[str, np.ndarray]:
        pooled, token = self.encode(features, mask)
        return {
            "class_probabilities": _softmax(pooled @ self.parameters["head_W_class"] + self.parameters["head_b_class"]),
            "anomaly_probability": _sigmoid(
                np.tanh(
                    pooled @ self.parameters["head_W_anomaly_hidden"]
                    + self.parameters["head_b_anomaly_hidden"]
                ) @ self.parameters["head_W_anomaly"]
                + self.parameters["head_b_anomaly"]
            )[:, 0],
            "correlation_probabilities": _softmax(
                pooled @ self.parameters["head_W_correlation"] + self.parameters["head_b_correlation"]
            ),
            "membership_probability": _sigmoid(
                token @ self.parameters["head_W_membership"] + self.parameters["head_b_membership"]
            )[:, :, 0],
            "pooled": pooled,
            "token": token,
        }

    def save(self, directory: str | Path, metadata: dict[str, Any]) -> None:
        root = Path(directory)
        root.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(root / "weights.npz", **self.parameters)
        architecture = {
            "family": "GRU",
            "hidden_size": self.spec.hidden_size,
            "parameter_count": self.parameter_count,
            "input_features": FEATURE_COUNT,
            "class_outputs": len(LABELS),
            "normal_anomaly_gate": "16-unit tanh hidden layer with one sigmoid output",
            "correlation_outputs": len(CORRELATION_STATES),
            "membership_output": 1,
            "behavior_summary_skip": "masked per-feature mean, maximum, and bounded length fraction concatenated to pooled GRU state",
            "training": "random initialization; domain-balanced minibatches; exact head gradients; SPSA encoder updates",
            "pretrained": False,
        }
        (root / "architecture.json").write_text(json.dumps(architecture, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        (root / "metadata.json").write_text(json.dumps(metadata, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    @classmethod
    def load(cls, directory: str | Path) -> tuple["DomainGeneralizedGRU", dict[str, Any]]:
        root = Path(directory)
        architecture = json.loads((root / "architecture.json").read_text(encoding="utf-8"))
        metadata = json.loads((root / "metadata.json").read_text(encoding="utf-8"))
        spec = V41Spec(
            hidden_size=int(architecture["hidden_size"]),
            seed=int(metadata["seed"]),
            epochs=int(metadata.get("epochs_requested", 1)),
            batch_size=int(metadata.get("batch_size", 48)),
        )
        arrays = np.load(root / "weights.npz")
        model = cls(spec, {name: np.asarray(arrays[name], dtype=np.float64) for name in arrays.files})
        if model.parameter_count != int(architecture["parameter_count"]):
            raise ValueError("serialized V4.1 parameter count mismatch")
        return model, metadata


def cross_entropy(probabilities: np.ndarray, labels: np.ndarray, sample_weight: np.ndarray | None = None) -> float:
    losses = -np.log(np.clip(probabilities[np.arange(labels.size), labels], 1e-12, 1.0))
    if sample_weight is None:
        return float(losses.mean())
    weight = np.asarray(sample_weight, dtype=np.float64)
    return float(np.sum(losses * weight) / max(float(weight.sum()), 1e-12))


def combined_loss(
    model: DomainGeneralizedGRU,
    features: np.ndarray,
    mask: np.ndarray,
    labels: np.ndarray,
    correlation: np.ndarray,
    membership: np.ndarray,
) -> float:
    output = model.predict_proba(features, mask)
    valid = mask > 0
    member_probability = np.clip(output["membership_probability"], 1e-8, 1.0 - 1e-8)
    membership_loss = float(
        -np.mean(
            membership[valid] * np.log(member_probability[valid])
            + (1.0 - membership[valid]) * np.log(1.0 - member_probability[valid])
        )
    )
    return (
        cross_entropy(output["class_probabilities"], labels)
        + 0.55 * cross_entropy(output["correlation_probabilities"], correlation)
        + 0.35 * membership_loss
    )


def train_head_step(
    model: DomainGeneralizedGRU,
    features: np.ndarray,
    mask: np.ndarray,
    labels: np.ndarray,
    correlation: np.ndarray,
    membership: np.ndarray,
    learning_rate: float,
    sample_weight: np.ndarray | None = None,
) -> float:
    output = model.predict_proba(features, mask)
    pooled = output["pooled"]
    token = output["token"]
    batch = labels.size
    weight = np.ones(batch) if sample_weight is None else np.asarray(sample_weight, dtype=np.float64)
    weight = weight / max(float(weight.sum()), 1e-12)

    class_delta = output["class_probabilities"].copy()
    class_delta[np.arange(batch), labels] -= 1.0
    class_delta *= weight[:, None]
    correlation_delta = output["correlation_probabilities"].copy()
    correlation_delta[np.arange(batch), correlation] -= 1.0
    correlation_delta *= 0.55 * weight[:, None]
    valid_count = max(float(mask.sum()), 1.0)
    membership_delta = (output["membership_probability"] - membership) * mask * (0.35 / valid_count)
    gradients = {
        "head_W_class": pooled.T @ class_delta,
        "head_b_class": class_delta.sum(axis=0),
        "head_W_correlation": pooled.T @ correlation_delta,
        "head_b_correlation": correlation_delta.sum(axis=0),
        "head_W_membership": np.sum(token * membership_delta[:, :, None], axis=(0, 1))[:, None],
        "head_b_membership": np.asarray([membership_delta.sum()]),
    }
    for name, gradient in gradients.items():
        model.parameters[name] -= learning_rate * np.clip(gradient, -4.0, 4.0)
    return combined_loss(model, features, mask, labels, correlation, membership)


def spsa_encoder_step(
    model: DomainGeneralizedGRU,
    features: np.ndarray,
    mask: np.ndarray,
    labels: np.ndarray,
    correlation: np.ndarray,
    membership: np.ndarray,
    learning_rate: float,
    perturbation: float,
    rng: np.random.Generator,
) -> tuple[float, float]:
    deltas = {
        name: rng.choice(np.asarray([-1.0, 1.0]), size=model.parameters[name].shape)
        for name in model.encoder_names
    }
    for name, delta in deltas.items():
        model.parameters[name] += perturbation * delta
    positive = combined_loss(model, features, mask, labels, correlation, membership)
    for name, delta in deltas.items():
        model.parameters[name] -= 2.0 * perturbation * delta
    negative = combined_loss(model, features, mask, labels, correlation, membership)
    scale = np.clip((positive - negative) / (2.0 * perturbation), -5.0, 5.0)
    for name, delta in deltas.items():
        model.parameters[name] += perturbation * delta
        model.parameters[name] -= learning_rate * scale * delta
    return positive, negative
