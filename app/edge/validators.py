"""Strict, clinical-data-rejecting validation for synthetic edge telemetry."""

import json
from dataclasses import dataclass

from .constants import (
    CATEGORIES, EVENT_TYPES, PROHIBITED_CLINICAL_KEYS, PROTOCOL_VERSION,
    SEVERITIES, TOP_LEVEL_KEYS,
)


@dataclass(frozen=True)
class EdgeValidationError(ValueError):
    code: str
    safe_message: str

    def __str__(self) -> str:
        return self.safe_message


def _contains_prohibited_key(value) -> bool:
    if isinstance(value, dict):
        for key, child in value.items():
            normalized = str(key).strip().lower().replace("-", "_")
            if normalized in PROHIBITED_CLINICAL_KEYS or _contains_prohibited_key(child):
                return True
    elif isinstance(value, list):
        return any(_contains_prohibited_key(item) for item in value)
    return False


def _validate_metadata(value, *, depth: int = 0) -> None:
    if depth > 3:
        raise EdgeValidationError("metadata_depth", "Telemetry metadata is too deeply nested.")
    if isinstance(value, dict):
        if len(value) > 20:
            raise EdgeValidationError("metadata_size", "Telemetry metadata contains too many fields.")
        for key, child in value.items():
            if not isinstance(key, str) or not key or len(key) > 60:
                raise EdgeValidationError("metadata_key", "Telemetry metadata contains an invalid key.")
            _validate_metadata(child, depth=depth + 1)
    elif isinstance(value, list):
        if len(value) > 20:
            raise EdgeValidationError("metadata_size", "Telemetry metadata contains too many values.")
        for child in value:
            _validate_metadata(child, depth=depth + 1)
    elif isinstance(value, str):
        if len(value) > 300:
            raise EdgeValidationError("metadata_value", "Telemetry metadata contains an oversized value.")
    elif value is not None and not isinstance(value, (bool, int, float)):
        raise EdgeValidationError("metadata_type", "Telemetry metadata contains an unsupported value type.")


def validate_telemetry(payload) -> dict:
    """Return a bounded canonical MF-EDGE event or a value-free safe error."""

    if not isinstance(payload, dict):
        raise EdgeValidationError("object_required", "Telemetry must be a JSON object.")
    if _contains_prohibited_key(payload):
        raise EdgeValidationError(
            "clinical_field_rejected",
            "Telemetry was rejected because a prohibited patient or clinical field was present.",
        )
    extra = set(payload) - TOP_LEVEL_KEYS
    if extra:
        raise EdgeValidationError("unknown_field", "Telemetry contains an unsupported field.")
    required = {"protocol", "sequence", "event_type", "category", "severity", "message"}
    if required - set(payload):
        raise EdgeValidationError("required_field", "Telemetry is missing a required field.")
    if payload["protocol"] != PROTOCOL_VERSION:
        raise EdgeValidationError("protocol", "The telemetry protocol version is not supported.")
    sequence = payload["sequence"]
    if isinstance(sequence, bool) or not isinstance(sequence, int) or not 1 <= sequence <= 2_147_483_647:
        raise EdgeValidationError("sequence", "Telemetry sequence must be a positive integer.")
    event_type = payload["event_type"]
    if event_type not in EVENT_TYPES:
        raise EdgeValidationError("event_type", "The telemetry event type is not allowed.")
    category = payload["category"]
    if category not in CATEGORIES:
        raise EdgeValidationError("category", "The telemetry category is not allowed.")
    severity = payload["severity"]
    if severity not in SEVERITIES:
        raise EdgeValidationError("severity", "The telemetry severity is not allowed.")
    message = payload["message"]
    if not isinstance(message, str) or not message.strip() or len(message.strip()) > 500:
        raise EdgeValidationError("message", "Telemetry message must contain 1 to 500 characters.")
    uptime = payload.get("device_uptime_ms")
    if uptime is not None and (
        isinstance(uptime, bool) or not isinstance(uptime, int) or not 0 <= uptime <= 2**63 - 1
    ):
        raise EdgeValidationError("uptime", "Device uptime must be a non-negative integer.")
    metadata = payload.get("metadata", {})
    if not isinstance(metadata, dict):
        raise EdgeValidationError("metadata", "Telemetry metadata must be a JSON object.")
    _validate_metadata(metadata)
    if len(json.dumps(metadata, separators=(",", ":"), ensure_ascii=True)) > 2048:
        raise EdgeValidationError("metadata_size", "Telemetry metadata is too large.")
    return {
        "protocol": PROTOCOL_VERSION,
        "sequence": sequence,
        "device_uptime_ms": uptime,
        "event_type": event_type,
        "category": category,
        "severity": severity,
        "message": message.strip(),
        "metadata": metadata,
    }
