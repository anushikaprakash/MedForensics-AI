"""Frozen contracts for MFAI-Core v4.1 domain-generalization research."""

from __future__ import annotations

from self_ai.v3.feature_contract import LABELS
from self_ai.v4.contracts import (
    CORRELATION_STATES,
    DEFAULT_WINDOW_SECONDS,
    INPUT_FEATURES as V4_INPUT_FEATURES,
    SEQUENCE_LENGTH,
)

MODEL_NAME = "MFAI-Core v4.1 Domain-Generalized Sequence Intelligence"
MODEL_VERSION = "4.1.0-research"

# Development ablation showed that clock conventions, presence/missingness,
# and raw identity/cardinality fields were the strongest source-domain
# signals.  The representation keeps bounded causal behavior, including
# temporal event counts that are transformed with one fixed semantic scale.
# It deliberately excludes absolute clock values, identity-presence flags,
# distinct identity/network cardinalities, first-seen identity/IP, and V3
# probabilities.  No fitted Meridian-only z-score transform is used.
ACTIVE_FEATURES = (
    "category_authentication",
    "category_network",
    "category_file_activity",
    "category_medical_device",
    "category_ehr_access",
    "category_system",
    "category_configuration_change",
    "authentication_failure_indicator",
    "authentication_success_indicator",
    "connection_blocked_indicator",
    "scheduled_authorized_context",
    "configuration_change_indicator",
    "availability_failure_indicator",
    "same_identity_auth_failures_15m",
    "same_ip_network_events_10m",
    "ehr_access_events_same_identity_10m",
    "file_change_events_same_host_5m",
    "same_source_system_events_10m",
    "events_same_identity_1m",
    "events_same_identity_15m",
    "events_same_host_5m",
    "distinct_categories_same_host_15m",
    "events_same_ip_5m",
    "device_changes_same_device_30m",
    "prior_auth_failure_then_current_network_30m",
    "prior_auth_or_network_then_file_30m",
    "recent_system_failures_15m",
    "log_time_delta_seconds",
    "event_type_authentication",
    "event_type_network",
    "event_type_ehr_access",
    "event_type_file_activity",
    "event_type_device_configuration",
    "event_type_system_availability",
    "event_type_other",
    "same_actor_context",
    "same_host_context",
    "same_source_context",
    "same_session_context",
)
ACTIVE_INDICES = tuple(V4_INPUT_FEATURES.index(name) for name in ACTIVE_FEATURES)
FEATURE_COUNT = len(ACTIVE_FEATURES)

OOD_STATES = ("IN_DISTRIBUTION", "LOW_CONFIDENCE", "OUT_OF_DISTRIBUTION")

assert FEATURE_COUNT == 39
assert len(LABELS) == 7

