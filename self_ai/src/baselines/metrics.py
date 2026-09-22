"""Classification metrics implemented directly with NumPy."""

import numpy as np


def _labels(y, num_classes, name):
    values = np.asarray(y, dtype=np.int64)
    if values.ndim != 1:
        raise ValueError(f"{name} must be one-dimensional")
    if values.size and (values.min() < 0 or values.max() >= num_classes):
        raise ValueError(f"{name} contains an invalid class ID")
    return values


def confusion_matrix(y_true, y_pred, num_classes):
    """Return rows=true labels and columns=predicted labels."""
    truth = _labels(y_true, num_classes, "y_true")
    predicted = _labels(y_pred, num_classes, "y_pred")
    if truth.shape != predicted.shape:
        raise ValueError("true and predicted labels must have identical shape")
    matrix = np.zeros((num_classes, num_classes), dtype=np.int64)
    np.add.at(matrix, (truth, predicted), 1)
    return matrix


def _safe_ratio(numerator, denominator):
    return float(numerator / denominator) if denominator else 0.0


def classification_metrics(y_true, y_pred, class_names):
    """Calculate deterministic multiclass and one-vs-rest measurements."""
    names = list(class_names)
    matrix = confusion_matrix(y_true, y_pred, len(names))
    total = int(matrix.sum())
    per_class = []
    zero_divisions = []
    for class_id, class_name in enumerate(names):
        tp = int(matrix[class_id, class_id])
        fp = int(matrix[:, class_id].sum() - tp)
        fn = int(matrix[class_id, :].sum() - tp)
        tn = total - tp - fp - fn
        precision_denominator = tp + fp
        recall_denominator = tp + fn
        fpr_denominator = fp + tn
        precision = _safe_ratio(tp, precision_denominator)
        recall = _safe_ratio(tp, recall_denominator)
        f1 = _safe_ratio(2 * precision * recall, precision + recall)
        fpr = _safe_ratio(fp, fpr_denominator)
        fnr = _safe_ratio(fn, recall_denominator)
        for metric_name, denominator in (
            ("precision", precision_denominator),
            ("recall", recall_denominator),
            ("f1", precision + recall),
            ("false_positive_rate", fpr_denominator),
            ("false_negative_rate", recall_denominator),
        ):
            if denominator == 0:
                zero_divisions.append({"class_id": class_id, "metric": metric_name})
        per_class.append({
            "class_id": class_id,
            "class_name": class_name,
            "precision": precision,
            "recall": recall,
            "f1": f1,
            "support": int(matrix[class_id, :].sum()),
            "false_positive_rate": fpr,
            "false_negative_rate": fnr,
        })
    supports = np.asarray([item["support"] for item in per_class], dtype=np.float64)
    f1_values = np.asarray([item["f1"] for item in per_class], dtype=np.float64)
    return {
        "accuracy": _safe_ratio(int(np.trace(matrix)), total),
        "macro_precision": float(np.mean([item["precision"] for item in per_class])),
        "macro_recall": float(np.mean([item["recall"] for item in per_class])),
        "macro_f1": float(f1_values.mean()),
        "weighted_f1": _safe_ratio(float(np.dot(f1_values, supports)), float(supports.sum())),
        "confusion_matrix_convention": "rows=true labels; columns=predicted labels",
        "confusion_matrix": matrix.tolist(),
        "per_class": per_class,
        "zero_division_policy": "return 0.0 and record the affected class/metric",
        "zero_divisions": zero_divisions,
    }

