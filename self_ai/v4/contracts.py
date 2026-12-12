"""Frozen development contracts for MFAI-Core v4 sequence research."""

from __future__ import annotations

from self_ai.v3.feature_contract import FEATURE_ORDER as V3_FEATURE_ORDER
from self_ai.v3.feature_contract import LABELS

MODEL_NAME = "MFAI-Core v4 Sequence Intelligence"
MODEL_VERSION = "4.0.0-research"

EVENT_TYPES = (
    "AUTHENTICATION",
    "NETWORK",
    "EHR_ACCESS",
    "FILE_ACTIVITY",
    "DEVICE_CONFIGURATION",
    "SYSTEM_AVAILABILITY",
    "OTHER",
)
CONTEXT_FEATURES = (
    "same_actor_context",
    "same_host_context",
    "same_source_context",
    "same_session_context",
)
INPUT_FEATURES = tuple(V3_FEATURE_ORDER) + ("log_time_delta_seconds",) + tuple(
    f"event_type_{name.lower()}" for name in EVENT_TYPES
) + CONTEXT_FEATURES

CORRELATION_STATES = (
    "NO_CORRELATED_ATTACK",
    "POSSIBLE_ATTACK_CHAIN",
    "CORRELATED_ATTACK_CHAIN",
)
MEMBERSHIP_STATES = ("NO", "UNCERTAIN", "YES")

SEQUENCE_LENGTH = 32
DEFAULT_WINDOW_SECONDS = 15 * 60
FEATURE_COUNT = len(INPUT_FEATURES)

assert len(V3_FEATURE_ORDER) == 41
assert FEATURE_COUNT == 53
assert len(LABELS) == 7
