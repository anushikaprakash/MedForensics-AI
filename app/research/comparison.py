"""Small, zero-safe comparison primitives used by all benchmark metrics."""


def safe_divide(numerator: float, denominator: float) -> float | None:
    return numerator / denominator if denominator else None


def classification_counts(expected, actual):
    expected_set, actual_set = set(expected), set(actual)
    return {
        "tp": len(expected_set & actual_set),
        "fp": len(actual_set - expected_set),
        "fn": len(expected_set - actual_set),
    }


def precision_recall_f1(tp: int, fp: int, fn: int):
    precision = safe_divide(tp, tp + fp)
    recall = safe_divide(tp, tp + fn)
    f1 = None
    if precision is not None and recall is not None and precision + recall:
        f1 = 2 * precision * recall / (precision + recall)
    return {"precision": precision, "recall": recall, "f1": f1}


def normalize_timestamp(value):
    if value is None:
        return None
    if hasattr(value, "isoformat"):
        result = value.isoformat().replace("+00:00", "Z")
        # SQLite persists the parser's UTC timestamps without an offset. The
        # parser source value and ground truth remain UTC, so compare them as UTC.
        return result + "Z" if getattr(value, "tzinfo", None) is None else result
    return str(value).replace("+00:00", "Z")
