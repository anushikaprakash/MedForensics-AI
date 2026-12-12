"""Source adapters into the dataset-neutral V4 normalized event schema."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from typing import Any, Iterable

import numpy as np

from self_ai.v3.feature_contract import FEATURE_ORDER

from .contracts import EVENT_TYPES


@dataclass(frozen=True)
class SequenceEvent:
    event_id: str
    timestamp: datetime
    base_features: tuple[float, ...]
    event_type: str
    actor: str | None = None
    host: str | None = None
    source: str | None = None
    destination: str | None = None
    device: str | None = None
    session: str | None = None
    evidence_id: str | None = None
    case_id: str | None = None
    resource: str | None = None
    provenance: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if len(self.base_features) != 41:
            raise ValueError("SequenceEvent requires the frozen 41-feature V3 vector")
        if self.event_type not in EVENT_TYPES:
            raise ValueError(f"unsupported safe event type: {self.event_type}")
        if self.timestamp.tzinfo is None or self.timestamp.utcoffset() is None:
            raise ValueError("SequenceEvent timestamp must be timezone-aware")


def _timestamp(value: Any, *, epoch: datetime | None = None) -> datetime:
    if isinstance(value, datetime):
        return value if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)
    if isinstance(value, (int, float)):
        return (epoch or datetime(2017, 1, 1, tzinfo=timezone.utc)) + timedelta(seconds=float(value))
    return datetime.fromisoformat(str(value).replace("Z", "+00:00")).astimezone(timezone.utc)


def _feature_vector(**values: float) -> tuple[float, ...]:
    row = np.zeros(len(FEATURE_ORDER), dtype=np.float64)
    indices = {name: index for index, name in enumerate(FEATURE_ORDER)}
    for name, value in values.items():
        if name in indices:
            row[indices[name]] = float(value)
    return tuple(float(value) for value in row)


def lanl_host_event(record: dict[str, Any], index: int, *, evidence_id: str = "LANL-WLS-SUBSET") -> SequenceEvent:
    """Normalize one LANL Unified Host and Network host-event JSON record."""
    event_id = int(record.get("EventID") or 0)
    status = str(record.get("Status") or "").lower()
    failed = event_id == 4625 or (bool(status) and status != "0x0")
    successful = event_id in {4624, 4647, 4768, 4769, 4770, 4776} and not failed
    authentication = event_id in {4624, 4625, 4634, 4647, 4648, 4672, 4768, 4769, 4770, 4774, 4776}
    system = event_id in {4608, 4609, 1100}
    event_type = "AUTHENTICATION" if authentication else ("SYSTEM_AVAILABILITY" if system else "OTHER")
    feature = _feature_vector(
        category_authentication=float(authentication),
        category_system=float(system),
        username_present=float(bool(record.get("UserName"))),
        hostname_present=float(bool(record.get("Computer") or record.get("LogHost"))),
        authentication_failure_indicator=float(failed),
        authentication_success_indicator=float(successful),
        availability_failure_indicator=float(event_id in {4609, 1100}),
    )
    return SequenceEvent(
        event_id=f"LANL-{index:08d}",
        timestamp=_timestamp(record.get("Time", index)),
        base_features=feature,
        event_type=event_type,
        actor=str(record.get("UserName") or record.get("SubjectUserName") or "") or None,
        host=str(record.get("Computer") or record.get("LogHost") or "") or None,
        source=str(record.get("Source") or "") or None,
        destination=str(record.get("Destination") or record.get("Computer") or "") or None,
        session=str(record.get("LogonID") or record.get("SubjectLogonID") or "") or None,
        evidence_id=evidence_id,
        provenance={"adapter": "LANL_UNIFIED_HOST_V1", "event_id": event_id},
    )


def juice_shop_event(record: dict[str, Any], index: int, *, evidence_id: str = "JUICE-SHOP-LIVE") -> SequenceEvent:
    method = str(record.get("method") or "GET").upper()
    path = str(record.get("path") or "/")
    status = int(record.get("status") or 0)
    lower = path.lower()
    authentication = "login" in lower or "user" in lower and method == "POST"
    failed = authentication and status >= 400
    event_type = "AUTHENTICATION" if authentication else "NETWORK"
    feature = _feature_vector(
        category_authentication=float(authentication),
        category_network=float(not authentication),
        username_present=float(bool(record.get("actor"))),
        ip_address_present=float(bool(record.get("source"))),
        authentication_failure_indicator=float(failed),
        authentication_success_indicator=float(authentication and 200 <= status < 300),
        connection_blocked_indicator=float(status in {401, 403, 429}),
        same_source_system_events_10m=float(record.get("ordinal_in_session", 0)),
    )
    return SequenceEvent(
        event_id=f"JUICE-{index:06d}",
        timestamp=_timestamp(record["timestamp"]),
        base_features=feature,
        event_type=event_type,
        actor=str(record.get("actor") or "") or None,
        host="juice-shop-local",
        source=str(record.get("source") or "127.0.0.1") or None,
        destination="127.0.0.1:3000",
        session=str(record.get("session_id") or "") or None,
        evidence_id=evidence_id,
        case_id=str(record.get("case_id") or "JUICE-SHOP-UNSEEN"),
        resource=path,
        provenance={"adapter": "OWASP_JUICE_SHOP_V1", "method": method, "status": status},
    )


def meridian_event(record: dict[str, Any], index: int) -> SequenceEvent:
    supplied = record.get("features") or record.get("base_features") or {}
    if isinstance(supplied, dict):
        base = tuple(float(supplied.get(name, 0.0)) for name in FEATURE_ORDER)
    else:
        base = tuple(float(value) for value in supplied)
    category = str(record.get("event_category") or "Other").lower()
    mapping = {
        "authentication": "AUTHENTICATION",
        "network": "NETWORK",
        "ehr access": "EHR_ACCESS",
        "file activity": "FILE_ACTIVITY",
        "medical device": "DEVICE_CONFIGURATION",
        "configuration change": "DEVICE_CONFIGURATION",
        "system": "SYSTEM_AVAILABILITY",
    }
    return SequenceEvent(
        event_id=str(record.get("event_id") or record.get("event_number") or f"MERIDIAN-{index:06d}"),
        timestamp=_timestamp(record.get("timestamp") or record.get("event_timestamp")),
        base_features=base,
        event_type=mapping.get(category, "OTHER"),
        actor=record.get("username") or record.get("actor"),
        host=record.get("hostname"),
        source=record.get("ip_address") or record.get("source"),
        destination=record.get("destination"),
        device=record.get("device_id"),
        session=record.get("session_id"),
        evidence_id=str(record.get("evidence_id") or "") or None,
        case_id=str(record.get("case_id") or "") or None,
        resource=record.get("resource"),
        provenance={"adapter": "MERIDIAN_V1"},
    )


def load_lanl_json_lines(lines: Iterable[str], *, limit: int | None = None) -> list[SequenceEvent]:
    events = []
    for index, line in enumerate(lines):
        if limit is not None and len(events) >= limit:
            break
        stripped = line.strip()
        if not stripped:
            continue
        events.append(lanl_host_event(json.loads(stripped), index))
    return events


def context_fingerprint(events: Iterable[SequenceEvent]) -> str:
    canonical = [
        {
            "event_id": event.event_id,
            "timestamp": event.timestamp.isoformat(),
            "actor": event.actor,
            "host": event.host,
            "source": event.source,
            "destination": event.destination,
            "device": event.device,
            "session": event.session,
            "evidence_id": event.evidence_id,
        }
        for event in events
    ]
    return sha256(json.dumps(canonical, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()
