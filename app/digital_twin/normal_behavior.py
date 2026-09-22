"""Deterministic normal cybersecurity activity for the Meridian Digital Twin.

The engine returns in-memory event dictionaries only. It performs no I/O,
networking, persistence, forensic ingestion, detection, or clinical simulation.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import random

from .foundation import MeridianDomain, hospital_foundation


GENERATOR_VERSION = "meridian-normal-1.0"
VOLUME_CYCLES = {"LOW": 1, "MEDIUM": 2, "HIGH": 4}
PROHIBITED_EVENT_KEYS = frozenset({
    "attack_class", "attack_type", "expected_anomaly_label", "expected_prediction",
    "expected_rule_match", "ground_truth", "incident_label", "scenario",
    "scenario_code", "target_label",
})


class NormalBehaviourValidationError(ValueError):
    """Raised for unsafe or invalid normal-generation input."""


@dataclass(frozen=True)
class NormalBehaviourConfiguration:
    seed: int
    start: datetime
    duration: timedelta
    volume: str = "LOW"
    department_ids: tuple[str, ...] = ()
    user_ids: tuple[str, ...] = ()
    system_ids: tuple[str, ...] = ()
    device_ids: tuple[str, ...] = ()


def validate_normal_configuration(config: NormalBehaviourConfiguration, domain_data=None):
    data = domain_data or hospital_foundation()
    if isinstance(config.seed, bool) or not isinstance(config.seed, int) or not 0 <= config.seed <= 2_147_483_647:
        raise NormalBehaviourValidationError("Seed must be a whole number between 0 and 2147483647.")
    if not isinstance(config.start, datetime) or config.start.tzinfo is None or config.start.utcoffset() is None:
        raise NormalBehaviourValidationError("Simulation start must include a timezone.")
    if not isinstance(config.duration, timedelta) or not timedelta(minutes=15) <= config.duration <= timedelta(hours=24):
        raise NormalBehaviourValidationError("Duration must be between 15 minutes and 24 hours.")
    if config.volume not in VOLUME_CYCLES:
        raise NormalBehaviourValidationError("Volume must be LOW, MEDIUM, or HIGH.")
    known = {
        "department_ids": {row["id"] for row in data["departments"]},
        "user_ids": {row["id"] for row in data["users"]},
        "system_ids": {row["id"] for row in data["systems"]},
        "device_ids": {row["id"] for row in data["devices"]},
    }
    for field_name, allowed in known.items():
        values = getattr(config, field_name)
        if len(values) != len(set(values)):
            raise NormalBehaviourValidationError(f"{field_name} must not contain duplicates.")
        missing = set(values) - allowed
        if missing:
            raise NormalBehaviourValidationError(f"Unknown {field_name}: {', '.join(sorted(missing))}.")
    return config


class SimulatedClock:
    """Maps deterministic offsets into a bounded virtual time window."""

    def __init__(self, start: datetime, duration: timedelta):
        self.start = start.astimezone(timezone.utc)
        self.end = self.start + duration
        self._seconds = int(duration.total_seconds())

    def at(self, offset_seconds: int):
        return self.start + timedelta(seconds=max(0, min(offset_seconds, self._seconds - 1)))


class NormalBehaviourEngine:
    """Relationship-aware normal activity generator with local seeded randomness."""

    def __init__(self, domain=None):
        self.domain = domain or MeridianDomain()
        self.data = self.domain.manifest()

    def generate(self, config: NormalBehaviourConfiguration) -> list[dict]:
        validate_normal_configuration(config, self.data)
        rng = random.Random(config.seed)
        clock = SimulatedClock(config.start, config.duration)
        cycles = VOLUME_CYCLES[config.volume]
        selected_departments = set(config.department_ids)
        selected_users = set(config.user_ids)
        selected_systems = set(config.system_ids)
        selected_devices = set(config.device_ids)
        system_by_id = {row["id"]: row for row in self.data["systems"]}
        network_by_name = {row["name"]: row for row in self.data["networks"]}
        events = []

        def system_allowed(system_id):
            return not selected_systems or system_id in selected_systems

        def add(offset, *, category, action, actor_id=None, source_id, source_type,
                target_system_id=None, network_id, department_id, result="SUCCESS",
                message, metadata=None):
            if target_system_id and not system_allowed(target_system_id):
                return
            events.append({
                "timestamp": clock.at(offset), "category": category, "action": action,
                "result": result, "actor_id": actor_id, "source_id": source_id,
                "source_type": source_type, "target_system_id": target_system_id,
                "network_id": network_id, "department_id": department_id,
                "message": message,
                "metadata": {"synthetic": True, "generator_version": GENERATOR_VERSION, **(metadata or {})},
                "_order": len(events),
            })

        human_users = [row for row in self.data["users"] if row["identity_type"] == "human"]
        if selected_users:
            human_users = [row for row in human_users if row["id"] in selected_users]
        if selected_departments:
            human_users = [row for row in human_users if row["department_id"] in selected_departments]

        span = max(300, clock._seconds - 600)
        for user_index, user in enumerate(human_users):
            workstations = self.domain.assigned_workstations(user["id"])
            normal_system_ids = {row["id"] for row in self.domain.normal_systems_for_user(user["id"])}
            for cycle in range(cycles):
                workstation = workstations[(cycle + rng.randrange(len(workstations))) % len(workstations)]
                base = 60 + ((user_index * cycles + cycle) * max(120, span // max(1, len(human_users) * cycles)))
                base += rng.randint(0, min(90, max(1, span // 20)))
                common = dict(
                    actor_id=user["id"], source_id=workstation["id"], source_type="Workstation",
                    network_id=workstation["network_id"], department_id=user["department_id"],
                )
                if "SYS-AUTH-001" in normal_system_ids:
                    # LOW remains perfect; higher volumes can include one harmless typo only.
                    if config.volume != "LOW" and cycle == 0 and rng.random() < 0.35:
                        add(base, category="Authentication", action="LOGIN_FAILED", target_system_id="SYS-AUTH-001", result="DENIED", message="Single synthetic mistyped login; no credential stored.", **common)
                        base += 12
                    add(base, category="Authentication", action="LOGIN_SUCCESS", target_system_id="SYS-AUTH-001", message="Routine synthetic authentication succeeded.", **common)
                    add(base + 10, category="Authentication", action="SESSION_START", target_system_id="SYS-AUTH-001", message="Routine synthetic user session started.", **common)
                activity_offset = base + 45
                if user["role"] in {"doctor", "nurse"} and "SYS-EHR-001" in normal_system_ids:
                    record_id = f"PAT-SYN-{rng.randint(1, 9999):04d}"
                    add(activity_offset, category="EHR Access", action="RECORD_SEARCH", target_system_id="SYS-EHR-001", message="Routine search for a fictional synthetic record.", metadata={"record_id": record_id}, **common)
                    add(activity_offset + 24, category="EHR Access", action="RECORD_VIEW", target_system_id="SYS-EHR-001", message="Authorized view of a fictional synthetic record; no clinical content.", metadata={"record_id": record_id}, **common)
                    if "SYS-FILE-001" in normal_system_ids:
                        add(activity_offset + 52, category="File Activity", action="FILE_READ", target_system_id="SYS-FILE-001", message="Routine read of SYN-CLINICAL-GUIDE.txt; no host file accessed.", metadata={"file_name": "SYN-CLINICAL-GUIDE.txt"}, **common)
                elif user["role"] == "administrative staff":
                    add(activity_offset, category="System", action="APPLICATION_ACCESS", target_system_id="SYS-APP-001", message="Routine synthetic administrative application access.", **common)
                elif user["role"] == "IT administrator":
                    target = rng.choice([item for item in ("SYS-AUTH-001", "SYS-BACKUP-001", "SYS-FW-001") if item in normal_system_ids])
                    add(activity_offset, category="System", action="STATUS_CHECK", target_system_id=target, message="Approved synthetic infrastructure status review.", **common)
                elif user["role"] == "security analyst":
                    add(activity_offset, category="Security", action="MONITORING_REVIEW", target_system_id="SYS-SEC-001", message="Routine review of benign synthetic security status.", **common)
                if "SYS-AUTH-001" in normal_system_ids:
                    add(activity_offset + 85, category="Authentication", action="LOGOUT", target_system_id="SYS-AUTH-001", message="Routine synthetic logout completed.", **common)

        service_users = [row for row in self.data["users"] if row["identity_type"] == "service"]
        if selected_users:
            service_users = [row for row in service_users if row["id"] in selected_users]
        if selected_departments:
            service_users = [row for row in service_users if row["department_id"] in selected_departments]
        for service_user in service_users:
            for cycle in range(cycles):
                base = max(120, clock._seconds // 2) + cycle * 90
                service_id = service_user["service_ids"][0]
                common = dict(actor_id=service_user["id"], source_id=service_id, source_type="Service", network_id="NET-SRV-001", department_id=service_user["department_id"])
                add(base, category="Authentication", action="SERVICE_AUTH_SUCCESS", target_system_id="SYS-AUTH-001", message="Assigned synthetic backup service authenticated.", **common)
                add(base + 15, category="System", action="BACKUP_STARTED", target_system_id="SYS-FILE-001", message="Scheduled synthetic backup began reading logical source metadata.", **common)
                add(base + 40, category="Network", action="TRANSFER_ALLOWED", target_system_id="SYS-BACKUP-001", message="Logical backup communication was allowed; no packet was sent.", **common)
                add(base + 75, category="System", action="BACKUP_COMPLETED", target_system_id="SYS-BACKUP-001", message="Scheduled synthetic backup completed successfully.", **common)

        devices = list(self.data["devices"])
        if selected_devices:
            devices = [row for row in devices if row["id"] in selected_devices]
        if selected_departments:
            devices = [row for row in devices if row["department_id"] in selected_departments]
        for device_index, device in enumerate(devices):
            for cycle in range(cycles):
                base = 30 + device_index * 35 + cycle * max(120, clock._seconds // max(1, cycles))
                network_id = network_by_name[device["network"]]["id"]
                common = dict(actor_id=None, source_id=device["id"], source_type="Medical Device", target_system_id=device["monitoring_system_id"], network_id=network_id, department_id=device["department_id"])
                add(base, category="Medical Device", action="DEVICE_ONLINE", message="Synthetic telemetry source reported online; no clinical measurement.", **common)
                add(base + 20, category="Medical Device", action="HEARTBEAT", message="Synthetic cybersecurity heartbeat sent as an in-memory event.", **common)
                add(base + 40, category="Network", action="TELEMETRY_ALLOWED", message="Expected logical device-to-monitoring communication allowed; no packet sent.", **common)

        # Benign infrastructure context, constrained by any selected systems.
        background = (
            ("SYS-AUTH-001", "SERVICE_STATUS", "Routine synthetic identity-service health status."),
            ("SYS-DB-001", "DATABASE_STATUS", "Routine synthetic database availability status; no records accessed."),
            ("SYS-FW-001", "POLICY_STATUS", "Routine synthetic firewall policy status."),
        )
        for index, (system_id, action, message) in enumerate(background):
            system = system_by_id[system_id]
            if selected_departments and system["department_id"] not in selected_departments:
                continue
            network_id = network_by_name[system["network"]]["id"]
            add(5 + index * 17, category="System", action=action, source_id=system_id, source_type="System", target_system_id=None, network_id=network_id, department_id=system["department_id"], message=message)

        events.sort(key=lambda row: (row["timestamp"], row["_order"]))
        for index, event in enumerate(events, 1):
            event.pop("_order")
            event["event_id"] = f"NORM-S{config.seed}-E{index:06d}"
            if PROHIBITED_EVENT_KEYS.intersection(event) or PROHIBITED_EVENT_KEYS.intersection(event["metadata"]):
                raise RuntimeError("Normal activity contains prohibited target-label metadata.")
        if len(events) > 500:
            raise NormalBehaviourValidationError("Generated activity exceeds the safe 500-event limit.")
        return events


def generate_normal_activity(config: NormalBehaviourConfiguration, domain=None):
    """Convenience entry point for programmatic callers and future run managers."""
    return NormalBehaviourEngine(domain).generate(config)


def serialize_normal_events(events):
    """Return stable JSON-compatible records without modifying engine results."""
    return [{**event, "timestamp": event["timestamp"].isoformat()} for event in events]
