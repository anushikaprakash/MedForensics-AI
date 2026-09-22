"""Deterministic simulated-time replay with no wall-clock sleeping."""

from datetime import datetime

from .constants import REPLAY_SPEEDS


def ordered_replay_events(ground_truth):
    events = list(ground_truth.get("expected_events", []))
    return sorted(events, key=lambda item: (
        item.get("fields", {}).get("timestamp") is None,
        item.get("fields", {}).get("timestamp") or "",
        item["reference_key"],
    ))


def replay_snapshot(run, ground_truth):
    events = ordered_replay_events(ground_truth)
    position = min(run.replay_position, len(events))
    current = events[position - 1] if position else None
    received = {item["evidence_filename"] for item in events[:position]}
    return {
        "status": run.replay_status,
        "speed": run.replay_speed,
        "position": position,
        "total_events": len(events),
        "events_processed": position,
        "evidence_received": len(received),
        "current_simulated_time": current.get("fields", {}).get("timestamp") if current else None,
        "events": events[:position],
    }


def apply_replay_action(run, ground_truth, action, speed=None):
    events = ordered_replay_events(ground_truth)
    if speed is not None:
        if speed not in REPLAY_SPEEDS:
            raise ValueError("Unsupported replay speed.")
        run.replay_speed = speed
    if action == "reset":
        run.replay_status, run.replay_position, run.simulated_time = "Ready", 0, None
    elif action == "stop":
        run.replay_status = "Stopped"
    elif action == "pause" and run.replay_status == "Running":
        run.replay_status = "Paused"
    elif action in {"start", "resume"}:
        run.replay_status = "Running"
        step_count = len(events) if run.replay_speed == "Instant" else {"1x": 1, "10x": 10, "100x": 100}[run.replay_speed]
        run.replay_position = min(len(events), run.replay_position + step_count)
        if run.replay_position:
            value = events[run.replay_position - 1].get("fields", {}).get("timestamp")
            run.simulated_time = datetime.fromisoformat(value.replace("Z", "+00:00")) if value else run.simulated_time
        if run.replay_position >= len(events):
            run.replay_status = "Completed"
    else:
        raise ValueError("Replay action is not valid for the current state.")
    return replay_snapshot(run, ground_truth)

