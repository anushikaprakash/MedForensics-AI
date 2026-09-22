"""Strict validation for the versioned Phase 14 integration contracts."""

from __future__ import annotations

import json
from pathlib import Path


MFAI_LABELS = frozenset(
    {
        "NORMAL",
        "AUTHENTICATION_ANOMALY",
        "NETWORK_ANOMALY",
        "SUSPICIOUS_EHR_ACCESS",
        "FILE_RANSOMWARE_ACTIVITY",
        "MEDICAL_DEVICE_CONFIGURATION_ACTIVITY",
        "SYSTEM_AVAILABILITY_INCIDENT",
    }
)


class IntegrationError(ValueError):
    """Base class for a controlled Phase 14 refusal."""


class IntegrationConfigurationError(IntegrationError):
    """A versioned integration contract is missing or unsafe."""


class IntegrationInputError(IntegrationError):
    """A MedForensics object cannot be safely adapted."""


class IntegrationContextError(IntegrationError):
    """Context would cross scope, use future data, or use an unsafe time."""


def _read_object(path: str | Path, *, name: str) -> dict:
    try:
        value = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise IntegrationConfigurationError(f"{name} is missing or malformed") from exc
    if not isinstance(value, dict):
        raise IntegrationConfigurationError(f"{name} must be a JSON object")
    return value


def read_integration_config(path: str | Path) -> dict:
    value = _read_object(path, name="integration configuration")
    required = {
        "integration_version",
        "result_schema_version",
        "comparison_mapping_version",
        "mfai_enabled_default",
        "strict_model_integrity",
        "failure_isolation",
        "context_scope",
        "max_context_minutes",
        "naive_timestamp_policy",
        "audit_enabled",
        "ai_can_override_rules",
        "ai_can_create_verified_claims",
        "ai_can_modify_evidence",
        "persist_results",
        "ui_integration",
        "training_allowed",
        "preprocessing_refit_allowed",
        "locked_test_inference_allowed",
    }
    if not required.issubset(value):
        raise IntegrationConfigurationError("integration configuration is incomplete")
    if value["integration_version"] != "1.0.0" or value["result_schema_version"] != "1.0.0":
        raise IntegrationConfigurationError("integration contract version is unsupported")
    if value["mfai_enabled_default"] is not False:
        raise IntegrationConfigurationError("MFAI must default to disabled")
    if value["strict_model_integrity"] is not True or value["failure_isolation"] is not True:
        raise IntegrationConfigurationError("integrity and failure isolation must remain enabled")
    if value["context_scope"] != "same_case_and_evidence":
        raise IntegrationConfigurationError("integration context scope is unsafe")
    if value["naive_timestamp_policy"] != "assume_utc_unless_status_unresolved":
        raise IntegrationConfigurationError("naive timestamp policy is unsupported")
    minutes = value["max_context_minutes"]
    if isinstance(minutes, bool) or not isinstance(minutes, int) or not 0 <= minutes <= 15:
        raise IntegrationConfigurationError("context window must be an integer from 0 to 15 minutes")
    required_false = (
        "ai_can_override_rules",
        "ai_can_create_verified_claims",
        "ai_can_modify_evidence",
        "persist_results",
        "ui_integration",
        "training_allowed",
        "preprocessing_refit_allowed",
        "locked_test_inference_allowed",
    )
    if value["audit_enabled"] is not True or any(value[name] is not False for name in required_false):
        raise IntegrationConfigurationError("integration safety controls were weakened")
    return value


def read_mapping_config(path: str | Path, *, expected_version: str = "1.0.0") -> dict:
    value = _read_object(path, name="deterministic-to-MFAI mapping")
    required = {
        "mapping_version",
        "label_map_version",
        "mappings",
        "unmapped_policy",
        "agreement_is_accuracy",
    }
    if not required.issubset(value):
        raise IntegrationConfigurationError("mapping configuration is incomplete")
    if value["mapping_version"] != expected_version or value["label_map_version"] != "1.0.0":
        raise IntegrationConfigurationError("mapping or label-map version is incompatible")
    if value["unmapped_policy"] != "NOT_COMPARABLE" or value["agreement_is_accuracy"] is not False:
        raise IntegrationConfigurationError("mapping comparison policy is unsafe")
    mappings = value["mappings"]
    if not isinstance(mappings, list) or not mappings:
        raise IntegrationConfigurationError("mapping list must be non-empty")
    seen: set[tuple[str, str]] = set()
    for item in mappings:
        if not isinstance(item, dict) or not {
            "rule_id",
            "rule_version",
            "mfai_class",
            "rationale",
        }.issubset(item):
            raise IntegrationConfigurationError("mapping entry is incomplete")
        key = (item["rule_id"], item["rule_version"])
        if not all(isinstance(part, str) and part for part in key):
            raise IntegrationConfigurationError("mapping rule identity is invalid")
        if key in seen:
            raise IntegrationConfigurationError("mapping rule identity is duplicated")
        if item["mfai_class"] not in MFAI_LABELS or not isinstance(item["rationale"], str):
            raise IntegrationConfigurationError("mapping entry has an invalid class or rationale")
        seen.add(key)
    return value
