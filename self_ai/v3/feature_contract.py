"""MFAI-Core v3 causal, runtime-computable feature contract.

Truth labels are never inputs.  Dataset group keys are used only as the
development equivalent of a runtime case identifier so temporal context never
crosses an investigation boundary.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from typing import Any, Iterable


VERSION = "3.0.0"
LABELS = (
    "NORMAL", "AUTHENTICATION_ANOMALY", "NETWORK_ANOMALY",
    "SUSPICIOUS_EHR_ACCESS", "FILE_RANSOMWARE_ACTIVITY",
    "MEDICAL_DEVICE_CONFIGURATION_ACTIVITY", "SYSTEM_AVAILABILITY_INCIDENT",
)

REMOVED_FEATURES = (
    "actor_present", "category_malware", "category_other", "severity_critical",
    "severity_unknown", "timestamp_missing", "severity_informational",
    "severity_low", "severity_medium", "severity_high", "ip_is_private",
)

BASE_FEATURES = (
    "hour_sin", "hour_cos", "weekday_sin", "weekday_cos", "after_hours", "weekend",
    "category_authentication", "category_network", "category_file_activity",
    "category_medical_device", "category_ehr_access", "category_system",
    "category_configuration_change", "username_present", "ip_address_present",
    "hostname_present", "device_id_present", "authentication_failure_indicator",
    "authentication_success_indicator", "connection_blocked_indicator",
    "scheduled_authorized_context", "configuration_change_indicator",
    "availability_failure_indicator", "same_identity_auth_failures_15m",
    "same_ip_network_events_10m", "distinct_hostnames_same_ip_10m",
    "ehr_access_events_same_identity_10m", "file_change_events_same_host_5m",
    "same_source_system_events_10m",
)

CONTEXT_FEATURES = (
    "events_same_identity_1m", "events_same_identity_15m",
    "distinct_ips_same_identity_15m", "events_same_host_5m",
    "distinct_categories_same_host_15m", "events_same_ip_5m",
    "device_changes_same_device_30m", "source_diversity_related_15m",
    "prior_auth_failure_then_current_network_30m",
    "prior_auth_or_network_then_file_30m", "recent_system_failures_15m",
    "first_seen_identity_ip",
)

FEATURE_ORDER = BASE_FEATURES + CONTEXT_FEATURES
COUNT_FEATURES = (
    "same_identity_auth_failures_15m", "same_ip_network_events_10m",
    "distinct_hostnames_same_ip_10m", "ehr_access_events_same_identity_10m",
    "file_change_events_same_host_5m", "same_source_system_events_10m",
    "events_same_identity_1m", "events_same_identity_15m",
    "distinct_ips_same_identity_15m", "events_same_host_5m",
    "distinct_categories_same_host_15m", "events_same_ip_5m",
    "device_changes_same_device_30m", "source_diversity_related_15m",
    "recent_system_failures_15m",
)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _time(value: object) -> datetime:
    if not value:
        return datetime(1970, 1, 1, tzinfo=timezone.utc)
    return datetime.fromisoformat(str(value).replace("Z", "+00:00"))


def _text(obs: dict[str, Any]) -> str:
    return " ".join(str(obs.get(k) or "") for k in ("description", "event_action", "event_category")).lower()


def _scheduled_context(obs: dict[str, Any]) -> int:
    text = _text(obs)
    positive = ("scheduled", "approved", "authorized", "routine", "planned", "maintenance window", "service window")
    negation = ("outside", "without", "unexpected", "unregistered", "unapproved", "unauthorized", "not scheduled")
    return int(any(word in text for word in positive) and not any(word in text for word in negation))


def _availability_failure(obs: dict[str, Any], scheduled: int) -> int:
    text = _text(obs)
    action = str(obs.get("event_action") or "").lower()
    category = str(obs.get("event_category") or "").lower()
    failure_actions = {
        "service_unavailable", "application_failure", "database_unavailable",
        "gateway_unavailable", "service_failure", "system_failure", "outage",
        "dependency_failure", "application_crash",
    }
    failure_terms = ("unavailable", "outage", "failure", "failed", "crash", "dependency loss")
    return int(category == "system" and not scheduled and (action in failure_actions or any(x in text for x in failure_terms)))


def _within(now: datetime, then: datetime, minutes: int) -> bool:
    seconds = (now - then).total_seconds()
    return 0 <= seconds <= minutes * 60


def build_feature_records(rows: list[dict], case_keys: Iterable[str]) -> list[dict]:
    """Build vectors without consulting any target label or future event."""
    keys = list(case_keys)
    if len(rows) != len(keys):
        raise ValueError("case-key and feature-row counts differ")
    grouped: dict[str, list[int]] = defaultdict(list)
    for index, key in enumerate(keys):
        grouped[str(key)].append(index)
    output: list[dict | None] = [None] * len(rows)
    for case_key, indices in grouped.items():
        ordered = sorted(indices, key=lambda i: (_time(rows[i]["observable"].get("event_timestamp")), rows[i]["sample_id"]))
        history: list[tuple[datetime, dict[str, Any]]] = []
        seen_identity_ip: set[tuple[str, str]] = set()
        for index in ordered:
            row = rows[index]; obs = row["observable"]; current = _time(obs.get("event_timestamp"))
            identity = str(obs.get("username") or obs.get("actor") or "")
            host = str(obs.get("hostname") or ""); ip = str(obs.get("ip_address") or "")
            device = str(obs.get("device_id") or ""); source = str(obs.get("source_system") or "")
            category = str(obs.get("event_category") or "").lower(); action = str(obs.get("event_action") or "").lower()
            prior30 = [(t, o) for t, o in history if _within(current, t, 30)]
            same_identity_1 = [(t, o) for t, o in prior30 if identity and str(o.get("username") or o.get("actor") or "") == identity and _within(current, t, 1)]
            same_identity_15 = [(t, o) for t, o in prior30 if identity and str(o.get("username") or o.get("actor") or "") == identity and _within(current, t, 15)]
            same_host_15 = [(t, o) for t, o in prior30 if host and str(o.get("hostname") or "") == host and _within(current, t, 15)]
            same_host_5 = [(t, o) for t, o in same_host_15 if _within(current, t, 5)]
            same_ip_5 = [(t, o) for t, o in prior30 if ip and str(o.get("ip_address") or "") == ip and _within(current, t, 5)]
            same_device_30 = [(t, o) for t, o in prior30 if device and str(o.get("device_id") or "") == device]
            related15 = [(t, o) for t, o in prior30 if _within(current, t, 15) and ((identity and str(o.get("username") or o.get("actor") or "") == identity) or (host and str(o.get("hostname") or "") == host) or (ip and str(o.get("ip_address") or "") == ip))]
            auth_failure = any(str(o.get("event_action") or "").lower() in {"login_failed", "authentication_failed", "access_denied"} or "failed login" in _text(o) for _, o in prior30)
            auth_or_network = any(str(o.get("event_category") or "").lower() in {"authentication", "network"} for _, o in prior30)
            recent_system = sum(1 for t, o in prior30 if _within(current, t, 15) and str(o.get("event_category") or "").lower() == "system" and _availability_failure(o, _scheduled_context(o)))
            scheduled = _scheduled_context(obs)
            vector = {name: float(row["features"][name]) for name in BASE_FEATURES if name not in {"scheduled_authorized_context", "availability_failure_indicator"}}
            vector["scheduled_authorized_context"] = scheduled
            vector["availability_failure_indicator"] = _availability_failure(obs, scheduled)
            pair = (identity, ip)
            vector.update({
                "events_same_identity_1m": len(same_identity_1),
                "events_same_identity_15m": len(same_identity_15),
                "distinct_ips_same_identity_15m": len({str(o.get("ip_address") or "") for _, o in same_identity_15 if o.get("ip_address")}),
                "events_same_host_5m": len(same_host_5),
                "distinct_categories_same_host_15m": len({str(o.get("event_category") or "").lower() for _, o in same_host_15}),
                "events_same_ip_5m": len(same_ip_5),
                "device_changes_same_device_30m": sum(1 for _, o in same_device_30 if str(o.get("event_action") or "").lower() in {"setting_changed", "configuration_changed", "parameter_changed", "firmware_updated"}),
                "source_diversity_related_15m": len({str(o.get("source_system") or "") for _, o in related15 if o.get("source_system")}),
                "prior_auth_failure_then_current_network_30m": int(category == "network" and auth_failure),
                "prior_auth_or_network_then_file_30m": int(category == "file activity" and auth_or_network),
                "recent_system_failures_15m": recent_system,
                "first_seen_identity_ip": int(bool(identity and ip) and pair not in seen_identity_ip),
            })
            if tuple(vector) != FEATURE_ORDER:
                vector = {name: vector[name] for name in FEATURE_ORDER}
            if identity and ip:
                seen_identity_ip.add(pair)
            history.append((current, obs))
            output[index] = {"sample_id": row["sample_id"], "case_context": case_key, "features": vector}
    return [record for record in output if record is not None]


def contract() -> dict[str, Any]:
    return {
        "version": VERSION, "feature_count": len(FEATURE_ORDER),
        "ordered_features": list(FEATURE_ORDER), "count_features": list(COUNT_FEATURES),
        "removed_candidate_features": list(REMOVED_FEATURES),
        "truth_fields_used": [], "future_events_used": False,
        "case_boundary": "runtime case_id; Dataset v3 group_key is development-only analogue",
        "missing_value_policy": "missing identities do not join context; scalar source values default to governed candidate values",
        "availability_correction": "positive scheduled context required and negations override authorization",
    }


def write_contract(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(contract(), indent=2, sort_keys=True) + "\n", encoding="utf-8")

