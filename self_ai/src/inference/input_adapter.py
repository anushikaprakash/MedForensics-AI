"""Strict adapter from one approved normalized-event dictionary to Phase 3 input."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
import ipaddress

from self_ai.src.data_generation.features import CATEGORIES, SEVERITIES
from self_ai.src.explainability.validators import canonical_json_hash

from .validators import InferenceContextError, InferenceInputError, parse_utc_timestamp


SUPPORTED_CATEGORIES = frozenset((*CATEGORIES, "Other"))
SUPPORTED_SEVERITIES = frozenset((*SEVERITIES, "Unknown"))
REQUIRED_EVENT_FIELDS = frozenset(
    {"event_timestamp", "event_category", "severity", "description"}
)
OPTIONAL_TEXT_FIELDS = (
    "source_system",
    "event_action",
    "actor",
    "username",
    "ip_address",
    "device_id",
    "hostname",
    "source_event_id",
    "context_scope_id",
)
SUPPORTED_EVENT_FIELDS = REQUIRED_EVENT_FIELDS | frozenset(OPTIONAL_TEXT_FIELDS)
OBSERVABLE_FIELDS = (
    "event_timestamp",
    "source_system",
    "event_category",
    "event_action",
    "actor",
    "username",
    "ip_address",
    "device_id",
    "hostname",
    "severity",
    "description",
)


@dataclass(frozen=True, slots=True)
class AdaptedEvent:
    canonical: dict
    extractor_event: dict
    timestamp: datetime
    source_event_id: str | None
    context_scope_id: str | None

    @property
    def observable_hash_material(self) -> dict:
        return {name: self.canonical[name] for name in OBSERVABLE_FIELDS}


@dataclass(frozen=True, slots=True)
class AdaptedInput:
    event: AdaptedEvent
    prior_events: tuple[AdaptedEvent, ...]
    input_event_hash: str
    context_hash: str


def _optional_text(event: Mapping, name: str):
    value = event.get(name)
    if value is None:
        return None
    if not isinstance(value, str):
        raise InferenceInputError(f"{name} must be a string or null")
    return value


def adapt_event(event) -> AdaptedEvent:
    if not isinstance(event, Mapping):
        raise InferenceInputError("event must be a normalized-event dictionary")
    keys = set(event)
    missing = sorted(REQUIRED_EVENT_FIELDS - keys)
    unknown = sorted(keys - SUPPORTED_EVENT_FIELDS)
    if missing:
        raise InferenceInputError(f"event is missing required fields: {missing}")
    if unknown:
        raise InferenceInputError(f"event contains unsupported fields: {unknown}")
    timestamp, timestamp_text = parse_utc_timestamp(
        event["event_timestamp"], field="event_timestamp"
    )
    category = event["event_category"]
    severity = event["severity"]
    description = event["description"]
    if not isinstance(category, str) or category not in SUPPORTED_CATEGORIES:
        raise InferenceInputError("event_category is unsupported")
    if not isinstance(severity, str) or severity not in SUPPORTED_SEVERITIES:
        raise InferenceInputError("severity is unsupported")
    if not isinstance(description, str):
        raise InferenceInputError("description must be a string")
    canonical = {
        "event_timestamp": timestamp_text,
        "source_system": _optional_text(event, "source_system"),
        "event_category": category,
        "event_action": _optional_text(event, "event_action"),
        "actor": _optional_text(event, "actor"),
        "username": _optional_text(event, "username"),
        "ip_address": _optional_text(event, "ip_address"),
        "device_id": _optional_text(event, "device_id"),
        "hostname": _optional_text(event, "hostname"),
        "severity": severity,
        "description": description,
        "source_event_id": _optional_text(event, "source_event_id"),
        "context_scope_id": _optional_text(event, "context_scope_id"),
    }
    ip_value = canonical["ip_address"]
    if ip_value:
        try:
            canonical["ip_address"] = str(ipaddress.ip_address(ip_value))
        except ValueError as exc:
            raise InferenceInputError("ip_address is not a valid IPv4 or IPv6 address") from exc
    observable = {name: canonical[name] for name in OBSERVABLE_FIELDS if name != "event_timestamp"}
    extractor_event = {
        "timestamp": timestamp_text,
        "source_system": canonical["source_system"],
        "observable": observable,
    }
    return AdaptedEvent(
        canonical=canonical,
        extractor_event=extractor_event,
        timestamp=timestamp,
        source_event_id=canonical["source_event_id"],
        context_scope_id=canonical["context_scope_id"],
    )


def _context_sequence(value) -> Sequence:
    if value is None:
        return ()
    if isinstance(value, (str, bytes, bytearray, Mapping)) or not isinstance(value, Sequence):
        raise InferenceContextError("prior_events must be a list or tuple of normalized-event dictionaries")
    return value


def adapt_input(event, prior_events=None) -> AdaptedInput:
    current = adapt_event(event)
    raw_context = _context_sequence(prior_events)
    if raw_context and not current.context_scope_id:
        raise InferenceContextError(
            "context_scope_id is required on the current event when prior context is supplied"
        )
    adapted: list[AdaptedEvent] = []
    seen_ids: set[str] = set()
    seen_without_ids: set[str] = set()
    current_material_hash = canonical_json_hash(current.observable_hash_material)
    for index, raw in enumerate(raw_context):
        try:
            item = adapt_event(raw)
        except InferenceInputError as exc:
            raise InferenceContextError(f"prior_events[{index}] is invalid: {exc}") from exc
        if item.timestamp > current.timestamp:
            raise InferenceContextError("future prior-event context is forbidden")
        if item.context_scope_id != current.context_scope_id:
            raise InferenceContextError("prior-event context must share the current context_scope_id")
        material_hash = canonical_json_hash(item.observable_hash_material)
        if item.source_event_id:
            if item.source_event_id == current.source_event_id or item.source_event_id in seen_ids:
                raise InferenceContextError("duplicate source_event_id in prior-event context")
            seen_ids.add(item.source_event_id)
        else:
            if material_hash == current_material_hash or material_hash in seen_without_ids:
                raise InferenceContextError("duplicate normalized event in prior-event context")
            seen_without_ids.add(material_hash)
        adapted.append(item)
    adapted.sort(
        key=lambda item: (
            item.timestamp,
            item.source_event_id or "",
            canonical_json_hash(item.observable_hash_material),
        )
    )
    context_material = [item.observable_hash_material for item in adapted]
    return AdaptedInput(
        event=current,
        prior_events=tuple(adapted),
        input_event_hash=canonical_json_hash(current.observable_hash_material),
        context_hash=canonical_json_hash(context_material),
    )
