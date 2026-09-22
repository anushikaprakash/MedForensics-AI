"""Safe deterministic scenario composition over Phase 3 normal activity."""

from dataclasses import dataclass
from datetime import timedelta
import hashlib
import random

from .foundation import MeridianDomain
from .normal_behavior import (
    GENERATOR_VERSION as NORMAL_GENERATOR_VERSION, NormalBehaviourConfiguration,
    PROHIBITED_EVENT_KEYS, generate_normal_activity, validate_normal_configuration,
)
from .scenario_library import scenario_definition
from .ground_truth import assert_evidence_events_are_truth_free


SCENARIO_ENGINE_VERSION = "meridian-scenario-1.0"
INTENSITY_COUNTS = {"LOW": 2, "MEDIUM": 4, "HIGH": 8}
MAX_SCENARIO_EVENTS = 600


class ScenarioValidationError(ValueError):
    """Raised when scenario controls or targets are invalid."""


@dataclass(frozen=True)
class ScenarioConfiguration:
    scenario_id: str
    normal: NormalBehaviourConfiguration
    intensity: str = "MEDIUM"
    incident_offset_seconds: int | None = None
    target_user_id: str | None = None
    target_system_id: str | None = None
    target_device_id: str | None = None


@dataclass(frozen=True)
class ScenarioOutput:
    events: tuple[dict, ...]
    control_metadata: dict


def _derived_rng(seed, scenario_id, version):
    material = f"{seed}:{scenario_id}:{version}".encode("utf-8")
    derived_seed = int.from_bytes(hashlib.sha256(material).digest()[:8], "big")
    return random.Random(derived_seed)


def _choose(rng, values):
    if not values:
        raise ScenarioValidationError("No compatible synthetic target is available.")
    return values[rng.randrange(len(values))]


def prepare_scenario(config: ScenarioConfiguration, domain=None) -> dict:
    """Validate controls and deterministically resolve scenario targets."""
    definition = scenario_definition(config.scenario_id)
    domain = domain or MeridianDomain()
    data = domain.manifest()
    validate_normal_configuration(config.normal, data)
    if config.intensity not in INTENSITY_COUNTS:
        raise ScenarioValidationError("Scenario intensity must be LOW, MEDIUM, or HIGH.")
    duration_seconds = int(config.normal.duration.total_seconds())
    offset = config.incident_offset_seconds
    if offset is None:
        offset = max(60, int(duration_seconds * 0.4))
    if isinstance(offset, bool) or not isinstance(offset, int) or not 60 <= offset <= duration_seconds - 120:
        raise ScenarioValidationError("Incident offset must leave normal activity before and two minutes after it.")

    users = [row for row in data["users"] if row["identity_type"] == "human"]
    if config.normal.user_ids:
        users = [row for row in users if row["id"] in config.normal.user_ids]
    preferred_roles = {
        "SCN-RANSOMWARE-001": {"doctor", "administrative staff"},
        "SCN-EHR-ACCESS-001": {"administrative staff"},
        "SCN-CREDENTIAL-001": {"doctor"},
        "SCN-INSIDER-001": {"doctor", "nurse"},
        "SCN-NETWORK-001": {"IT administrator"},
        "SCN-DEVICE-001": {"IT administrator"},
        "SCN-EXFILTRATION-001": {"doctor"},
    }.get(definition.scenario_id)
    if preferred_roles:
        preferred_users = [row for row in users if row["role"] in preferred_roles]
        if preferred_users:
            users = preferred_users
    systems = list(data["systems"])
    if config.normal.system_ids:
        systems = [row for row in systems if row["id"] in config.normal.system_ids]
    devices = list(data["devices"])
    if config.normal.device_ids:
        devices = [row for row in devices if row["id"] in config.normal.device_ids]
    user_by_id = {row["id"]: row for row in data["users"]}
    system_by_id = {row["id"]: row for row in data["systems"]}
    device_by_id = {row["id"]: row for row in data["devices"]}
    rng = _derived_rng(config.normal.seed, definition.scenario_id, definition.version)

    if config.target_user_id:
        user = user_by_id.get(config.target_user_id)
        if user is None or user["identity_type"] != "human" or user not in users:
            raise ScenarioValidationError("Target user must be a selected synthetic human identity.")
    else:
        user = None if definition.target_kind == "none" else _choose(rng, users)
    if config.target_system_id:
        system = system_by_id.get(config.target_system_id)
        if system is None or system not in systems:
            raise ScenarioValidationError("Target system must be a selected synthetic system.")
    else:
        preferred = {
            "SCN-RANSOMWARE-001": "SYS-FILE-001", "SCN-EHR-ACCESS-001": "SYS-EHR-001",
            "SCN-CREDENTIAL-001": "SYS-BACKUP-001", "SCN-INSIDER-001": "SYS-EHR-001",
            "SCN-NETWORK-001": "SYS-AUTH-001", "SCN-EXFILTRATION-001": "SYS-FILE-001",
            "SCN-AMBIGUOUS-001": "SYS-APP-001", "SCN-CONFLICT-001": "SYS-APP-001",
        }.get(definition.scenario_id)
        system = system_by_id.get(preferred) if preferred else None
        if system is not None and system not in systems:
            raise ScenarioValidationError("Selected systems exclude the required scenario target.")
    if definition.scenario_id == "SCN-EHR-ACCESS-001" and system and system["id"] != "SYS-EHR-001":
        raise ScenarioValidationError("Unauthorized EHR access must target the synthetic EHR system.")
    required_system = {
        "SCN-RANSOMWARE-001": "SYS-FILE-001",
        "SCN-EHR-ACCESS-001": "SYS-EHR-001",
        "SCN-INSIDER-001": "SYS-EHR-001",
        "SCN-NETWORK-001": "SYS-AUTH-001",
        "SCN-EXFILTRATION-001": "SYS-FILE-001",
    }.get(definition.scenario_id)
    if required_system and system and system["id"] != required_system:
        raise ScenarioValidationError(f"This scenario requires target system {required_system}.")

    if config.target_device_id:
        device = device_by_id.get(config.target_device_id)
        if device is None or device not in devices:
            raise ScenarioValidationError("Target device must be a selected synthetic medical device.")
    elif definition.target_kind == "device":
        device = _choose(rng, devices)
    else:
        device = None
    if definition.target_kind == "device" and config.target_system_id:
        raise ScenarioValidationError("Device configuration scenarios accept a device target, not a system target.")
    if definition.target_kind != "device" and config.target_device_id:
        raise ScenarioValidationError("This scenario does not accept a medical-device target.")
    if definition.target_kind == "none" and any((config.target_user_id, config.target_system_id, config.target_device_id)):
        raise ScenarioValidationError("Normal Hospital Day does not accept incident targets.")

    return {
        "scenario_id": definition.scenario_id, "scenario_version": definition.version,
        "intensity": config.intensity, "incident_offset_seconds": offset,
        "target_user_id": user["id"] if user else None,
        "target_system_id": system["id"] if system else None,
        "target_device_id": device["id"] if device else None,
    }


def generate_scenario_activity(config: ScenarioConfiguration, domain=None) -> ScenarioOutput:
    """Compose the normal baseline with deterministic evidence-like indicators."""
    domain = domain or MeridianDomain()
    data = domain.manifest()
    control = prepare_scenario(config, domain)
    baseline = generate_normal_activity(config.normal, domain)
    definition = scenario_definition(config.scenario_id)
    if definition.scenario_id == "SCN-NORMAL-001":
        events = [dict(row) for row in baseline]
        for index, event in enumerate(events, 1):
            event["event_id"] = f"SIM-S{config.normal.seed}-E{index:06d}"
        assert_evidence_events_are_truth_free(events)
        return ScenarioOutput(tuple(events), control)

    rng = _derived_rng(config.normal.seed, definition.scenario_id, definition.version)
    clock_start = config.normal.start
    duration_seconds = int(config.normal.duration.total_seconds())
    base = control["incident_offset_seconds"]
    count = INTENSITY_COUNTS[config.intensity]
    user = domain.user_by_id(control["target_user_id"]) if control["target_user_id"] else None
    workstation = domain.assigned_workstations(user["id"])[0] if user else None
    systems = {row["id"]: row for row in data["systems"]}
    networks = {row["name"]: row["id"] for row in data["networks"]}
    device = next((row for row in data["devices"] if row["id"] == control["target_device_id"]), None)
    injected = []

    def add(offset, action, *, category="Security", result="OBSERVED", actor_id=None,
            source_id=None, source_type="Workstation", target_system_id=None,
            network_id=None, department_id=None, message, metadata=None):
        timestamp = clock_start + timedelta(seconds=min(base + offset, duration_seconds - 1))
        injected.append({
            "timestamp": timestamp, "category": category, "action": action,
            "result": result, "actor_id": actor_id,
            "source_id": source_id, "source_type": source_type,
            "target_system_id": target_system_id, "network_id": network_id,
            "department_id": department_id, "message": message,
            "metadata": {"synthetic": True, "generator_version": SCENARIO_ENGINE_VERSION, **(metadata or {})},
            "_order": len(injected),
        })

    common = {
        "actor_id": user["id"] if user else None,
        "source_id": workstation["id"] if workstation else "SYS-FW-001",
        "source_type": "Workstation" if workstation else "System",
        "network_id": workstation["network_id"] if workstation else "NET-SEC-001",
        "department_id": user["department_id"] if user else "DEPT-SEC-001",
    }
    scenario_id = definition.scenario_id
    if scenario_id == "SCN-RANSOMWARE-001":
        for index in range(count):
            add(index * 8, "AUTH_FAILURE", category="Authentication", result="DENIED", target_system_id="SYS-AUTH-001", message="Synthetic authentication failure observed; no credential content.", **common)
        add(count * 8 + 10, "SUSPICIOUS_AUTH_SUCCESS", category="Authentication", target_system_id="SYS-AUTH-001", message="Synthetic success followed the clustered failures.", **common)
        add(count * 8 + 30, "UNUSUAL_INTERNAL_CONNECTION", category="Network", target_system_id="SYS-FILE-001", message="Unusual logical internal connection indicator; no packet sent.", **common)
        add(count * 8 + 50, "FILE_ENUMERATION_INDICATOR", category="File Activity", target_system_id="SYS-FILE-001", message="Synthetic high-volume file enumeration indicator; no host files accessed.", **common)
        for index in range(count):
            add(count * 8 + 70 + index * 5, "FILE_MODIFICATION_INDICATOR", category="File Activity", target_system_id="SYS-FILE-001", message="Synthetic mass-modification indicator; no file was modified.", metadata={"synthetic_file_set": f"SYN-FILESET-{index + 1:03d}"}, **common)
        add(count * 13 + 90, "SECURITY_SERVICE_STATE_INDICATOR", target_system_id="SYS-SEC-001", message="Synthetic security-service disruption indicator; no service was stopped.", **common)
        add(count * 13 + 110, "AVAILABILITY_DEGRADATION_INDICATOR", category="Availability", target_system_id="SYS-FILE-001", message="Synthetic availability degradation indicator.", **common)
    elif scenario_id == "SCN-EHR-ACCESS-001":
        add(0, "SESSION_CONTEXT_MISMATCH", category="Authentication", target_system_id="SYS-AUTH-001", message="Valid synthetic identity appeared outside its normal workstation context.", **common)
        for index in range(count + 2):
            add(15 + index * 9, "EHR_BULK_READ", category="EHR Access", target_system_id="SYS-EHR-001", message="Unusually dense read of a fictional synthetic record; no clinical content.", metadata={"record_id": f"PAT-SYN-{rng.randint(1, 9999):04d}"}, **common)
        add(90, "ACCESS_WINDOW_ANOMALY", category="EHR Access", target_system_id="SYS-EHR-001", message="Synthetic access timing is outside the configured normal context.", **common)
    elif scenario_id == "SCN-CREDENTIAL-001":
        for index in range(count):
            add(index * 10, "AUTH_FAILURE", category="Authentication", result="DENIED", target_system_id="SYS-AUTH-001", message="Synthetic failed authentication attempt.", **common)
        add(count * 10 + 8, "SUSPICIOUS_AUTH_SUCCESS", category="Authentication", target_system_id="SYS-AUTH-001", message="Synthetic authentication succeeded after clustered failures.", **common)
        add(count * 10 + 28, "WORKSTATION_CONTEXT_MISMATCH", category="Authentication", target_system_id="SYS-AUTH-001", message="Identity appeared from a valid but atypical Meridian workstation context.", **common)
        add(count * 10 + 48, "OUT_OF_PROFILE_ACCESS", target_system_id=control["target_system_id"], message="Synthetic resource access falls outside this identity's normal profile.", **common)
    elif scenario_id == "SCN-INSIDER-001":
        add(0, "VALID_AUTHENTICATION", category="Authentication", target_system_id="SYS-AUTH-001", message="Authorized synthetic identity authenticated successfully.", **common)
        add(15, "NORMAL_RESOURCE_ACCESS", target_system_id=control["target_system_id"], message="Initial access remained within ordinary synthetic context.", **common)
        for index in range(count + 1):
            add(35 + index * 8, "HIGH_VOLUME_ACCESS", category="EHR Access", target_system_id=control["target_system_id"], message="Authorized identity produced unusual synthetic access volume; intent is not inferred.", metadata={"record_id": f"PAT-SYN-{rng.randint(1, 9999):04d}"}, **common)
        add(100, "CROSS_DEPARTMENT_ACCESS", category="EHR Access", target_system_id=control["target_system_id"], message="Access context differs from the identity's normal department; no conclusion is asserted.", **common)
    elif scenario_id == "SCN-NETWORK-001":
        for index in range(count + 2):
            add(index * 7, "CONNECTION_ATTEMPT_INDICATOR", category="Network", result="DENIED", target_system_id=control["target_system_id"], message="Synthetic scan-like connection-attempt record; no socket or packet exists.", **common)
        add(80, "CONNECTION_BLOCKED", category="Network", result="DENIED", target_system_id="SYS-FW-001", message="Synthetic firewall policy blocked the logical session.", **common)
        add(105, "CONNECTION_ALLOWED_AFTER_FAILURES", category="Network", target_system_id=control["target_system_id"], message="Synthetic connection allowance followed repeated failures.", **common)
        add(125, "UNEXPECTED_SEGMENT_ACCESS", category="Network", target_system_id=control["target_system_id"], message="Logical source and destination segments are atypical; no traffic was sent.", **common)
    elif scenario_id == "SCN-DEVICE-001":
        device_network = networks[device["network"]]
        device_common = {"actor_id": user["id"], "source_id": device["id"], "source_type": "Medical Device", "network_id": device_network, "department_id": device["department_id"]}
        add(0, "MANAGEMENT_ACCESS_INDICATOR", category="Medical Device", target_system_id="SYS-SEC-001", message="Synthetic management access appears outside the device's routine context.", **device_common)
        add(20, "CONFIG_CHANGE_INDICATOR", category="Configuration Change", target_system_id="SYS-SEC-001", message="Synthetic configuration-change indicator only; no command or setting was applied.", **device_common)
        add(40, "CHECKSUM_MISMATCH_INDICATOR", category="Medical Device", target_system_id="SYS-SEC-001", message="Synthetic configuration checksum mismatch indicator.", **device_common)
        add(60, "DEVICE_RECONNECT", category="Medical Device", target_system_id="SYS-SEC-001", message="Simulated telemetry source reconnected; no physical device involved.", **device_common)
        add(80, "DEVICE_SECURITY_ALERT", category="Security", target_system_id="SYS-SEC-001", message="Synthetic monitoring alert retained for investigator review.", **device_common)
    elif scenario_id == "SCN-EXFILTRATION-001":
        add(0, "VALID_AUTHENTICATION", category="Authentication", target_system_id="SYS-AUTH-001", message="Synthetic identity authenticated successfully.", **common)
        for index in range(count + 1):
            add(15 + index * 6, "HIGH_VOLUME_FILE_READ", category="File Activity", target_system_id="SYS-FILE-001", message="Synthetic high-volume logical read; no host file accessed.", metadata={"synthetic_file_id": f"SYN-DOC-{index + 1:03d}"}, **common)
        add(90, "ARCHIVE_CREATION_INDICATOR", category="File Activity", target_system_id="SYS-FILE-001", message="Synthetic archive-creation indicator; no archive was created.", **common)
        add(110, "OUTBOUND_TRANSFER_INDICATOR", category="Network", target_system_id="SYS-FW-001", message="Synthetic unusual outbound transfer indicator; no data was transmitted.", **common)
        add(125, "FIREWALL_ALERT", category="Security", target_system_id="SYS-SEC-001", message="Synthetic monitoring alert for unusual logical transfer volume.", **common)
    elif scenario_id == "SCN-AMBIGUOUS-001":
        add(0, "AUTH_FAILURE", category="Authentication", result="DENIED", target_system_id="SYS-AUTH-001", message="One synthetic authentication failure was observed.", **common)
        add(18, "AUTH_SUCCESS", category="Authentication", target_system_id="SYS-AUTH-001", message="A later synthetic authentication succeeded.", **common)
        add(45, "MILD_CONTEXT_ANOMALY", target_system_id=control["target_system_id"], message="Activity is mildly unusual but insufficient for a definitive conclusion.", **common)
        add(70, "TELEMETRY_GAP", category="System", result="INCOMPLETE", target_system_id="SYS-SEC-001", message="A synthetic collection gap limits interpretation; follow-on activity is unavailable.", **common)
    elif scenario_id == "SCN-CONFLICT-001":
        add(0, "AUTH_LOGIN_SUCCESS", category="Authentication", target_system_id="SYS-AUTH-001", message="Synthetic identity source records a successful logical login.", **common)
        add(0, "WORKSTATION_OFFLINE_INDICATOR", category="Availability", result="CONFLICTING", target_system_id="SYS-SEC-001", message="Independent synthetic status source reports the workstation unavailable at the same time.", **common)
        add(35, "FIREWALL_SESSION_ALLOWED", category="Network", target_system_id="SYS-FW-001", message="Synthetic firewall source records an allowed logical session.", **common)
        add(35, "APPLICATION_ACTIVITY_ABSENT", category="System", result="INCOMPLETE", target_system_id=control["target_system_id"], message="Synthetic application source has no corresponding activity; conflict remains unresolved.", **common)

    combined = [{**row, "_order": -1} for row in baseline] + injected
    combined.sort(key=lambda row: (row["timestamp"], row["_order"]))
    for index, event in enumerate(combined, 1):
        event.pop("_order")
        event["event_id"] = f"SIM-S{config.normal.seed}-E{index:06d}"
        if PROHIBITED_EVENT_KEYS.intersection(event) or PROHIBITED_EVENT_KEYS.intersection(event["metadata"]):
            raise RuntimeError("Scenario event contains prohibited control-plane metadata.")
    if len(combined) > MAX_SCENARIO_EVENTS:
        raise ScenarioValidationError("Scenario output exceeds the safe 600-event limit.")
    assert_evidence_events_are_truth_free(combined)
    return ScenarioOutput(tuple(combined), control)
