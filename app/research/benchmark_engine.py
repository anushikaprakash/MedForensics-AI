"""Compose category metrics and traceability from actual stored pipeline outputs."""

from .comparison import safe_divide
from .parser_metrics import calculate_parser_metrics
from .timeline_metrics import calculate_timeline_metrics
from .detection_metrics import calculate_detection_metrics
from .claim_metrics import calculate_claim_metrics


def calculate_traceability(counts):
    valid = sum(item.get("valid", 0) for item in counts.values())
    required = sum(item.get("required", 0) for item in counts.values())
    return {"traceability_rate": safe_divide(valid, required), "valid_links": valid, "outputs_requiring_sources": required, "by_output_type": counts}


def benchmark(ground_truth, predictions):
    return {
        "parser": calculate_parser_metrics(
            ground_truth["expected_events"], predictions["events"],
            predictions.get("total_records"), predictions.get("skipped_records", 0),
        ),
        "timeline": calculate_timeline_metrics(
            ground_truth["expected_events"], ground_truth["expected_timeline"], predictions["timeline"],
        ),
        "detection": calculate_detection_metrics(
            [item["rule_id"] for item in ground_truth["expected_findings"]], predictions["findings"],
        ),
        "claim": calculate_claim_metrics(ground_truth["expected_claim_results"], predictions["claims"]),
        "traceability": calculate_traceability(predictions["traceability_counts"]),
    }

