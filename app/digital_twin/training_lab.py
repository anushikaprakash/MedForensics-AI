"""Phase 4 deterministic Meridian dataset-lab scenario expansion.

This module creates only inert, fictional cybersecurity records.  It performs
no network activity, device control, model training, or locked-test access.
Scenario truth is returned separately from the observable records.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import hashlib
import random


DATASET_VERSION = "3.0.0"
GENERATOR_VERSION = "meridian-dataset-lab-3.0.0"
LABELS = (
    "NORMAL",
    "AUTHENTICATION_ANOMALY",
    "NETWORK_ANOMALY",
    "SUSPICIOUS_EHR_ACCESS",
    "FILE_RANSOMWARE_ACTIVITY",
    "MEDICAL_DEVICE_CONFIGURATION_ACTIVITY",
    "SYSTEM_AVAILABILITY_INCIDENT",
)

HOSPITAL_CATALOG = {
    "name": "Meridian Care Hospital Digital Twin",
    "departments": (
        "Emergency", "ICU", "General Ward", "Pharmacy", "Radiology",
        "Laboratory", "Administration", "Billing", "Records Department",
        "IT / SOC", "Biomedical Engineering",
    ),
    "roles": (
        "doctor", "nurse", "pharmacist", "laboratory staff",
        "radiology staff", "administrator", "billing staff",
        "records staff", "IT staff", "security analyst",
        "biomedical engineer", "service account",
    ),
    "systems": (
        "identity-service", "ehr-service", "file-service", "app-service",
        "pharmacy-service", "laboratory-service", "edge-firewall",
        "device-gateway", "workstation-fleet", "backup-service",
        "availability-monitor",
    ),
    "devices": (
        "infusion-pump-simulator", "bedside-monitor-simulator",
        "ventilator-simulator", "imaging-workstation-simulator",
    ),
    "synthetic_only": True,
    "clinical_control": False,
}

NORMAL_FAMILIES = (
    "routine-shift", "password-correction", "authorized-ehr-batch",
    "scheduled-backup", "approved-monitoring", "software-rollout",
    "biomedical-maintenance", "planned-service-window", "night-clinical-shift",
    "emergency-volume-surge", "ambiguous-single-observation",
    "conflicting-context-explained",
)

FAMILIES = {
    1: (
        "repeated-login-failures", "failure-then-success", "account-spread",
        "new-source-context", "service-identity-misuse", "privileged-context",
        "one-source-many-identities", "one-identity-many-sources",
    ),
    2: (
        "connection-sweep", "denied-connection-burst", "unusual-service-port",
        "unexpected-endpoint-pair", "periodic-connection-pattern", "dns-volume-pattern",
        "segment-boundary-access", "outbound-volume-pattern", "allowed-after-denials",
        "distributed-connection-attempts",
    ),
    3: (
        "record-volume-spike", "role-context-mismatch", "cross-department-access",
        "after-hours-record-activity", "broad-record-enumeration", "rapid-record-sequence",
        "unrelated-record-groups", "export-like-record-activity",
    ),
    4: (
        "rapid-file-writes", "extension-change-burst", "rename-volume",
        "directory-spread", "archive-access-sequence", "backup-store-access",
        "workstation-file-burst", "file-and-service-impact",
    ),
    5: (
        "unexpected-setting-change", "new-management-source", "outside-service-window",
        "repeated-setting-updates", "gateway-setting-change", "firmware-sequence",
        "parameter-change-sequence", "post-login-setting-change",
    ),
    6: (
        "service-unavailable", "application-failure", "resource-pressure",
        "unexpected-restart", "crash-recovery-cycle", "dependency-loss",
        "database-unavailable", "gateway-unavailable",
    ),
}

PARTITION_PLAN = {
    "train": {"anomaly_groups_per_class": 15, "normal_groups": 31},
    "validation": {"anomaly_groups_per_class": 4, "normal_groups": 8},
    "locked_test": {"anomaly_groups_per_class": 3, "normal_groups": 6},
    "robustness": {"anomaly_groups_per_class": 2, "normal_groups": 4},
}
RUN_SIZE = 200
ANOMALY_ROWS_PER_RUN = 160
NORMAL_ROWS_PER_ANOMALY_RUN = 40


@dataclass(frozen=True)
class PlannedRun:
    partition: str
    ordinal: int
    run_reference: str
    seed: int
    primary_label_id: int
    family_id: str
    variant_id: str
    difficulty: str
    multi_stage: bool


@dataclass(frozen=True)
class GeneratedRun:
    plan: PlannedRun
    observable_records: tuple[dict, ...]
    protected_truth: tuple[dict, ...]


def _family_pool(partition: str, label_id: int) -> tuple[str, ...]:
    source = NORMAL_FAMILIES if label_id == 0 else FAMILIES[label_id]
    if partition == "train":
        return source[: max(6, len(source) - 2)]
    if partition == "validation":
        return source[-3:-1]
    if partition == "locked_test":
        return source[-2:]
    return source


def build_run_plan(master_seed: int = 421337) -> tuple[PlannedRun, ...]:
    """Create deterministic, group-isolated partition assignments up front."""
    runs: list[PlannedRun] = []
    global_ordinal = 0
    partition_offsets = {"train": 0, "validation": 100_000, "locked_test": 200_000, "robustness": 300_000}
    for partition, settings in PARTITION_PLAN.items():
        local = 0
        labels = [0] * settings["normal_groups"]
        for label_id in range(1, 7):
            labels.extend([label_id] * settings["anomaly_groups_per_class"])
        rng = random.Random(master_seed + partition_offsets[partition])
        rng.shuffle(labels)
        family_positions = {label_id: 0 for label_id in range(7)}
        for label_id in labels:
            global_ordinal += 1
            local += 1
            pool = _family_pool(partition, label_id)
            position = family_positions[label_id]
            family_positions[label_id] += 1
            family = pool[position % len(pool)]
            seed = master_seed + partition_offsets[partition] + local * 7_919
            difficulty = ("EASY", "MEDIUM", "HARD")[position % 3]
            if label_id == 0 and family in {"ambiguous-single-observation", "conflicting-context-explained"}:
                difficulty = "AMBIGUOUS"
            runs.append(PlannedRun(
                partition=partition,
                ordinal=global_ordinal,
                run_reference=f"SIM-2027-{global_ordinal:06d}",
                seed=seed,
                primary_label_id=label_id,
                family_id=family,
                variant_id=f"V{position % 5 + 1}",
                difficulty=difficulty,
                multi_stage=partition == "robustness" and label_id != 0 and position % 2 == 1,
            ))
    return tuple(runs)


_NORMAL_PATTERNS = {
    "routine-shift": (
        ("Authentication", "login_success", "Routine login completed for an assigned shift."),
        ("EHR Access", "record_view", "Authorized record view completed during assigned duties."),
        ("Network", "connection_allowed", "Expected internal service connection was allowed."),
        ("Medical Device", "heartbeat_received", "Routine telemetry heartbeat was received."),
    ),
    "password-correction": (
        ("Authentication", "login_failed", "Help-desk password correction workflow recorded a failed login."),
        ("Authentication", "login_success", "Approved password correction was followed by a successful login."),
    ),
    "authorized-ehr-batch": (
        ("EHR Access", "bulk_record_view", "Authorized quality review processed a large record batch."),
        ("EHR Access", "record_export", "Approved reporting workflow prepared a record extract."),
    ),
    "scheduled-backup": (
        ("File Activity", "bulk_file_change", "Scheduled backup processing updated archive metadata."),
        ("Network", "high_volume_transfer", "Authorized backup traffic used the expected service path."),
        ("System", "service_unavailable", "Scheduled backup maintenance briefly paused a supporting service."),
    ),
    "approved-monitoring": (
        ("Network", "connection_blocked", "Approved monitoring checks were denied by a restrictive policy."),
        ("Network", "service_discovery", "Authorized asset monitoring reviewed expected internal services."),
        ("Network", "dns_query_burst", "Approved monitoring produced a short DNS request burst."),
    ),
    "software-rollout": (
        ("File Activity", "bulk_file_change", "Scheduled software deployment updated workstation files."),
        ("System", "service_restart", "Approved deployment restarted a local service."),
    ),
    "biomedical-maintenance": (
        ("Configuration Change", "config_change", "Scheduled authorized device configuration maintenance completed."),
        ("Medical Device", "firmware_change", "Approved biomedical firmware rollout completed."),
    ),
    "planned-service-window": (
        ("System", "service_unavailable", "Scheduled maintenance temporarily made the service unavailable."),
        ("System", "scheduled_restart", "Approved service restart completed in the maintenance window."),
    ),
    "night-clinical-shift": (
        ("Authentication", "login_success", "Authorized night-shift login completed."),
        ("EHR Access", "record_view", "Assigned night-shift duties required a record view."),
    ),
    "emergency-volume-surge": (
        ("EHR Access", "bulk_record_view", "Authorized emergency workflow produced elevated record activity."),
        ("Network", "high_volume_transfer", "Expected emergency workload increased internal service traffic."),
    ),
    "ambiguous-single-observation": (
        ("Authentication", "login_failed", "One failed login was followed by ordinary activity."),
        ("Network", "connection_blocked", "One denied connection was recorded without supporting context."),
        ("System", "service_unavailable", "A brief service probe failed and recovered without intervention."),
    ),
    "conflicting-context-explained": (
        ("File Activity", "bulk_file_change", "High file activity aligned with an approved archive schedule."),
        ("Configuration Change", "config_change", "A maintenance record explains the device setting update."),
        ("Network", "service_discovery", "An approved monitoring identity explains the connection pattern."),
    ),
}


_ANOMALY_PATTERNS = {
    1: (
        ("Authentication", "login_failed", "Clustered login failures were observed for the same identity."),
        ("Authentication", "login_success", "A login succeeded after repeated failures from a changed source."),
        ("Authentication", "login_failed", "One source produced failures across several identities."),
        ("Authentication", "privileged_login", "A privileged login appeared outside its usual context."),
        ("Authentication", "service_login", "A service identity appeared from an unregistered workstation."),
    ),
    2: (
        ("Network", "connection_blocked", "Repeated connection attempts reached several internal services."),
        ("Network", "connection_denied", "A burst of denied connections used changing destination ports."),
        ("Network", "dns_query_burst", "DNS request timing and destination variety increased sharply."),
        ("Network", "connection_allowed", "An unusual endpoint pair established an internal session."),
        ("Network", "outbound_transfer", "Outbound connection volume exceeded the source's recent pattern."),
    ),
    3: (
        ("EHR Access", "bulk_record_view", "Record access volume rose well beyond the identity's recent pattern."),
        ("EHR Access", "record_view", "The identity accessed records associated with unrelated departments."),
        ("EHR Access", "record_search", "Rapid record searches covered a broad range of identifiers."),
        ("EHR Access", "record_export", "A high-volume export-like workflow occurred outside the usual role context."),
    ),
    4: (
        ("File Activity", "bulk_file_change", "Rapid file writes spread across several logical directories."),
        ("File Activity", "extension_change", "A concentrated sequence of extension changes was recorded."),
        ("File Activity", "file_rename", "High-volume rename operations occurred in a short interval."),
        ("File Activity", "backup_store_access", "A workstation accessed backup storage before a file-write burst."),
    ),
    5: (
        ("Configuration Change", "config_change", "A device setting changed outside its recorded service window."),
        ("Medical Device", "firmware_change", "Firmware metadata changed from a new management source."),
        ("Configuration Change", "parameter_change", "Repeated parameter updates occurred within a short interval."),
        ("Medical Device", "gateway_change", "The device gateway recorded an unexpected configuration source."),
    ),
    6: (
        ("System", "service_unavailable", "A required service became unavailable without a maintenance record."),
        ("System", "application_failure", "Repeated application failures were followed by recovery attempts."),
        ("System", "resource_pressure", "Resource pressure increased while service responses declined."),
        ("System", "unexpected_restart", "The service restarted outside its scheduled operating window."),
        ("System", "dependency_unavailable", "A dependent service stopped responding and availability declined."),
    ),
}


def _source_for(category: str) -> str:
    return {
        "Authentication": "identity-service", "Network": "edge-firewall",
        "EHR Access": "ehr-service", "File Activity": "file-service",
        "Configuration Change": "device-gateway", "Medical Device": "device-gateway",
        "System": "availability-monitor",
    }[category]


def source_category(category: str) -> str:
    return {
        "Authentication": "authentication", "Network": "firewall_network",
        "EHR Access": "ehr_audit", "File Activity": "file_activity",
        "Configuration Change": "device_telemetry", "Medical Device": "device_telemetry",
        "System": "system_application",
    }[category]


def _entity_context(plan: PlannedRun, index: int) -> dict:
    material = hashlib.sha256(f"{plan.partition}|{plan.seed}|{index // 8}".encode()).hexdigest()
    octets = {"train": 61, "validation": 72, "locked_test": 83, "robustness": 94}
    user_slot = int(material[:4], 16) % 48
    host_slot = int(material[4:8], 16) % 64
    device_slot = int(material[8:12], 16) % 24
    return {
        "username": f"usr-{material[12:18]}",
        "actor": f"usr-{material[12:18]}",
        "hostname": f"node-{material[18:24]}",
        "device_id": f"dev-{material[24:30]}",
        "ip_address": f"10.{octets[plan.partition]}.{host_slot + 1}.{user_slot + 10}",
        "department": HOSPITAL_CATALOG["departments"][(user_slot + plan.ordinal) % len(HOSPITAL_CATALOG["departments"])],
        "role": HOSPITAL_CATALOG["roles"][(user_slot + index) % len(HOSPITAL_CATALOG["roles"])],
        "device_type": HOSPITAL_CATALOG["devices"][device_slot % len(HOSPITAL_CATALOG["devices"])],
    }


def _normal_pattern(family: str, index: int):
    patterns = _NORMAL_PATTERNS[family]
    return patterns[index % len(patterns)]


def _anomaly_pattern(label_id: int, family: str, index: int):
    patterns = _ANOMALY_PATTERNS[label_id]
    family_offset = FAMILIES[label_id].index(family) if family in FAMILIES[label_id] else 0
    return patterns[(index + family_offset) % len(patterns)]


def generate_run(plan: PlannedRun) -> GeneratedRun:
    """Generate observables and a separate per-row protected truth stream."""
    rng = random.Random(plan.seed)
    if plan.primary_label_id == 0:
        labels = [0] * RUN_SIZE
    else:
        labels = [0] * NORMAL_ROWS_PER_ANOMALY_RUN + [plan.primary_label_id] * ANOMALY_ROWS_PER_RUN
        if plan.multi_stage:
            secondary = 1 + (plan.primary_label_id % 6)
            for position in range(NORMAL_ROWS_PER_ANOMALY_RUN + 4, len(labels), 5):
                labels[position] = secondary
        rng.shuffle(labels)

    months = {"train": 1, "validation": 4, "locked_test": 7, "robustness": 10}
    start = datetime(2027, months[plan.partition], 1, tzinfo=timezone.utc)
    start += timedelta(days=plan.ordinal % 27, hours=(plan.ordinal * 7) % 24, minutes=plan.ordinal % 59)
    elapsed = 0
    observables: list[dict] = []
    truth: list[dict] = []
    for index, label_id in enumerate(labels, 1):
        elapsed += rng.randint(7, 67)
        if label_id == 0:
            normal_family = plan.family_id if plan.primary_label_id == 0 else NORMAL_FAMILIES[(plan.ordinal + index) % len(NORMAL_FAMILIES)]
            category, action, description = _normal_pattern(normal_family, index)
            semantic_role = f"normal:{normal_family}"
        else:
            family = plan.family_id if label_id == plan.primary_label_id else FAMILIES[label_id][plan.ordinal % len(FAMILIES[label_id])]
            category, action, description = _anomaly_pattern(label_id, family, index)
            semantic_role = f"class-{label_id}:{family}"
        entity = _entity_context(plan, index)
        if category not in {"Medical Device", "Configuration Change"}:
            entity["device_id"] = None
        severity_pool = ("Low", "Medium", "High") if label_id else ("Informational", "Low", "Medium", "High")
        severity = severity_pool[(index + plan.ordinal) % len(severity_pool)]
        record = {
            "timestamp": (start + timedelta(seconds=elapsed)).isoformat().replace("+00:00", "Z"),
            "source_system": _source_for(category),
            "event_category": category,
            "event_action": action,
            "actor": entity["actor"],
            "username": entity["username"],
            "ip_address": entity["ip_address"],
            "hostname": entity["hostname"],
            "device_id": entity["device_id"],
            "severity": severity,
            "description": description,
        }
        # Controlled missingness is class-independent and tracked only in truth metadata.
        missing_fields = []
        for modulus, field in ((31, "username"), (47, "hostname"), (53, "ip_address")):
            if index % modulus == 0:
                record.pop(field, None)
                missing_fields.append(field)
        observables.append(record)
        truth.append({
            "label_id": label_id,
            "label_name": LABELS[label_id],
            "semantic_role": semantic_role,
            "source_category": source_category(category),
            "difficulty": plan.difficulty,
            "missing_fields": missing_fields,
            "tool_context_available": False,
        })
    return GeneratedRun(plan, tuple(observables), tuple(truth))


def generation_fingerprint(run: GeneratedRun) -> str:
    """Stable development-time fingerprint without exposing protected truth."""
    import json
    payload = json.dumps(run.observable_records, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(payload.encode()).hexdigest()
