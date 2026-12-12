"""Small from-scratch NumPy temporal candidates for MFAI-Core v4.

The recurrent, convolutional, and attention encoders are real architecture-
specific computations. All parameters start from seeded random initialization.
Output heads are optimized with exact analytic gradients; encoder parameters are
updated with simultaneous perturbation stochastic approximation (SPSA), a
local derivative-free optimizer. No pretrained model or external AI is used.
"""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
from typing import Any

import numpy as np

from .contracts import CORRELATION_STATES, FEATURE_COUNT, LABELS


def _sigmoid(value: np.ndarray) -> np.ndarray:
    clipped = np.clip(value, -30.0, 30.0)
    return 1.0 / (1.0 + np.exp(-clipped))


def _softmax(value: np.ndarray, axis: int = -1) -> np.ndarray:
    shifted = value - np.max(value, axis=axis, keepdims=True)
    exponential = np.exp(np.clip(shifted, -60.0, 60.0))
    return exponential / np.sum(exponential, axis=axis, keepdims=True)


@dataclass(frozen=True)
class CandidateSpec:
    family: str
    hidden_size: int
    seed: int
    epochs: int = 28
    batch_size: int = 64
    head_learning_rate: float = 0.16
    encoder_learning_rate: float = 0.002
    perturbation: float = 0.015


CANDIDATES = (
    CandidateSpec("LSTM", 12, 441001),
    CandidateSpec("GRU", 12, 441002),
    CandidateSpec("TCN", 12, 441003),
    CandidateSpec("TRANSFORMER_ENCODER", 12, 441004),
)


class SequenceCandidate:
    """Architecture-specific sequence encoder with three supervised heads."""

    def __init__(self, spec: CandidateSpec, parameters: dict[str, np.ndarray] | None = None):
        self.spec = spec
        self.rng = np.random.default_rng(spec.seed)
        self.parameters = parameters or self._initialise()

    @property
    def family(self) -> str:
        return self.spec.family

    @property
    def hidden_size(self) -> int:
        return self.spec.hidden_size

    @property
    def encoder_names(self) -> tuple[str, ...]:
        return tuple(name for name in self.parameters if not name.startswith("head_"))

    @property
    def head_names(self) -> tuple[str, ...]:
        return tuple(name for name in self.parameters if name.startswith("head_"))

    @property
    def parameter_count(self) -> int:
        return int(sum(value.size for value in self.parameters.values()))

    def _normal(self, shape: tuple[int, ...], fan_in: int) -> np.ndarray:
        return self.rng.normal(0.0, np.sqrt(1.0 / max(1, fan_in)), shape).astype(np.float64)

    def _initialise(self) -> dict[str, np.ndarray]:
        hidden = self.spec.hidden_size
        params: dict[str, np.ndarray]
        if self.family == "LSTM":
            params = {
                "enc_Wx": self._normal((FEATURE_COUNT, 4 * hidden), FEATURE_COUNT),
                "enc_Wh": self._normal((hidden, 4 * hidden), hidden),
                "enc_b": np.zeros(4 * hidden),
            }
        elif self.family == "GRU":
            params = {
                "enc_Wx": self._normal((FEATURE_COUNT, 3 * hidden), FEATURE_COUNT),
                "enc_Wh": self._normal((hidden, 3 * hidden), hidden),
                "enc_b": np.zeros(3 * hidden),
            }
        elif self.family == "TCN":
            params = {
                "enc_K1": self._normal((3, FEATURE_COUNT, hidden), FEATURE_COUNT * 3),
                "enc_b1": np.zeros(hidden),
                "enc_K2": self._normal((3, hidden, hidden), hidden * 3),
                "enc_b2": np.zeros(hidden),
            }
        elif self.family == "TRANSFORMER_ENCODER":
            params = {
                "enc_Win": self._normal((FEATURE_COUNT, hidden), FEATURE_COUNT),
                "enc_bin": np.zeros(hidden),
                "enc_Wq": self._normal((hidden, hidden), hidden),
                "enc_Wk": self._normal((hidden, hidden), hidden),
                "enc_Wv": self._normal((hidden, hidden), hidden),
                "enc_Wo": self._normal((hidden, hidden), hidden),
                "enc_W1": self._normal((hidden, 2 * hidden), hidden),
                "enc_b1": np.zeros(2 * hidden),
                "enc_W2": self._normal((2 * hidden, hidden), 2 * hidden),
                "enc_b2": np.zeros(hidden),
            }
        else:
            raise ValueError(f"unsupported temporal family: {self.family}")
        params.update(
            {
                "head_W_class": self._normal((hidden, len(LABELS)), hidden),
                "head_b_class": np.zeros(len(LABELS)),
                "head_W_correlation": self._normal((hidden, len(CORRELATION_STATES)), hidden),
                "head_b_correlation": np.zeros(len(CORRELATION_STATES)),
                "head_W_membership": self._normal((hidden, 1), hidden),
                "head_b_membership": np.zeros(1),
            }
        )
        return params

    def encode(self, features: np.ndarray, mask: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        values = np.asarray(features, dtype=np.float64)
        active = np.asarray(mask, dtype=np.float64)
        if values.ndim != 3 or values.shape[:2] != active.shape or values.shape[2] != FEATURE_COUNT:
            raise ValueError("v4 candidate requires [batch, time, 53] features and [batch, time] mask")
        if not np.isfinite(values).all() or not np.isfinite(active).all():
            raise ValueError("v4 sequence input must be finite")
        if self.family == "LSTM":
            token = self._encode_lstm(values, active)
        elif self.family == "GRU":
            token = self._encode_gru(values, active)
        elif self.family == "TCN":
            token = self._encode_tcn(values, active)
        else:
            token = self._encode_transformer(values, active)
        denominator = np.maximum(active.sum(axis=1, keepdims=True), 1.0)
        pooled = np.sum(token * active[:, :, None], axis=1) / denominator
        return pooled, token

    def _encode_lstm(self, values: np.ndarray, mask: np.ndarray) -> np.ndarray:
        batch, steps, _ = values.shape
        hidden = self.hidden_size
        h = np.zeros((batch, hidden))
        c = np.zeros_like(h)
        output = np.zeros((batch, steps, hidden))
        for step in range(steps):
            gates = values[:, step] @ self.parameters["enc_Wx"] + h @ self.parameters["enc_Wh"] + self.parameters["enc_b"]
            i, f, candidate, o = np.split(gates, 4, axis=1)
            new_c = _sigmoid(f) * c + _sigmoid(i) * np.tanh(candidate)
            new_h = _sigmoid(o) * np.tanh(new_c)
            present = mask[:, step:step + 1]
            c = present * new_c + (1.0 - present) * c
            h = present * new_h + (1.0 - present) * h
            output[:, step] = h * present
        return output

    def _encode_gru(self, values: np.ndarray, mask: np.ndarray) -> np.ndarray:
        batch, steps, _ = values.shape
        hidden = self.hidden_size
        h = np.zeros((batch, hidden))
        output = np.zeros((batch, steps, hidden))
        wx_z, wx_r, wx_n = np.split(self.parameters["enc_Wx"], 3, axis=1)
        wh_z, wh_r, wh_n = np.split(self.parameters["enc_Wh"], 3, axis=1)
        b_z, b_r, b_n = np.split(self.parameters["enc_b"], 3)
        for step in range(steps):
            x = values[:, step]
            z = _sigmoid(x @ wx_z + h @ wh_z + b_z)
            r = _sigmoid(x @ wx_r + h @ wh_r + b_r)
            n = np.tanh(x @ wx_n + (r * h) @ wh_n + b_n)
            new_h = (1.0 - z) * n + z * h
            present = mask[:, step:step + 1]
            h = present * new_h + (1.0 - present) * h
            output[:, step] = h * present
        return output

    @staticmethod
    def _causal_convolution(values: np.ndarray, kernel: np.ndarray, bias: np.ndarray) -> np.ndarray:
        batch, steps, _ = values.shape
        width = kernel.shape[0]
        output = np.zeros((batch, steps, kernel.shape[2]))
        for step in range(steps):
            total = np.broadcast_to(bias, (batch, bias.size)).copy()
            for offset in range(width):
                source = step - offset
                if source >= 0:
                    total += values[:, source] @ kernel[offset]
            output[:, step] = total
        return output

    def _encode_tcn(self, values: np.ndarray, mask: np.ndarray) -> np.ndarray:
        first = np.maximum(self._causal_convolution(values, self.parameters["enc_K1"], self.parameters["enc_b1"]), 0.0)
        second = self._causal_convolution(first, self.parameters["enc_K2"], self.parameters["enc_b2"])
        return np.tanh(second + 0.25 * first) * mask[:, :, None]

    def _encode_transformer(self, values: np.ndarray, mask: np.ndarray) -> np.ndarray:
        hidden = self.hidden_size
        projected = values @ self.parameters["enc_Win"] + self.parameters["enc_bin"]
        positions = np.arange(values.shape[1], dtype=np.float64)[:, None]
        frequencies = np.exp(-np.arange(0, hidden, 2) * (np.log(10000.0) / hidden))
        encoding = np.zeros((values.shape[1], hidden))
        encoding[:, 0::2] = np.sin(positions * frequencies)
        encoding[:, 1::2] = np.cos(positions * frequencies[: encoding[:, 1::2].shape[1]])
        state = np.tanh(projected + encoding[None, :, :])
        query = state @ self.parameters["enc_Wq"]
        key = state @ self.parameters["enc_Wk"]
        value = state @ self.parameters["enc_Wv"]
        score = query @ np.swapaxes(key, 1, 2) / np.sqrt(hidden)
        score = np.where(mask[:, None, :] > 0, score, -1e9)
        attention = _softmax(score, axis=2)
        attended = (attention @ value) @ self.parameters["enc_Wo"]
        residual = np.tanh(state + attended)
        feed_forward = np.maximum(residual @ self.parameters["enc_W1"] + self.parameters["enc_b1"], 0.0)
        return np.tanh(residual + feed_forward @ self.parameters["enc_W2"] + self.parameters["enc_b2"]) * mask[:, :, None]

    def predict_proba(self, features: np.ndarray, mask: np.ndarray) -> dict[str, np.ndarray]:
        pooled, token = self.encode(features, mask)
        class_probabilities = _softmax(pooled @ self.parameters["head_W_class"] + self.parameters["head_b_class"])
        correlation_probabilities = _softmax(
            pooled @ self.parameters["head_W_correlation"] + self.parameters["head_b_correlation"]
        )
        membership_probability = _sigmoid(
            token @ self.parameters["head_W_membership"] + self.parameters["head_b_membership"]
        )[:, :, 0]
        return {
            "class_probabilities": class_probabilities,
            "correlation_probabilities": correlation_probabilities,
            "membership_probability": membership_probability,
            "pooled": pooled,
            "token": token,
        }

    def save(self, directory: str | Path, metadata: dict[str, Any]) -> None:
        root = Path(directory)
        root.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(root / "weights.npz", **self.parameters)
        architecture = {
            "family": self.family,
            "hidden_size": self.hidden_size,
            "parameter_count": self.parameter_count,
            "input_features": FEATURE_COUNT,
            "class_outputs": len(LABELS),
            "correlation_outputs": len(CORRELATION_STATES),
            "membership_output": 1,
            "training": "random initialization; exact supervised head gradients; SPSA encoder updates",
            "pretrained": False,
        }
        (root / "architecture.json").write_text(json.dumps(architecture, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        (root / "metadata.json").write_text(json.dumps(metadata, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    @classmethod
    def load(cls, directory: str | Path) -> tuple["SequenceCandidate", dict[str, Any]]:
        root = Path(directory)
        architecture = json.loads((root / "architecture.json").read_text(encoding="utf-8"))
        metadata = json.loads((root / "metadata.json").read_text(encoding="utf-8"))
        arrays = np.load(root / "weights.npz")
        spec = CandidateSpec(
            architecture["family"],
            int(architecture["hidden_size"]),
            int(metadata["seed"]),
            epochs=int(metadata.get("epochs_requested", 1)),
        )
        model = cls(spec, {name: np.asarray(arrays[name], dtype=np.float64) for name in arrays.files})
        if model.parameter_count != int(architecture["parameter_count"]):
            raise ValueError("serialized v4 parameter count mismatch")
        return model, metadata


def cross_entropy(probabilities: np.ndarray, labels: np.ndarray) -> float:
    return float(-np.log(np.clip(probabilities[np.arange(labels.size), labels], 1e-12, 1.0)).mean())


def combined_loss(
    model: SequenceCandidate,
    features: np.ndarray,
    mask: np.ndarray,
    labels: np.ndarray,
    correlation: np.ndarray,
    membership: np.ndarray,
) -> float:
    output = model.predict_proba(features, mask)
    class_loss = cross_entropy(output["class_probabilities"], labels)
    correlation_loss = cross_entropy(output["correlation_probabilities"], correlation)
    probability = np.clip(output["membership_probability"], 1e-8, 1.0 - 1e-8)
    valid = mask > 0
    membership_loss = float(
        -np.mean(membership[valid] * np.log(probability[valid]) + (1.0 - membership[valid]) * np.log(1.0 - probability[valid]))
    )
    return class_loss + 0.55 * correlation_loss + 0.35 * membership_loss


def train_head_step(
    model: SequenceCandidate,
    features: np.ndarray,
    mask: np.ndarray,
    labels: np.ndarray,
    correlation: np.ndarray,
    membership: np.ndarray,
    learning_rate: float,
) -> float:
    output = model.predict_proba(features, mask)
    pooled = output["pooled"]
    token = output["token"]
    batch = labels.size

    class_delta = output["class_probabilities"].copy()
    class_delta[np.arange(batch), labels] -= 1.0
    class_delta /= batch
    correlation_delta = output["correlation_probabilities"].copy()
    correlation_delta[np.arange(batch), correlation] -= 1.0
    correlation_delta *= 0.55 / batch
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
    model: SequenceCandidate,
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
