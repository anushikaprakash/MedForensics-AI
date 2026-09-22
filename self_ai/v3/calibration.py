"""Transparent validation-only temperature calibration and abstention."""
from __future__ import annotations

from typing import Any
import numpy as np


def softmax(logits: np.ndarray, temperature: float = 1.0) -> np.ndarray:
    values = logits / float(temperature); values -= values.max(axis=1, keepdims=True)
    exp = np.exp(values); return exp / exp.sum(axis=1, keepdims=True)


def nll(probabilities: np.ndarray, y: np.ndarray) -> float:
    return float(np.mean(-np.log(np.clip(probabilities[np.arange(y.size), y], 1e-12, 1.0))))


def ece(probabilities: np.ndarray, y: np.ndarray, bins: int = 15) -> float:
    confidence = probabilities.max(axis=1); correct = probabilities.argmax(axis=1) == y; total = y.size; value = 0.0
    for lower in np.linspace(0, 1, bins, endpoint=False):
        upper = lower + 1 / bins; mask = (confidence >= lower) & (confidence < upper if upper < 1 else confidence <= upper)
        if mask.any(): value += mask.sum() / total * abs(float(correct[mask].mean()) - float(confidence[mask].mean()))
    return float(value)


def fit(logits: np.ndarray, y: np.ndarray) -> dict[str, Any]:
    grid = np.linspace(0.35, 3.0, 531); losses = np.asarray([nll(softmax(logits, t), y) for t in grid])
    temperature = float(grid[int(losses.argmin())]); before = softmax(logits); after = softmax(logits, temperature)
    return {"version": "3.0.0", "method": "scalar temperature scaling", "fitted_on": "VALIDATION only", "temperature": temperature, "nll_before": nll(before, y), "nll_after": nll(after, y), "ece_before": ece(before, y), "ece_after": ece(after, y), "grid": {"minimum": 0.35, "maximum": 3.0, "steps": 531}}


def choose_threshold(probabilities: np.ndarray, y: np.ndarray) -> dict[str, Any]:
    confidence = probabilities.max(axis=1); correct = probabilities.argmax(axis=1) == y; choices = []
    for threshold in np.linspace(0.40, 0.95, 56):
        accepted = confidence >= threshold; coverage = float(accepted.mean()); accuracy = float(correct[accepted].mean()) if accepted.any() else 0.0
        choices.append((threshold, coverage, accuracy))
    eligible = [x for x in choices if x[1] >= 0.80]
    selected = max(eligible or choices, key=lambda x: (x[2], x[1], x[0]))
    return {"version": "3.0.0", "fitted_on": "VALIDATION only", "threshold": float(selected[0]), "validation_coverage": selected[1], "validation_selective_accuracy": selected[2], "semantics": {"at_or_above": "HIGH_CONFIDENCE", "below": "LOW_CONFIDENCE_REVIEW_REQUIRED"}, "not_a_class": True}

