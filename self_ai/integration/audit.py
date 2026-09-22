"""Storage-neutral, evidence-free integration audit metadata."""

from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone


def audit_record(
    action: str,
    outcome: str,
    *,
    case_reference: str | None,
    event_reference: str | None,
    reason_code: str | None = None,
    model_version: str | None = None,
    model_weight_hash: str | None = None,
    prediction_id: str | None = None,
) -> dict:
    return {
        "schema_version": "1.0.0",
        "timestamp_utc": datetime.now(timezone.utc)
        .isoformat(timespec="milliseconds")
        .replace("+00:00", "Z"),
        "action": action,
        "outcome": outcome,
        "case_reference": case_reference,
        "event_reference": event_reference,
        "reason_code": reason_code,
        "model_version": model_version,
        "model_weight_hash": model_weight_hash,
        "prediction_id": prediction_id,
    }


def emit_audit(sink, record: dict) -> None:
    if sink is None:
        return
    try:
        sink(deepcopy(record))
    except Exception:
        # Audit transport is deliberately non-authoritative at this storage-neutral boundary.
        return
