"""Deterministic from-scratch NumPy candidate training for MFAI-Core v3."""
from __future__ import annotations

from dataclasses import asdict, dataclass
import json
from pathlib import Path
from typing import Any

import numpy as np

from self_ai.src.baselines.metrics import classification_metrics
from self_ai.v3.feature_contract import FEATURE_ORDER, LABELS


@dataclass(frozen=True)
class Candidate:
    candidate_id: str
    hidden: tuple[int, ...]
    weighted: bool
    seed: int
    learning_rate: float = 0.03
    batch_size: int = 256
    max_epochs: int = 80
    patience: int = 12
    minimum_delta: float = 1e-5


CANDIDATES = (
    Candidate("A24_UNWEIGHTED", (24, 12), False, 350101),
    Candidate("A24_WEIGHTED", (24, 12), True, 350101),
    Candidate("B32_UNWEIGHTED", (32, 16), False, 350102),
    Candidate("B32_WEIGHTED", (32, 16), True, 350102),
    Candidate("C32_WEIGHTED", (32, 16, 8), True, 350103),
    Candidate("D48_WEIGHTED", (48, 24, 12), True, 350104),
)


def class_weights(y: np.ndarray) -> np.ndarray:
    counts = np.bincount(y, minlength=len(LABELS)).astype(np.float64)
    if np.any(counts == 0):
        raise ValueError("every class requires TRAIN support")
    return y.size / (len(LABELS) * counts)


def initialise(widths: tuple[int, ...], seed: int) -> list[tuple[np.ndarray, np.ndarray]]:
    rng = np.random.default_rng(seed)
    return [(rng.normal(0, np.sqrt(2 / a), (a, b)), np.zeros(b)) for a, b in zip(widths[:-1], widths[1:])]


def forward(X: np.ndarray, params: list[tuple[np.ndarray, np.ndarray]]) -> tuple[np.ndarray, np.ndarray, list[np.ndarray], list[np.ndarray]]:
    activations = [X]; pre: list[np.ndarray] = []
    for W, b in params[:-1]:
        z = activations[-1] @ W + b; pre.append(z); activations.append(np.maximum(z, 0.0))
    logits = activations[-1] @ params[-1][0] + params[-1][1]; pre.append(logits)
    shifted = logits - logits.max(axis=1, keepdims=True); exp = np.exp(shifted); probabilities = exp / exp.sum(axis=1, keepdims=True)
    return probabilities, logits, activations, pre


def loss(probabilities: np.ndarray, y: np.ndarray, weights: np.ndarray | None = None) -> float:
    values = -np.log(np.clip(probabilities[np.arange(y.size), y], 1e-12, 1.0))
    return float(values.mean() if weights is None else np.sum(values * weights[y]) / np.sum(weights[y]))


def step(X: np.ndarray, y: np.ndarray, params: list[tuple[np.ndarray, np.ndarray]], lr: float, weights: np.ndarray | None) -> None:
    probabilities, _, activations, pre = forward(X, params)
    grad = probabilities.copy(); grad[np.arange(y.size), y] -= 1
    if weights is None: grad /= y.size
    else:
        sample = weights[y]; grad *= sample[:, None] / sample.sum()
    for index in range(len(params) - 1, -1, -1):
        W, b = params[index]; dW = activations[index].T @ grad; db = grad.sum(axis=0)
        if index: grad = (grad @ W.T) * (pre[index - 1] > 0)
        params[index] = (W - lr * dW, b - lr * db)


def parameter_count(hidden: tuple[int, ...]) -> int:
    widths = (len(FEATURE_ORDER), *hidden, len(LABELS))
    return sum(a * b + b for a, b in zip(widths[:-1], widths[1:]))


def metrics(y: np.ndarray, probabilities: np.ndarray) -> dict[str, Any]:
    result = classification_metrics(y, probabilities.argmax(axis=1), LABELS)
    matrix = np.asarray(result["confusion_matrix"]); support = int(matrix[0].sum()); false = support - int(matrix[0, 0])
    result["normal_false_positive_rate"] = false / support if support else 0.0
    result["minority_mean_recall"] = float(np.mean([result["per_class"][i]["recall"] for i in range(1, 7)]))
    return result


def train(candidate: Candidate, X_train: np.ndarray, y_train: np.ndarray, X_validation: np.ndarray, y_validation: np.ndarray) -> dict[str, Any]:
    widths = (len(FEATURE_ORDER), *candidate.hidden, len(LABELS)); params = initialise(widths, candidate.seed)
    weights = class_weights(y_train) if candidate.weighted else None; rng = np.random.default_rng(candidate.seed + 1000)
    best_loss = float("inf"); best_epoch = 0; best = None; stale = 0; history = []
    for epoch in range(1, candidate.max_epochs + 1):
        order = rng.permutation(y_train.size)
        for start in range(0, y_train.size, candidate.batch_size):
            take = order[start:start + candidate.batch_size]; step(X_train[take], y_train[take], params, candidate.learning_rate, weights)
        train_p, _, _, _ = forward(X_train, params); validation_p, _, _, _ = forward(X_validation, params)
        train_loss = loss(train_p, y_train, weights); validation_loss = loss(validation_p, y_validation, weights)
        score = metrics(y_validation, validation_p)
        history.append({"epoch": epoch, "training_loss": train_loss, "validation_loss": validation_loss, "validation_macro_f1": score["macro_f1"]})
        if not np.isfinite(train_loss + validation_loss): raise FloatingPointError("non-finite training state")
        if validation_loss < best_loss - candidate.minimum_delta:
            best_loss = validation_loss; best_epoch = epoch; stale = 0; best = [(W.copy(), b.copy()) for W, b in params]
        else: stale += 1
        if stale >= candidate.patience: break
    if best is None: raise RuntimeError("no valid checkpoint")
    val_p, val_logits, _, _ = forward(X_validation, best); score = metrics(y_validation, val_p); score["validation_loss"] = loss(val_p, y_validation)
    return {"candidate": candidate, "parameters": best, "history": history, "metrics": score, "best_epoch": best_epoch, "epochs": len(history), "validation_probabilities": val_p, "validation_logits": val_logits, "class_weights": None if weights is None else weights.tolist()}


def select(results: list[dict[str, Any]]) -> dict[str, Any]:
    def key(result: dict[str, Any]) -> tuple:
        m = result["metrics"]
        return (m["macro_f1"], m["minority_mean_recall"], -m["normal_false_positive_rate"], m["weighted_f1"], -m["validation_loss"], -parameter_count(result["candidate"].hidden))
    viable = [x for x in results if all(x["metrics"]["per_class"][i]["recall"] > 0 for i in range(1, 7))]
    return max(viable or results, key=key)


def save_candidate(root: Path, result: dict[str, Any], robustness_metrics: dict[str, Any]) -> None:
    root.mkdir(parents=True, exist_ok=True); candidate: Candidate = result["candidate"]
    weights = {f"W{i}": W.tolist() for i, (W, _) in enumerate(result["parameters"])} | {f"b{i}": b.tolist() for i, (_, b) in enumerate(result["parameters"])}
    values = {
        "weights.json": weights,
        "architecture.json": {"architecture": [len(FEATURE_ORDER), *candidate.hidden, len(LABELS)], "activation": "ReLU hidden / softmax output", "parameter_count": parameter_count(candidate.hidden)},
        "training_config.json": asdict(candidate), "training_history.json": result["history"],
        "validation_metrics.json": result["metrics"], "robustness_metrics.json": robustness_metrics,
        "class_weights.json": {"derived_from": "TRAIN only", "weights": result["class_weights"]},
    }
    for name, value in values.items():
        (root / name).write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def load_weights(path: Path) -> list[tuple[np.ndarray, np.ndarray]]:
    architecture = json.loads((path / "architecture.json").read_text(encoding="utf-8"))["architecture"]
    data = json.loads((path / "weights.json").read_text(encoding="utf-8"))
    result = [(np.asarray(data[f"W{i}"], dtype=np.float64), np.asarray(data[f"b{i}"], dtype=np.float64)) for i in range(len(architecture) - 1)]
    if any(W.shape != (architecture[i], architecture[i + 1]) or b.shape != (architecture[i + 1],) for i, (W, b) in enumerate(result)):
        raise ValueError("serialized v3 dimensions do not match architecture")
    return result
