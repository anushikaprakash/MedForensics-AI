"""Neutral comparison of independent deterministic and MFAI outputs."""

from __future__ import annotations


AGREEMENT_STATES = frozenset(
    {
        "AGREE",
        "PARTIAL_AGREEMENT",
        "DISAGREE",
        "NOT_COMPARABLE",
        "DETERMINISTIC_ONLY",
        "MFAI_ONLY",
        "MFAI_UNAVAILABLE",
    }
)


def _field(value, name, default=None):
    if isinstance(value, dict):
        return value.get(name, default)
    return getattr(value, name, default)


def compare_outputs(
    deterministic_findings,
    *,
    deterministic_available: bool,
    mfai_enabled: bool,
    mfai_available: bool,
    predicted_class: str | None,
    mapping_config: dict | None,
) -> dict:
    if not mfai_enabled:
        state = "DETERMINISTIC_ONLY" if deterministic_available else "NOT_COMPARABLE"
        return _result(state, [], [], predicted_class)
    if not mfai_available:
        return _result("MFAI_UNAVAILABLE", [], [], predicted_class)
    if not deterministic_available:
        return _result("MFAI_ONLY", [], [], predicted_class)
    lookup = {
        (entry["rule_id"], entry["rule_version"]): entry["mfai_class"]
        for entry in mapping_config["mappings"]
    }
    expected = []
    mapped_rules = []
    unmapped_rules = []
    for finding in deterministic_findings or ():
        rule_id = str(_field(finding, "rule_id", ""))
        rule_version = str(_field(finding, "rule_version", ""))
        mapped = lookup.get((rule_id, rule_version))
        reference = {"rule_id": rule_id, "rule_version": rule_version}
        if mapped is None:
            unmapped_rules.append(reference)
        else:
            expected.append(mapped)
            mapped_rules.append({**reference, "expected_mfai_class": mapped})
    distinct_expected = sorted(set(expected))
    if not distinct_expected:
        return _result(
            "NOT_COMPARABLE", mapped_rules, unmapped_rules, predicted_class, distinct_expected
        )
    if predicted_class not in distinct_expected:
        state = "DISAGREE"
    elif len(distinct_expected) == 1:
        state = "AGREE"
    else:
        state = "PARTIAL_AGREEMENT"
    return _result(state, mapped_rules, unmapped_rules, predicted_class, distinct_expected)


def _result(state, mapped_rules, unmapped_rules, predicted_class, expected_classes=None):
    return {
        "state": state,
        "mapped_rules": list(mapped_rules),
        "unmapped_rules": list(unmapped_rules),
        "expected_mfai_classes": list(expected_classes or []),
        "predicted_mfai_class": predicted_class,
        "review_recommended": state in {"PARTIAL_AGREEMENT", "DISAGREE"},
        "interpretation": (
            "Output agreement is a consistency comparison only; it is not accuracy, proof, or a replacement for investigator review."
        ),
    }
