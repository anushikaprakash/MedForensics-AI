"""Multi-signal event-link graph used by the final correlation correction."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np

from self_ai.v4_1.contracts import ACTIVE_FEATURES


INDEX = {name: ACTIVE_FEATURES.index(name) for name in ACTIVE_FEATURES}
CATEGORY_NAMES = (
    "event_type_authentication",
    "event_type_network",
    "event_type_ehr_access",
    "event_type_file_activity",
    "event_type_device_configuration",
    "event_type_system_availability",
    "event_type_other",
)
CATEGORY_INDEX = tuple(INDEX[name] for name in CATEGORY_NAMES)


@dataclass(frozen=True)
class LinkPolicy:
    window_minutes: int = 15
    maximum_events: int = 32
    pair_threshold: float = 0.42
    weights: tuple[float, ...] = (0.12, 0.15, 0.12, 0.12, 0.15, 0.10, 0.12, 0.12)


def _category(row: np.ndarray) -> int:
    values = row[list(CATEGORY_INDEX)]
    return int(np.argmax(values)) if np.any(values > 0.0) else 6


def _causal_compatibility(left: int, right: int) -> float:
    allowed = {
        0: {0, 1, 2, 3},
        1: {1, 2, 3, 5},
        2: {1, 2, 3},
        3: {1, 3, 5},
        4: {1, 4, 5},
        5: {0, 1, 5},
        6: {0, 1, 2, 3, 4, 5, 6},
    }
    return float(right in allowed[left])


def pair_relationship(left: np.ndarray, right: np.ndarray, policy: LinkPolicy) -> tuple[float, dict[str, float]]:
    temporal = float(np.clip(1.0 - right[INDEX["log_time_delta_seconds"]] * 15.0 / policy.window_minutes, 0.0, 1.0))
    actor = float(max(left[INDEX["same_actor_context"]], right[INDEX["same_actor_context"]]))
    host = float(max(left[INDEX["same_host_context"]], right[INDEX["same_host_context"]]))
    source = float(max(left[INDEX["same_source_context"]], right[INDEX["same_source_context"]]))
    session = float(max(left[INDEX["same_session_context"]], right[INDEX["same_session_context"]]))
    resource_proxy = float(min(1.0, max(host * session, source * session)))
    category = float(_category(left) == _category(right))
    causal = _causal_compatibility(_category(left), _category(right))
    signals = np.asarray((temporal, actor, host, source, session, resource_proxy, category, causal))
    score = float(np.dot(signals, np.asarray(policy.weights)))
    return score, {
        "temporal_proximity": temporal,
        "identity_overlap": actor,
        "host_overlap": host,
        "source_overlap": source,
        "session_overlap": session,
        "resource_proxy": resource_proxy,
        "event_category_compatibility": category,
        "causal_order": causal,
    }


def graph_features(
    features: np.ndarray,
    mask: np.ndarray,
    suspicious_probability: np.ndarray,
    policy: LinkPolicy,
) -> tuple[np.ndarray, list[dict[str, Any]]]:
    values = np.asarray(features, dtype=np.float64)
    active = np.asarray(mask, dtype=np.float64)
    rows: list[list[float]] = []
    diagnostics: list[dict[str, Any]] = []
    for sequence_index in range(values.shape[0]):
        length = min(int(active[sequence_index].sum()), policy.maximum_events)
        sequence = values[sequence_index, :length]
        scores: list[float] = []
        components = list(range(length))

        def find(node: int) -> int:
            while components[node] != node:
                components[node] = components[components[node]]
                node = components[node]
            return node

        links = []
        bridge_count = 0
        for event_index in range(max(0, length - 1)):
            score, signals = pair_relationship(sequence[event_index], sequence[event_index + 1], policy)
            scores.append(score)
            linked = score >= policy.pair_threshold
            if linked:
                left_root, right_root = find(event_index), find(event_index + 1)
                components[right_root] = left_root
            links.append({"left": event_index, "right": event_index + 1, "score": score, "linked": linked, **signals})
        for event_index in range(max(0, length - 2)):
            first = sequence[event_index]
            bridge = sequence[event_index + 1]
            third = sequence[event_index + 2]
            auth_fail = first[INDEX["authentication_failure_indicator"]] > 0.5
            auth_success = bridge[INDEX["authentication_success_indicator"]] > 0.5
            later_activity = _category(third) in {1, 2, 3}
            shared = max(
                bridge[INDEX["same_actor_context"]],
                bridge[INDEX["same_session_context"]],
                bridge[INDEX["same_source_context"]],
            )
            if auth_fail and auth_success and later_activity and shared > 0.0:
                bridge_count += 1
                left_root, right_root = find(event_index), find(event_index + 2)
                components[right_root] = left_root
        sizes: dict[int, int] = {}
        for node in range(length):
            root = find(node)
            sizes[root] = sizes.get(root, 0) + 1
        ordered = sorted(scores, reverse=True)
        row = [
            float(max(scores, default=0.0)),
            float(np.mean(ordered[:3])) if ordered else 0.0,
            float(np.mean(scores)) if scores else 0.0,
            float(np.mean([item["identity_overlap"] for item in links])) if links else 0.0,
            float(np.mean([item["host_overlap"] for item in links])) if links else 0.0,
            float(np.mean([item["source_overlap"] for item in links])) if links else 0.0,
            float(np.mean([item["session_overlap"] for item in links])) if links else 0.0,
            float(np.mean([item["causal_order"] for item in links])) if links else 0.0,
            float(bridge_count > 0),
            float(max(sizes.values(), default=1) / max(1, length)),
            float(length / policy.maximum_events),
            float(suspicious_probability[sequence_index]),
        ]
        rows.append(row)
        diagnostics.append(
            {
                "links": links,
                "bridge_events": bridge_count,
                "component_sizes": sorted(sizes.values(), reverse=True),
                "sequence_length": length,
            }
        )
    return np.asarray(rows, dtype=np.float64), diagnostics
