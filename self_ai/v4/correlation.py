"""Temporal sequence construction and incident-correlation policy."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from typing import Iterable

import numpy as np

from .adapters import SequenceEvent, context_fingerprint
from .contracts import DEFAULT_WINDOW_SECONDS, EVENT_TYPES, FEATURE_COUNT, SEQUENCE_LENGTH


@dataclass(frozen=True)
class BuiltSequence:
    events: tuple[SequenceEvent, ...]
    features: np.ndarray
    mask: np.ndarray
    fingerprint: str
    important_transitions: tuple[str, ...]


def _shared_relationship(left: SequenceEvent, right: SequenceEvent) -> bool:
    pairs = (
        (left.actor, right.actor),
        (left.source, right.source),
        (left.destination, right.destination),
        (left.host, right.host),
        (left.device, right.device),
        (left.session, right.session),
    )
    return any(a and b and a == b for a, b in pairs)


def _transition_labels(events: list[SequenceEvent]) -> tuple[str, ...]:
    labels = []
    for left, right in zip(events, events[1:]):
        delta = (right.timestamp - left.timestamp).total_seconds()
        if left.event_type != right.event_type:
            labels.append(f"{left.event_type}->{right.event_type} in {int(delta)}s")
        elif delta <= 60:
            labels.append(f"repeated {right.event_type} in {int(delta)}s")
    return tuple(labels[:12])


def events_to_tensor(events: Iterable[SequenceEvent], maximum_events: int = SEQUENCE_LENGTH) -> tuple[np.ndarray, np.ndarray]:
    ordered = sorted(events, key=lambda event: (event.timestamp, event.event_id))[-maximum_events:]
    matrix = np.zeros((maximum_events, FEATURE_COUNT), dtype=np.float32)
    mask = np.zeros(maximum_events, dtype=np.float32)
    type_start = 42
    previous: SequenceEvent | None = None
    for index, event in enumerate(ordered):
        matrix[index, :41] = np.asarray(event.base_features, dtype=np.float32)
        delta = 0.0 if previous is None else max(0.0, (event.timestamp - previous.timestamp).total_seconds())
        matrix[index, 41] = np.log1p(min(delta, 900.0)) / np.log1p(900.0)
        matrix[index, type_start + EVENT_TYPES.index(event.event_type)] = 1.0
        if previous is not None:
            matrix[index, -4:] = (
                float(bool(event.actor and event.actor == previous.actor)),
                float(bool(event.host and event.host == previous.host)),
                float(bool(event.source and event.source == previous.source)),
                float(bool(event.session and event.session == previous.session)),
            )
        mask[index] = 1.0
        previous = event
    return matrix, mask


def build_sequences(
    events: Iterable[SequenceEvent],
    *,
    window_seconds: int = DEFAULT_WINDOW_SECONDS,
    maximum_events: int = SEQUENCE_LENGTH,
) -> list[BuiltSequence]:
    ordered = sorted(events, key=lambda event: (event.timestamp, event.event_id))
    if not ordered:
        return []
    groups: list[list[SequenceEvent]] = []
    for event in ordered:
        eligible: list[tuple[float, list[SequenceEvent]]] = []
        for group in groups:
            delta = (event.timestamp - group[-1].timestamp).total_seconds()
            if 0 <= delta <= window_seconds and any(_shared_relationship(event, prior) for prior in group[-8:]):
                eligible.append((delta, group))
        if eligible:
            eligible.sort(key=lambda item: item[0])
            eligible[0][1].append(event)
        else:
            groups.append([event])

    built = []
    for group in groups:
        for start in range(0, len(group), maximum_events):
            chunk = group[start:start + maximum_events]
            features, mask = events_to_tensor(chunk, maximum_events)
            built.append(
                BuiltSequence(
                    events=tuple(chunk),
                    features=features,
                    mask=mask,
                    fingerprint=context_fingerprint(chunk),
                    important_transitions=_transition_labels(chunk),
                )
            )
    return built


def false_merge_prevention_example() -> list[BuiltSequence]:
    """Reference benign sequence: wide gaps and unrelated identities stay split."""
    from datetime import datetime, timezone

    base = (0.0,) * 41
    start = datetime(2026, 1, 1, 9, 1, tzinfo=timezone.utc)
    events = (
        SequenceEvent("e1", start, base, "AUTHENTICATION", actor="u1", host="h1"),
        SequenceEvent("e2", start + timedelta(minutes=1), base, "AUTHENTICATION", actor="u1", host="h1"),
        SequenceEvent("e3", start + timedelta(minutes=89), base, "EHR_ACCESS", actor="u2", host="h2"),
        SequenceEvent("e4", start + timedelta(minutes=309), base, "NETWORK", actor="u3", host="h3"),
    )
    return build_sequences(events)
