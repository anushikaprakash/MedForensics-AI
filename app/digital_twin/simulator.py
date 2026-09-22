"""Fast simulated-clock mechanics with no wall-clock sleeping."""

from datetime import datetime, timezone


SPEED_STEPS = {"1x": 1, "5x": 5, "10x": 10, "50x": 50, "100x": 100}


def events_per_step(speed: str, remaining: int) -> int:
    if speed == "Instant":
        return remaining
    return min(SPEED_STEPS[speed], remaining)


def apply_clock_step(session, records: list[dict]) -> list[dict]:
    """Select the next deterministic slice and update only simulated clock state."""

    start = session.generated_event_count
    count = events_per_step(session.speed_multiplier, max(0, len(records) - start))
    selected = records[start:start + count]
    session.generated_event_count += len(selected)
    if selected:
        session.current_simulated_time = selected[-1]["simulated_timestamp"] or session.current_simulated_time
    if session.generated_event_count >= len(records):
        session.status = "Completed"
        session.completed_at = datetime.now(timezone.utc)
    else:
        session.status = "Running"
    return selected

