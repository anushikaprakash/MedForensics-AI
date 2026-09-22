"""Softmax-score, calibration-bin, and prediction-margin diagnostics."""

from __future__ import annotations

import numpy as np


def top_scores_and_margins(probabilities) -> tuple[np.ndarray, np.ndarray]:
    values = np.asarray(probabilities, dtype=np.float64)
    ordered = np.sort(values, axis=1)
    return ordered[:, -1], ordered[:, -1] - ordered[:, -2]


def _summary(values: np.ndarray) -> dict:
    if values.size == 0:
        return {"count": 0, "mean": None, "median": None}
    return {"count": int(values.size), "mean": float(values.mean()), "median": float(np.median(values))}


def confidence_bins(top_scores, correct, edges) -> tuple[list[dict], float]:
    scores = np.asarray(top_scores, dtype=np.float64)
    correctness = np.asarray(correct, dtype=bool)
    rows = []
    for index, (left, right) in enumerate(zip(edges, edges[1:])):
        mask = (scores >= left) & (scores <= right if index == len(edges) - 2 else scores < right)
        count = int(mask.sum())
        accuracy = float(correctness[mask].mean()) if count else None
        mean_score = float(scores[mask].mean()) if count else None
        rows.append({
            "bin": f"[{left:.1f}, {right:.1f}{']' if index == len(edges) - 2 else ')'}",
            "lower": float(left),
            "upper": float(right),
            "count": count,
            "correct_count": int(correctness[mask].sum()),
            "incorrect_count": int(count - correctness[mask].sum()),
            "empirical_accuracy": accuracy,
            "mean_softmax_score": mean_score,
            "gap": abs(accuracy - mean_score) if count else None,
        })
    if sum(item["count"] for item in rows) != scores.size:
        raise ValueError("confidence bins did not cover every score")
    ece = float(sum(item["count"] / scores.size * item["gap"] for item in rows if item["count"]))
    return rows, ece


def ranked_samples(sample_ids, y_true, y_pred, probabilities, class_names, count, errors: bool) -> list[dict]:
    sample_ids = np.asarray(sample_ids)
    truth = np.asarray(y_true, dtype=np.int64)
    predicted = np.asarray(y_pred, dtype=np.int64)
    top_scores, margins = top_scores_and_margins(probabilities)
    mask = truth != predicted if errors else truth == predicted
    indices = np.flatnonzero(mask)
    order = sorted(indices, key=lambda i: ((-top_scores[i], str(sample_ids[i])) if errors else (top_scores[i], str(sample_ids[i]))))
    return [
        {
            "sample_id": str(sample_ids[i]),
            "true_class": class_names[int(truth[i])],
            "predicted_class": class_names[int(predicted[i])],
            "top_softmax_score": float(top_scores[i]),
            "true_class_softmax_score": float(probabilities[i, truth[i]]),
            "prediction_margin": float(margins[i]),
        }
        for i in order[:count]
    ]


def analyze_confidence(sample_ids, y_true, y_pred, probabilities, class_names, config) -> dict:
    truth = np.asarray(y_true, dtype=np.int64)
    predicted = np.asarray(y_pred, dtype=np.int64)
    correct = truth == predicted
    top_scores, margins = top_scores_and_margins(probabilities)
    bins, ece = confidence_bins(top_scores, correct, config["confidence_bin_edges"])
    class_rows = []
    for class_id, name in enumerate(class_names):
        mask = truth == class_id
        correct_mask = mask & correct
        error_mask = mask & ~correct
        class_rows.append({
            "class_id": class_id,
            "class_name": name,
            "sample_count": int(mask.sum()),
            "mean_true_class_probability": float(probabilities[mask, class_id].mean()),
            "mean_top_score": float(top_scores[mask].mean()),
            "mean_prediction_margin": float(margins[mask].mean()),
            "mean_top_score_when_correct": float(top_scores[correct_mask].mean()) if correct_mask.any() else None,
            "mean_top_score_when_incorrect": float(top_scores[error_mask].mean()) if error_mask.any() else None,
        })
    return {
        "softmax_interpretation": "Top softmax scores are model scores, not automatically calibrated probabilities.",
        "correct_top_scores": _summary(top_scores[correct]),
        "incorrect_top_scores": _summary(top_scores[~correct]),
        "overall_min_top_score": float(top_scores.min()),
        "overall_max_top_score": float(top_scores.max()),
        "correct_margins": _summary(margins[correct]),
        "incorrect_margins": _summary(margins[~correct]),
        "low_margin_threshold": float(config["low_margin_threshold"]),
        "low_margin_count": int(np.sum(margins < config["low_margin_threshold"])),
        "low_margin_frequency": float(np.mean(margins < config["low_margin_threshold"])),
        "calibration_bins": bins,
        "expected_calibration_error": ece,
        "class_confidence": class_rows,
        "high_confidence_errors": ranked_samples(
            sample_ids, truth, predicted, probabilities, class_names,
            config["high_confidence_error_count"], True,
        ),
        "low_confidence_correct": ranked_samples(
            sample_ids, truth, predicted, probabilities, class_names,
            config["low_confidence_correct_count"], False,
        ),
    }
