"""Timeline inclusion, pair-order, timestamp, and unresolved-time metrics."""

from .comparison import normalize_timestamp, safe_divide


def calculate_timeline_metrics(expected_events, expected_order, actual_entries):
    expected_by_key = {item["reference_key"]: item for item in expected_events}
    source_to_key = {
        (item["evidence_filename"], item["raw_reference"]): item["reference_key"]
        for item in expected_events
    }
    actual_order, actual_by_key = [], {}
    for entry in actual_entries:
        key = source_to_key.get((entry.get("evidence_filename"), entry.get("raw_reference")))
        if key:
            actual_order.append(key)
            actual_by_key[key] = entry
    actual_positions = {key: index for index, key in enumerate(actual_order)}
    comparable = correct_pairs = 0
    for left_index, left in enumerate(expected_order):
        if left not in actual_positions:
            continue
        for right in expected_order[left_index + 1:]:
            if right not in actual_positions:
                continue
            comparable += 1
            if actual_positions[left] < actual_positions[right]:
                correct_pairs += 1
    timestamp_total = timestamp_correct = unresolved_total = unresolved_correct = 0
    errors = []
    for key, expected in expected_by_key.items():
        fields = expected["fields"]
        actual = actual_by_key.get(key)
        if "timestamp" in fields:
            timestamp_total += 1
            if actual and normalize_timestamp(actual.get("timestamp")) == normalize_timestamp(fields["timestamp"]):
                timestamp_correct += 1
            else:
                errors.append({"reference_key": key, "type": "timestamp", "expected": fields["timestamp"], "actual": actual.get("timestamp") if actual else None})
        else:
            unresolved_total += 1
            if actual and actual.get("timestamp") is None:
                unresolved_correct += 1
            else:
                errors.append({"reference_key": key, "type": "unresolved_time", "expected": None, "actual": actual.get("timestamp") if actual else None})
    return {
        "event_inclusion_accuracy": safe_divide(len(actual_by_key), len(expected_events)),
        "included_events": len(actual_by_key),
        "expected_events": len(expected_events),
        "ordering_accuracy": safe_divide(correct_pairs, comparable),
        "correctly_ordered_pairs": correct_pairs,
        "comparable_pairs": comparable,
        "timestamp_accuracy": safe_divide(timestamp_correct, timestamp_total),
        "unresolved_time_accuracy": safe_divide(unresolved_correct, unresolved_total),
        "errors": errors,
    }

