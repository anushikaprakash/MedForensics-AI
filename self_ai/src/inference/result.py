"""Versioned prediction result assembly and non-circular record hashing."""

from __future__ import annotations

from copy import deepcopy

from self_ai.src.explainability.validators import canonical_json_hash


def attach_prediction_record_hash(record: dict) -> dict:
    result = deepcopy(record)
    integrity = result.get("integrity")
    if not isinstance(integrity, dict) or "prediction_record_hash" in integrity:
        raise ValueError("prediction record integrity section is invalid before hashing")
    digest = canonical_json_hash(result)
    integrity["prediction_record_hash"] = digest
    return result


def verify_prediction_record_hash(record: dict) -> bool:
    try:
        payload = deepcopy(record)
        expected = payload["integrity"].pop("prediction_record_hash")
        return isinstance(expected, str) and canonical_json_hash(payload) == expected
    except (KeyError, TypeError, ValueError):
        return False
