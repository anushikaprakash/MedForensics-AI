"""Separated Phase 14 result snapshots and integration record integrity."""

from __future__ import annotations

from copy import deepcopy

from self_ai.src.explainability.validators import canonical_json_hash


def _field(value, name, default=None):
    if isinstance(value, dict):
        return value.get(name, default)
    return getattr(value, name, default)


def _reference(value, number_name: str) -> str | None:
    number = _field(value, number_name)
    if number is not None:
        return str(number)
    identifier = _field(value, "id")
    return f"id:{identifier}" if identifier is not None else None


def snapshot_finding(value) -> dict:
    return {
        "finding_reference": _reference(value, "finding_number"),
        "rule_id": _field(value, "rule_id"),
        "rule_name": _field(value, "rule_name"),
        "rule_version": _field(value, "rule_version"),
        "category": _field(value, "category"),
        "severity": _field(value, "severity"),
        "confidence": _field(value, "confidence"),
        "status": _field(value, "status"),
    }


def snapshot_claim(value) -> dict:
    return {
        "claim_reference": _reference(value, "claim_number"),
        "claim_type": _field(value, "claim_type"),
        "status": _field(value, "status"),
    }


def snapshot_timeline(value) -> dict:
    return {
        "timeline_reference": _reference(value, "timeline_number"),
        "normalized_event_reference": _field(value, "normalized_event_id"),
        "status": _field(value, "status"),
    }


def build_result(
    *,
    schema_version: str,
    event,
    deterministic_available: bool,
    deterministic_findings,
    claims,
    timeline_entries,
    mfai_section: dict,
    comparison: dict,
    audit: dict,
) -> dict:
    result = {
        "schema_version": schema_version,
        "event_reference": _reference(event, "event_number"),
        "case_reference": (
            f"case-id:{_field(event, 'case_id')}" if _field(event, "case_id") is not None else None
        ),
        "deterministic": {
            "available": bool(deterministic_available),
            "findings": [snapshot_finding(value) for value in deterministic_findings or ()],
            "claims": [snapshot_claim(value) for value in claims or ()],
            "timeline_entries": [snapshot_timeline(value) for value in timeline_entries or ()],
            "authoritative_forensic_status_unchanged": True,
        },
        "mfai": deepcopy(mfai_section),
        "comparison": deepcopy(comparison),
        "audit": deepcopy(audit),
        "safety": {
            "ai_assistance_only": True,
            "investigator_assistance_only": True,
            "forensic_proof": False,
            "clinical_diagnosis": False,
            "legal_conclusion": False,
            "not_forensic_proof": True,
            "ai_override_allowed": False,
            "evidence_mutation_allowed": False,
            "verified_claim_creation_allowed": False,
            "automatic_training_allowed": False,
            "automatic_preprocessing_refit_allowed": False,
            "database_persistence_performed": False,
            "ui_integration_performed": False,
        },
    }
    result["integrity"] = {"integration_record_hash": canonical_json_hash(result)}
    return result


def verify_integration_record_hash(record: dict) -> bool:
    try:
        payload = deepcopy(record)
        expected = payload.pop("integrity")["integration_record_hash"]
        return isinstance(expected, str) and canonical_json_hash(payload) == expected
    except (KeyError, TypeError, ValueError):
        return False
