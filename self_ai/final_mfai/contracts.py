"""Contracts for the final MFAI correction artifact."""

from __future__ import annotations

from self_ai.v4_1.contracts import ACTIVE_FEATURES


MODEL_NAME = "MFAI-Core Final Cross-Domain Sequence Intelligence"
MODEL_VERSION = "final-correction-1"
FEATURE_COUNT = len(ACTIVE_FEATURES)
DOMAINS = ("MERIDIAN", "LANL", "JUICE")
SEQUENCE_LENGTH = 32

FEATURE_GROUPS = {
    "all_39": tuple(ACTIVE_FEATURES),
    "without_same_session": tuple(name for name in ACTIVE_FEATURES if name != "same_session_context"),
    "without_event_density": tuple(
        name for name in ACTIVE_FEATURES if not name.startswith("events_same_")
    ),
    "without_authentication_indicators": tuple(
        name
        for name in ACTIVE_FEATURES
        if name not in {"authentication_success_indicator", "authentication_failure_indicator"}
    ),
    "without_source_context": tuple(name for name in ACTIVE_FEATURES if name != "same_source_context"),
    "without_host_activity": tuple(
        name
        for name in ACTIVE_FEATURES
        if name not in {"events_same_host_5m", "distinct_categories_same_host_15m", "same_host_context"}
    ),
    "without_identity_activity": tuple(
        name
        for name in ACTIVE_FEATURES
        if name not in {"events_same_identity_1m", "events_same_identity_15m", "same_actor_context"}
    ),
    "without_ip_activity": tuple(
        name for name in ACTIVE_FEATURES if name not in {"events_same_ip_5m", "same_source_context"}
    ),
    "without_time_delta": tuple(name for name in ACTIVE_FEATURES if name != "log_time_delta_seconds"),
    "without_healthcare_categories": tuple(
        name
        for name in ACTIVE_FEATURES
        if name
        not in {
            "category_medical_device",
            "category_ehr_access",
            "category_configuration_change",
            "event_type_ehr_access",
            "event_type_device_configuration",
        }
    ),
}

FINAL_SEEDS = {
    "development_hard_normal": 5_101_101,
    "correlation_development": 5_101_202,
    "meridian_final": 5_101_909,
    "juice_final": 5_101_919,
}
