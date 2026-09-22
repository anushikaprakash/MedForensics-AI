"""MedForensics normalized-event adapter that delegates inference to Phase 13."""

from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone

from self_ai.src.data_generation.features import CATEGORIES, SEVERITIES

from .validators import IntegrationContextError, IntegrationInputError


_UNRESOLVED_TIME_STATUSES = frozenset({"no timezone", "estimated"})


def normalized_utc_datetime(event) -> datetime:
    value = getattr(event, "event_timestamp", None)
    if not isinstance(value, datetime):
        raise IntegrationInputError("event timestamp is missing or unsupported")
    if value.tzinfo is None or value.utcoffset() is None:
        status = str(getattr(event, "parsing_status", "") or "").strip().lower()
        if status in _UNRESOLVED_TIME_STATUSES:
            raise IntegrationInputError("event timestamp is unresolved")
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _timestamp_text(event) -> str:
    value = normalized_utc_datetime(event)
    timespec = "microseconds" if value.microsecond else "seconds"
    return value.isoformat(timespec=timespec).replace("+00:00", "Z")


def _nullable_text(value):
    if value is None:
        return None
    return str(value)


def event_scope_id(event) -> str:
    case_id = getattr(event, "case_id", None)
    evidence_id = getattr(event, "evidence_id", None)
    if case_id is None or evidence_id is None:
        raise IntegrationInputError("event case and evidence scope are required")
    return f"case:{case_id}:evidence:{evidence_id}"


def adapt_normalized_event(event, *, expected_scope_id: str | None = None) -> dict:
    scope_id = event_scope_id(event)
    if expected_scope_id is not None and scope_id != expected_scope_id:
        raise IntegrationContextError("context crossed the current event scope")
    category = getattr(event, "event_category", None)
    severity = getattr(event, "severity", None)
    description = getattr(event, "description", None)
    if not isinstance(description, str):
        raise IntegrationInputError("event description is missing or unsupported")
    source_event_id = getattr(event, "event_number", None)
    if source_event_id is None:
        internal_id = getattr(event, "id", None)
        source_event_id = f"event:{internal_id}" if internal_id is not None else None
    return {
        "event_timestamp": _timestamp_text(event),
        "source_system": _nullable_text(getattr(event, "source_system", None)),
        "event_category": category if category in CATEGORIES else "Other",
        "event_action": _nullable_text(getattr(event, "event_action", None)),
        "actor": _nullable_text(getattr(event, "actor", None)),
        "username": _nullable_text(getattr(event, "username", None)),
        "ip_address": _nullable_text(getattr(event, "ip_address", None)),
        "device_id": _nullable_text(getattr(event, "device_id", None)),
        "hostname": _nullable_text(getattr(event, "hostname", None)),
        "severity": severity if severity in SEVERITIES else "Unknown",
        "description": description,
        "source_event_id": _nullable_text(source_event_id),
        "context_scope_id": scope_id,
    }


class MFAIMedForensicsAdapter:
    """Convert ORM-shaped events and call the frozen Phase 13 API exactly once."""

    def __init__(self, engine, context_builder):
        self.engine = engine
        self.context_builder = context_builder

    def predict(
        self, event, *, prediction_time: str | None = None, explain: bool = True
    ) -> dict:
        current_snapshot = deepcopy(adapt_normalized_event(event))
        scope_id = current_snapshot["context_scope_id"]
        prior_objects = self.context_builder.build(event)
        prior = [
            adapt_normalized_event(item, expected_scope_id=scope_id) for item in prior_objects
        ]
        result = self.engine.predict_event(
            current_snapshot,
            prior,
            explain=explain,
            prediction_time=prediction_time,
        )
        return deepcopy(result)
