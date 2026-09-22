"""Synthetic provenance, hard-negative, feature, subgroup, and sample analysis."""

from __future__ import annotations

from collections import Counter
import json
from pathlib import Path

import numpy as np

from self_ai.src.baselines.metrics import classification_metrics


def load_validation_records(path, expected_sample_ids) -> list[dict]:
    records = [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line]
    by_id = {record["sample_id"]: record for record in records}
    if len(by_id) != len(records):
        raise ValueError("validation provenance contains duplicate sample IDs")
    try:
        aligned = [by_id[str(sample_id)] for sample_id in expected_sample_ids]
    except KeyError as exc:
        raise ValueError("validation provenance is not aligned to the processed matrix") from exc
    for record in aligned:
        if record.get("split") != "validation" or record.get("provenance", {}).get("synthetic") is not True:
            raise ValueError("validation provenance contract is invalid")
    return aligned


def hard_negative_analysis(records, y_pred, class_names, role="hard_negative") -> dict:
    predicted = np.asarray(y_pred, dtype=np.int64)
    grouped: dict[str, list[int]] = {}
    for index, record in enumerate(records):
        if record.get("provenance", {}).get("ground_truth_event_role") == role:
            subtype = record.get("observable", {}).get("event_action") or "unspecified"
            grouped.setdefault(str(subtype), []).append(index)
    rows = []
    for subtype in sorted(grouped):
        indices = np.asarray(grouped[subtype], dtype=np.int64)
        values = predicted[indices]
        false_values = values[values != 0]
        destinations = Counter(int(value) for value in false_values)
        top_id = min((key for key, value in destinations.items() if value == max(destinations.values())), default=None)
        rows.append({
            "subtype": subtype,
            "sample_count": int(indices.size),
            "correct_normal_count": int(np.sum(values == 0)),
            "false_positive_count": int(np.sum(values != 0)),
            "false_positive_percentage": float(100.0 * np.mean(values != 0)),
            "most_common_wrong_class": class_names[top_id] if top_id is not None else None,
        })
    total = sum(item["sample_count"] for item in rows)
    return {
        "provenance_role": role,
        "provenance_is_model_input": False,
        "subtype_source": "synthetic observable event_action for records explicitly marked hard_negative",
        "total_hard_negative_count": total,
        "subtypes": rows,
    }


def attach_observable_context(selected, records, fields) -> list[dict]:
    by_id = {record["sample_id"]: record for record in records}
    result = []
    for item in selected:
        record = by_id.get(item["sample_id"])
        if record is None:
            result.append({**item, "provenance_available": False})
            continue
        result.append({
            **item,
            "selected_observable_values": {name: record.get("observable", {}).get(name) for name in fields},
            "scenario_family_id": record.get("provenance", {}).get("scenario_family_id"),
            "ground_truth_event_role": record.get("provenance", {}).get("ground_truth_event_role"),
            "provenance_available": True,
            "provenance_is_model_input": False,
        })
    return result


def feature_error_audit(X, y_true, y_pred, feature_names) -> dict:
    features = np.asarray(X, dtype=np.float64)
    correct = np.asarray(y_true, dtype=np.int64) == np.asarray(y_pred, dtype=np.int64)
    rows = []
    for index, name in enumerate(feature_names):
        values = features[:, index]
        unique = np.unique(values)
        binary = bool(np.all(np.isin(unique, [0.0, 1.0])))
        row = {
            "feature": name,
            "mean_correct": float(values[correct].mean()) if correct.any() else None,
            "mean_incorrect": float(values[~correct].mean()) if (~correct).any() else None,
            "binary": binary,
        }
        if binary:
            for value in (0, 1):
                mask = values == value
                row[f"sample_count_feature_{value}"] = int(mask.sum())
                row[f"error_rate_feature_{value}"] = float((~correct[mask]).mean()) if mask.any() else None
        rows.append(row)
    return {
        "interpretation": "Descriptive validation associations only; no causal or feature-importance claim.",
        "features": rows,
    }


def subset_analysis(X, y_true, y_pred, feature_names, definitions, class_names, minimum_count) -> list[dict]:
    features = np.asarray(X, dtype=np.float64)
    truth = np.asarray(y_true, dtype=np.int64)
    predicted = np.asarray(y_pred, dtype=np.int64)
    index_by_name = {name: index for index, name in enumerate(feature_names)}
    rows = []
    for definition in definitions:
        index = index_by_name[definition["feature"]]
        for value, group_name in ((0, definition["zero_name"]), (1, definition["one_name"])):
            mask = features[:, index] == value
            count = int(mask.sum())
            supported = count >= minimum_count
            classes_present = sorted(int(item) for item in np.unique(truth[mask])) if count else []
            metrics = classification_metrics(truth[mask], predicted[mask], class_names) if count else None
            warning = None
            if not supported:
                warning = "not reported: subset below predefined minimum count"
            elif len(classes_present) < len(class_names):
                warning = (
                    "macro F1 uses all canonical classes; absent true classes contribute zero, "
                    "so interpret it with accuracy and class coverage"
                )
            rows.append({
                "feature": definition["feature"],
                "group": group_name,
                "feature_value": value,
                "sample_count": count,
                "sufficient_sample_count": supported,
                "class_ids_present": classes_present,
                "class_count_present": len(classes_present),
                "accuracy": metrics["accuracy"] if metrics else None,
                "macro_f1": metrics["macro_f1"] if metrics and supported else None,
                "macro_f1_warning": warning,
                "error_rate": 1.0 - metrics["accuracy"] if metrics else None,
            })
    return rows


def shortcut_analysis(X, y_true, y_pred, feature_names, shortcut_features, class_names) -> list[dict]:
    definitions = [
        {"feature": name, "zero_name": f"{name}_absent", "one_name": f"{name}_present"}
        for name in shortcut_features
    ]
    return subset_analysis(X, y_true, y_pred, feature_names, definitions, class_names, 1)
