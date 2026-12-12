"""Dependency-free sequence classification and correlation metrics."""

from __future__ import annotations

from typing import Any

import numpy as np


def _safe_div(numerator: float, denominator: float) -> float:
    return float(numerator / denominator) if denominator else 0.0


def confusion_matrix(y_true: np.ndarray, y_pred: np.ndarray, classes: int) -> np.ndarray:
    matrix = np.zeros((classes, classes), dtype=np.int64)
    for truth, predicted in zip(np.asarray(y_true, dtype=int), np.asarray(y_pred, dtype=int), strict=True):
        matrix[truth, predicted] += 1
    return matrix


def classification_metrics(y_true: np.ndarray, y_pred: np.ndarray, names: tuple[str, ...]) -> dict[str, Any]:
    matrix = confusion_matrix(y_true, y_pred, len(names))
    per_class = []
    for index, name in enumerate(names):
        tp = int(matrix[index, index])
        support = int(matrix[index].sum())
        predicted = int(matrix[:, index].sum())
        precision = _safe_div(tp, predicted)
        recall = _safe_div(tp, support)
        f1 = _safe_div(2 * precision * recall, precision + recall)
        per_class.append(
            {
                "class_id": index,
                "class_name": name,
                "precision": precision,
                "recall": recall,
                "f1": f1,
                "support": support,
            }
        )
    total = int(matrix.sum())
    recalls = [item["recall"] for item in per_class]
    result = {
        "accuracy": _safe_div(float(np.trace(matrix)), total),
        "macro_precision": float(np.mean([item["precision"] for item in per_class])),
        "macro_recall": float(np.mean(recalls)),
        "macro_f1": float(np.mean([item["f1"] for item in per_class])),
        "balanced_accuracy": float(np.mean(recalls)),
        "weighted_f1": _safe_div(sum(item["f1"] * item["support"] for item in per_class), total),
        "per_class": per_class,
        "confusion_matrix": matrix.tolist(),
        "confusion_matrix_convention": "rows=true labels; columns=predicted labels",
    }
    normal_support = int(matrix[0].sum())
    result["normal_recall"] = per_class[0]["recall"]
    # The project protocol uses "NORMAL FPR" for the fraction of true NORMAL
    # sequences assigned to an anomaly class (i.e. 1 - NORMAL recall).
    result["normal_false_positive_rate"] = _safe_div(normal_support - int(matrix[0, 0]), normal_support)
    result["anomaly_macro_recall"] = float(np.mean(recalls[1:]))
    return result


def binary_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float]:
    truth = np.asarray(y_true, dtype=bool)
    predicted = np.asarray(y_pred, dtype=bool)
    tp = int(np.sum(truth & predicted))
    fp = int(np.sum(~truth & predicted))
    fn = int(np.sum(truth & ~predicted))
    tn = int(np.sum(~truth & ~predicted))
    precision = _safe_div(tp, tp + fp)
    recall = _safe_div(tp, tp + fn)
    return {
        "precision": precision,
        "recall": recall,
        "f1": _safe_div(2 * precision * recall, precision + recall),
        "false_merge_rate": _safe_div(fp, fp + tn),
        "false_split_rate": _safe_div(fn, fn + tp),
    }


def membership_f1(y_true: np.ndarray, y_probability: np.ndarray, mask: np.ndarray, threshold: float = 0.5) -> float:
    valid = np.asarray(mask, dtype=bool)
    metrics = binary_metrics(np.asarray(y_true)[valid] > 0.5, np.asarray(y_probability)[valid] >= threshold)
    return metrics["f1"]
