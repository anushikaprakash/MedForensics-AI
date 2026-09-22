"""Class-specific, confusion, and error-taxonomy analysis."""

from __future__ import annotations

from collections import Counter

import numpy as np

from self_ai.src.baselines.metrics import classification_metrics


def enriched_class_metrics(y_true, y_pred, class_names) -> dict:
    metrics = classification_metrics(y_true, y_pred, class_names)
    matrix = np.asarray(metrics["confusion_matrix"], dtype=np.int64)
    total = int(matrix.sum())
    rows = []
    for item in metrics["per_class"]:
        class_id = item["class_id"]
        tp = int(matrix[class_id, class_id])
        fp = int(matrix[:, class_id].sum() - tp)
        fn = int(matrix[class_id].sum() - tp)
        rows.append({
            **item,
            "correct_predictions": tp,
            "incorrect_predictions": fn,
            "true_positives": tp,
            "false_positives": fp,
            "false_negatives": fn,
            "true_negatives": total - tp - fp - fn,
        })
    metrics["per_class"] = rows
    for metric in ("precision", "recall", "f1"):
        values = [item[metric] for item in rows]
        high = max(values)
        low = min(values)
        metrics[f"strongest_{metric}_classes"] = [item["class_name"] for item in rows if item[metric] == high]
        metrics[f"weakest_{metric}_classes"] = [item["class_name"] for item in rows if item[metric] == low]
    return metrics


def confusion_pairs(y_true, y_pred, class_names) -> list[dict]:
    truth = np.asarray(y_true, dtype=np.int64)
    predicted = np.asarray(y_pred, dtype=np.int64)
    supports = np.bincount(truth, minlength=len(class_names))
    counts = Counter((int(t), int(p)) for t, p in zip(truth, predicted, strict=True) if t != p)
    return [
        {
            "true_class_id": true_id,
            "true_class": class_names[true_id],
            "predicted_class_id": predicted_id,
            "predicted_class": class_names[predicted_id],
            "count": count,
            "percentage_of_true_class": float(100.0 * count / supports[true_id]),
        }
        for (true_id, predicted_id), count in sorted(
            counts.items(), key=lambda item: (-item[1], item[0][0], item[0][1])
        )
    ]


def false_negative_analysis(y_true, y_pred, class_names) -> list[dict]:
    truth = np.asarray(y_true, dtype=np.int64)
    predicted = np.asarray(y_pred, dtype=np.int64)
    rows = []
    for class_id in range(1, len(class_names)):
        mask = (truth == class_id) & (predicted != class_id)
        destinations = Counter(int(value) for value in predicted[mask])
        top = min((key for key, value in destinations.items() if value == max(destinations.values())), default=None)
        support = int(np.sum(truth == class_id))
        rows.append({
            "class_id": class_id,
            "class_name": class_names[class_id],
            "false_negative_count": int(mask.sum()),
            "false_negative_rate": float(mask.sum() / support) if support else 0.0,
            "most_common_wrong_class": class_names[top] if top is not None else None,
            "predicted_normal_count": int(np.sum(mask & (predicted == 0))),
        })
    return rows


def false_positive_analysis(y_true, y_pred, class_names) -> dict:
    truth = np.asarray(y_true, dtype=np.int64)
    predicted = np.asarray(y_pred, dtype=np.int64)
    normal = truth == 0
    rows = []
    for class_id in range(1, len(class_names)):
        count = int(np.sum(normal & (predicted == class_id)))
        rows.append({
            "predicted_class_id": class_id,
            "predicted_class": class_names[class_id],
            "count": count,
            "percentage_of_normal": float(100.0 * count / normal.sum()) if normal.any() else 0.0,
        })
    top_count = max((item["count"] for item in rows), default=0)
    top = next((item["predicted_class"] for item in rows if item["count"] == top_count and top_count), None)
    total = int(sum(item["count"] for item in rows))
    return {
        "normal_sample_count": int(normal.sum()),
        "normal_to_suspicious_count": total,
        "false_positive_rate_among_normal": float(total / normal.sum()) if normal.any() else 0.0,
        "most_frequent_suspicious_false_alarm": top,
        "per_suspicious_class": rows,
    }


def error_taxonomy(y_true, y_pred) -> dict:
    truth = np.asarray(y_true, dtype=np.int64)
    predicted = np.asarray(y_pred, dtype=np.int64)
    errors = truth != predicted
    categories = {
        "normal_to_suspicious": int(np.sum(errors & (truth == 0) & (predicted != 0))),
        "suspicious_to_normal": int(np.sum(errors & (truth != 0) & (predicted == 0))),
        "suspicious_to_wrong_suspicious": int(np.sum(errors & (truth != 0) & (predicted != 0))),
    }
    total = int(errors.sum())
    if sum(categories.values()) != total:
        raise RuntimeError("error taxonomy does not partition all errors")
    return {
        "total_validation_errors": total,
        "overall_error_rate": float(total / truth.size),
        **categories,
    }
