"""Transparent organizational grouping and related-event explanations."""

from datetime import timedelta


GROUPS = {
    "Authentication": "Authentication Activity",
    "Network": "Network Activity",
    "EHR Access": "EHR Activity",
    "File Activity": "File Activity",
    "Medical Device": "Medical Device Activity",
    "Malware": "Malware Activity",
    "System": "System Availability",
    "Configuration Change": "System Availability",
}


def group_for(event):
    return GROUPS.get(event.event_category, "Other")


def related_reason(event, previous_events, window_minutes=5):
    """Explain the nearest earlier deterministic similarity, if one exists."""
    candidates = []
    for other in previous_events:
        shared = []
        for field, label in (("username", "username"), ("ip_address", "IP address"),
                             ("hostname", "hostname"), ("device_id", "device ID"),
                             ("source_system", "source system")):
            value = getattr(event, field)
            if value and value == getattr(other, field):
                shared.append(f"{label} {value}")
        if not shared:
            continue
        delta = None
        if event.event_timestamp and other.event_timestamp:
            try:
                delta = abs(event.event_timestamp - other.event_timestamp)
            except TypeError:
                continue
            if delta > timedelta(minutes=window_minutes):
                continue
        candidates.append((other.id, shared, delta))
    if not candidates:
        return None
    other_id, shared, delta = candidates[-1]
    timing = ""
    if delta is not None:
        timing = f" within {int(delta.total_seconds() // 60)} minute(s)"
    return f"Related to event ID {other_id} because both use {', '.join(shared)}{timing}."
