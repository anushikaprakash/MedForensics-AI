"""Five-category claim classification and descriptive confidence grouping."""

from .comparison import safe_divide
from .constants import CLAIM_RESULTS


def calculate_claim_metrics(expected_claims, actual_claims):
    actual = {item["reference_key"]: item for item in actual_claims}
    matrix = {expected: {predicted: 0 for predicted in CLAIM_RESULTS} for expected in CLAIM_RESULTS}
    comparisons, correct = [], 0
    for item in expected_claims:
        predicted_item = actual.get(item["reference_key"], {})
        predicted = predicted_item.get("predicted_result", "Unable to Determine")
        if predicted not in CLAIM_RESULTS:
            predicted = "Unable to Determine"
        expected = item["expected_result"]
        matrix[expected][predicted] += 1
        is_correct = expected == predicted
        correct += int(is_correct)
        comparisons.append({
            "reference_key": item["reference_key"], "expected": expected,
            "predicted": predicted, "confidence": predicted_item.get("confidence"),
            "correct": is_correct,
        })
    return {
        "classification_accuracy": safe_divide(correct, len(expected_claims)),
        "correct": correct, "total": len(expected_claims),
        "confusion_matrix": matrix, "comparisons": comparisons,
        "confidence_calibration": confidence_groups(comparisons),
    }


def confidence_groups(comparisons):
    bins = [(0.0, .2), (.2, .4), (.4, .6), (.6, .8), (.8, 1.0000001)]
    result = []
    for low, high in bins:
        rows = [row for row in comparisons if row.get("confidence") is not None and low <= row["confidence"] < high]
        result.append({
            "range": f"{low:.1f}-{min(high, 1):.1f}", "count": len(rows),
            "observed_correctness": safe_divide(sum(row["correct"] for row in rows), len(rows)),
        })
    return result

