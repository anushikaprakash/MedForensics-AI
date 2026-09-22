"""Deterministic event ordering and timestamp classification."""

from datetime import timezone


def timestamp_status(event):
    if event.event_timestamp is None:
        return "Missing"
    if event.parsing_status in ("No Timezone", "Estimated"):
        return event.parsing_status
    return "Confirmed"


def ordered_events(events):
    """Timestamped events first; unresolved events last, all with stable ID ties."""
    def comparable_time(event):
        value = event.event_timestamp
        if value is None:
            value = event.created_at
        if value.tzinfo is not None:
            value = value.astimezone(timezone.utc).replace(tzinfo=None)
        return value

    return sorted(
        events,
        key=lambda event: (
            event.event_timestamp is None,
            comparable_time(event),
            event.id,
        ),
    )


def event_label(event):
    value = (event.event_action or event.description or "").strip()
    if not value:
        return "Recorded forensic event"
    value = " ".join(value.split())
    return value if len(value) <= 157 else f"{value[:157].rstrip()}..."
