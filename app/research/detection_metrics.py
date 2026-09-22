"""Scenario-level and rule-level detection classification metrics."""

from .comparison import classification_counts, precision_recall_f1
from .constants import ALL_RULE_IDS


def calculate_detection_metrics(expected_rule_ids, actual_findings, all_rule_ids=ALL_RULE_IDS):
    actual_rule_ids = [item["rule_id"] if isinstance(item, dict) else item.rule_id for item in actual_findings]
    expected_set, actual_set = set(expected_rule_ids), set(actual_rule_ids)
    counts = classification_counts(expected_set, actual_set)
    scores = precision_recall_f1(**counts)
    opportunities = set(all_rule_ids)
    tn = len(opportunities - expected_set - actual_set)
    rule_results = []
    for rule_id in sorted(opportunities | expected_set | actual_set):
        expected, actual = rule_id in expected_set, rule_id in actual_set
        tp = int(expected and actual); fp = int(not expected and actual); fn = int(expected and not actual)
        rule_results.append({"rule_id": rule_id, "tp": tp, "fp": fp, "fn": fn, **precision_recall_f1(tp, fp, fn)})
    false_positives = [item for item in actual_findings if (item["rule_id"] if isinstance(item, dict) else item.rule_id) not in expected_set]
    return {
        **counts, "tn": tn, **scores,
        "false_positive_rate": (counts["fp"] / (counts["fp"] + tn)) if counts["fp"] + tn else None,
        "false_negative_rate": (counts["fn"] / (counts["fn"] + counts["tp"])) if counts["fn"] + counts["tp"] else None,
        "expected_rule_ids": sorted(expected_set),
        "actual_rule_ids": sorted(actual_set),
        "false_positives": false_positives,
        "false_negatives": sorted(expected_set - actual_set),
        "rule_results": rule_results,
        "true_negative_definition": "An enabled rule not expected and not triggered for this scenario.",
    }

