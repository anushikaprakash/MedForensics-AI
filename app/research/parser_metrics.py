"""Measured parser comparisons against independently defined expected fields."""

from .comparison import normalize_timestamp, safe_divide

FIELDS = (
    "timestamp", "username", "ip_address", "device_id", "hostname",
    "event_category", "event_action", "severity", "description",
)


def _actual_value(event, field):
    if field == "timestamp":
        return normalize_timestamp(event.get("timestamp") if isinstance(event, dict) else event.event_timestamp)
    name = field
    return event.get(name) if isinstance(event, dict) else getattr(event, name)


def calculate_parser_metrics(expected_events, actual_events, total_records=None, skipped_records=0):
    actual_index = {
        (event.get("evidence_filename"), event.get("raw_reference")): event
        for event in actual_events
    }
    correct = total = timestamp_correct = timestamp_total = identifier_correct = identifier_total = 0
    field_errors = []
    matched = 0
    for expected in expected_events:
        key = (expected["evidence_filename"], expected["raw_reference"])
        actual = actual_index.get(key)
        if actual:
            matched += 1
        for field, expected_value in expected.get("fields", {}).items():
            if field not in FIELDS:
                continue
            total += 1
            if field == "timestamp":
                timestamp_total += 1
            if field in {"username", "ip_address", "device_id", "hostname"}:
                identifier_total += 1
            actual_value = _actual_value(actual, field) if actual else None
            normalized_expected = normalize_timestamp(expected_value) if field == "timestamp" else expected_value
            is_correct = actual_value == normalized_expected
            if is_correct:
                correct += 1
                if field == "timestamp": timestamp_correct += 1
                if field in {"username", "ip_address", "device_id", "hostname"}: identifier_correct += 1
            else:
                field_errors.append({"source": key, "field": field, "expected": normalized_expected, "actual": actual_value})
    records = len(expected_events) if total_records is None else total_records
    return {
        "field_extraction_accuracy": safe_divide(correct, total),
        "correct_fields": correct,
        "expected_fields": total,
        "parsed_record_rate": safe_divide(len(actual_events), records),
        "skipped_record_rate": safe_divide(skipped_records, records),
        "timestamp_extraction_accuracy": safe_divide(timestamp_correct, timestamp_total),
        "identifier_extraction_accuracy": safe_divide(identifier_correct, identifier_total),
        "event_inclusion_rate": safe_divide(matched, len(expected_events)),
        "expected_records": len(expected_events),
        "actual_records": len(actual_events),
        "errors": field_errors,
    }

