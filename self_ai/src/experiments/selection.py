"""Predeclared validation-only Phase 11 selection policy."""

from __future__ import annotations


def select_candidate(results: list[dict], policy: dict) -> tuple[dict, dict]:
    if not results:
        raise ValueError("candidate results must not be empty")
    ids = [item["candidate_id"] for item in results]
    if len(ids) != len(set(ids)):
        raise ValueError("candidate result IDs must be unique")
    required = {"candidate_id", "validation_macro_f1", "validation_loss", "total_parameters"}
    if any(not required <= set(item) for item in results):
        raise ValueError("candidate result is missing a selection field")
    maximum_f1 = max(float(item["validation_macro_f1"]) for item in results)
    tolerance = float(policy["practical_f1_tolerance"])
    equivalent = [
        item for item in results
        if maximum_f1 - float(item["validation_macro_f1"]) <= tolerance
    ]
    selected = min(
        equivalent,
        key=lambda item: (
            int(item["total_parameters"]),
            float(item["validation_loss"]),
            str(item["candidate_id"]),
        ),
    )
    decision = {
        "maximum_validation_macro_f1": maximum_f1,
        "practical_f1_tolerance": tolerance,
        "practically_equivalent_candidate_ids": [
            item["candidate_id"] for item in sorted(equivalent, key=lambda value: value["candidate_id"])
        ],
        "selected_candidate_id": selected["candidate_id"],
        "selected_total_parameters": int(selected["total_parameters"]),
        "selected_validation_macro_f1": float(selected["validation_macro_f1"]),
        "selected_validation_loss": float(selected["validation_loss"]),
        "rule_applied": (
            "highest validation macro F1; candidates within practical tolerance are equivalent; "
            "then fewest parameters; then lower validation loss; then stable candidate ID"
        ),
        "selected_using_validation_only": True,
        "test_evaluated": False,
    }
    return selected, decision
