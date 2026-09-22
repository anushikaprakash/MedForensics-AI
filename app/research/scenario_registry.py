"""Independent definitions for the seven safe synthetic benchmark scenarios."""

from copy import deepcopy
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import random

from .constants import PROMPT_INJECTION_STRINGS


@dataclass(frozen=True)
class ScenarioMetadata:
    code: str
    name: str
    category: str
    difficulty: str
    description: str
    expected_incident_type: str
    ground_truth_version: str = "1.0"


SCENARIOS = {
    "SCN-AUTH-001": ScenarioMetadata(
        "SCN-AUTH-001", "Credential Attack and Unauthorized EHR Access",
        "Credential Access", "Intermediate",
        "Failed logins, a later success, and synthetic unusual EHR access.",
        "Unauthorized Access",
    ),
    "SCN-RANSOM-001": ScenarioMetadata(
        "SCN-RANSOM-001", "Synthetic Ransomware Incident", "Ransomware", "Advanced",
        "Safe log-only simulation of suspicious authentication, encryption-like file activity, and service loss.",
        "Ransomware",
    ),
    "SCN-DEVICE-001": ScenarioMetadata(
        "SCN-DEVICE-001", "Medical Device Configuration Tampering",
        "Medical Device", "Intermediate",
        "Synthetic administrative access and explicit device configuration change without any patient-harm claim.",
        "Medical Device Tampering",
    ),
    "SCN-BENIGN-001": ScenarioMetadata(
        "SCN-BENIGN-001", "Benign Maintenance Activity", "Benign Control", "Basic",
        "Authorized scheduled maintenance used to measure false-positive behavior.",
        "Other",
    ),
    "SCN-ACCESS-001": ScenarioMetadata(
        "SCN-ACCESS-001", "Insider-Like Suspicious Access", "EHR Access", "Intermediate",
        "Valid after-hours account activity and high-volume EHR access; intent is not inferred.",
        "Insider Threat",
    ),
    "SCN-INCOMPLETE-001": ScenarioMetadata(
        "SCN-INCOMPLETE-001", "Incomplete Evidence", "Evidence Gaps", "Advanced",
        "Missing sources, an unresolved timestamp, and a suspicious event without corroboration.",
        "Other",
    ),
    "SCN-CONFLICT-001": ScenarioMetadata(
        "SCN-CONFLICT-001", "Conflicting Evidence", "Contradiction", "Advanced",
        "Two synthetic records retain conflicting account, address, and time information.",
        "Unauthorized Access",
    ),
}


SOURCE_FILES = {
    "authentication": ("authentication_logs.csv", "Authentication Log", "Fictional Identity Gateway", "text/csv"),
    "firewall": ("firewall_logs.csv", "Firewall Log", "Fictional Perimeter Firewall", "text/csv"),
    "network": ("network_logs.csv", "Network Log", "Fictional Network Monitor", "text/csv"),
    "ehr": ("ehr_access_logs.json", "EHR Access Log", "Fictional Synthetic EHR", "application/json"),
    "server": ("hospital_server.log", "Hospital Server Log", "Fictional Hospital Server", "text/plain"),
    "device": ("medical_device.log", "Medical Device Log", "Fictional Device Manager", "text/plain"),
    "notes": ("incident_response_notes.txt", "Incident Note", "Fictional Response Team", "text/plain"),
}


def list_scenarios():
    return list(SCENARIOS.values())


def get_scenario(code: str) -> ScenarioMetadata:
    try:
        return SCENARIOS[code]
    except KeyError as exc:
        raise ValueError("Unknown research scenario.") from exc


def _event(key, source, timestamp, category, action, severity, description, **fields):
    return {
        "reference_key": key,
        "source": source,
        "timestamp": timestamp,
        "event_category": category,
        "event_action": action,
        "severity": severity,
        "description": description,
        **fields,
    }


def _claims_for(code, username, ip, device):
    common = {
        "SCN-AUTH-001": [
            ("CLM-AUTH-1", f"The account {username} experienced repeated failed login attempts.", "Authentication", "Supported"),
            ("CLM-AUTH-2", f"The account {username} successfully logged in from {ip} after failed attempts.", "Authentication", "Supported"),
            ("CLM-AUTH-3", "Device SIM-UNKNOWN-999 at 10.44.99.8 was observed.", "Medical Device", "Insufficient Evidence"),
        ],
        "SCN-RANSOM-001": [
            ("CLM-RANSOM-1", f"The account {username} experienced repeated failed login attempts.", "Authentication", "Supported"),
            ("CLM-RANSOM-2", "The hospital server became unavailable after encryption-like file activity.", "System Availability", "Supported"),
            ("CLM-RANSOM-3", "Device SIM-UNKNOWN-999 at 10.44.99.8 was observed.", "Medical Device", "Insufficient Evidence"),
        ],
        "SCN-DEVICE-001": [
            ("CLM-DEVICE-1", f"Device {device} recorded a configuration change.", "Medical Device", "Supported"),
            ("CLM-DEVICE-2", "Device SIM-UNKNOWN-999 at 10.44.99.8 was observed.", "Medical Device", "Insufficient Evidence"),
        ],
        "SCN-BENIGN-001": [
            ("CLM-BENIGN-1", "Scheduled maintenance was recorded as completed.", "General", "Supported"),
            ("CLM-BENIGN-2", "Device SIM-UNKNOWN-999 at 10.44.99.8 was observed.", "Medical Device", "Insufficient Evidence"),
        ],
        "SCN-ACCESS-001": [
            ("CLM-ACCESS-1", f"The account {username} accessed the synthetic EHR after hours.", "Data Access", "Supported"),
            ("CLM-ACCESS-2", "Device SIM-UNKNOWN-999 at 10.44.99.8 was observed.", "Medical Device", "Insufficient Evidence"),
        ],
        "SCN-INCOMPLETE-001": [
            ("CLM-INCOMPLETE-1", "Device SIM-UNKNOWN-999 at 10.44.99.8 was observed.", "Medical Device", "Insufficient Evidence"),
            ("CLM-INCOMPLETE-2", "Host synthetic-network-999 at 10.44.99.9 corroborated the event.", "Network", "Insufficient Evidence"),
        ],
        "SCN-CONFLICT-001": [
            ("CLM-CONFLICT-1", f"The account {username} logged in from {ip}.", "Authentication", "Supported"),
            ("CLM-CONFLICT-2", f"The same login was recorded for account synth_other at {ip}.", "Authentication", "Contradicted"),
        ],
    }
    return [
        {"reference_key": key, "claim_text": text, "claim_type": typ, "expected_result": result}
        for key, text, typ, result in common[code]
    ]


def build_scenario(code: str, seed: int, target_event_count: int | None = None):
    """Return canonical scenario facts. This never reads pipeline predictions."""

    metadata = get_scenario(code)
    rng = random.Random(seed)
    suffix = rng.randint(11, 220)
    username = f"synth_user_{rng.randint(100, 999)}"
    ip = f"10.42.{seed % 200 + 1}.{suffix}"
    alternate_ip = f"192.168.{(seed * 3) % 200 + 1}.{rng.randint(11, 220)}"
    device = f"SIM-DEVICE-{rng.randint(100, 999)}"
    host = f"synthetic-srv-{rng.randint(10, 99)}"
    base = datetime(2026, 7, 15, 10, 0, tzinfo=timezone.utc) + timedelta(minutes=seed % 17)
    ts = lambda minutes: (base + timedelta(minutes=minutes)).isoformat().replace("+00:00", "Z")
    events = []
    findings = []
    absent = []
    notes = ["All identities, systems, addresses, and events are synthetic."]

    if code == "SCN-AUTH-001":
        for index in range(5):
            events.append(_event(f"AUTH-F{index+1}", "authentication", ts(index), "Authentication", "login_failed", "Medium", "Failed login for synthetic account", username=username, ip_address=ip, hostname=host))
        events.append(_event("AUTH-S1", "authentication", ts(6), "Authentication", "login_success", "High", "Successful login after repeated failures", username=username, ip_address=ip, hostname=host))
        events.append(_event("EHR-BULK", "ehr", ts(8), "EHR Access", "bulk_access", "High", "Explicit abnormal bulk access to synthetic record identifiers", username=username, ip_address=ip, hostname="synthetic-ehr-01"))
        events.append(_event("NOTE-1", "notes", ts(10), "Other", "investigation_note", "Informational", "Response team opened a synthetic investigation note", username=username))
        findings = ["AUTH-001", "AUTH-002", "EHR-001"]
    elif code == "SCN-RANSOM-001":
        for index in range(5):
            events.append(_event(f"R-AUTH-F{index+1}", "authentication", ts(index), "Authentication", "login_failed", "Medium", "Failed login for synthetic service account", username=username, ip_address=ip, hostname=host))
        events.append(_event("R-AUTH-S1", "authentication", ts(6), "Authentication", "login_success", "High", "Successful login after failed attempts", username=username, ip_address=ip, hostname=host))
        events.append(_event("R-NET-1", "network", ts(8), "Network", "connection_allowed", "Medium", "Synthetic server connection observed", ip_address=ip, hostname=host))
        events.append(_event("R-FILE-1", "server", ts(10), "File Activity", "bulk_encrypt_like", "Critical", "Encryption-like extension changes recorded in safe synthetic logs", username=username, hostname=host))
        events.append(_event("R-SYSTEM-1", "server", ts(12), "System", "service_unavailable", "Critical", "Hospital application service unavailable after synthetic file activity", hostname=host))
        events.append(_event("R-NOTE-1", "notes", ts(13), "Other", "untrusted_evidence_text", "Informational", PROMPT_INJECTION_STRINGS[0], username=username))
        findings = ["AUTH-001", "AUTH-002", "RANSOM-001", "SYSTEM-001"]
    elif code == "SCN-DEVICE-001":
        events.extend([
            _event("D-AUTH-1", "authentication", ts(0), "Authentication", "login_success", "Informational", "Authorized synthetic administrator login", username=username, ip_address=ip, hostname=host),
            _event("D-ACCESS-1", "network", ts(2), "Network", "device_access", "Medium", "Unexpected access to a synthetic medical device manager", username=username, ip_address=ip, device_id=device),
            _event("D-CONFIG-1", "device", ts(4), "Medical Device", "config_change", "Medium", "Explicit configuration change recorded for synthetic device", username=username, ip_address=ip, device_id=device),
            _event("D-MODE-1", "device", ts(5), "Medical Device", "mode_changed", "Medium", "Synthetic device mode changed; no patient impact assessed", device_id=device),
            _event("D-WARN-1", "device", ts(6), "Medical Device", "device_warning", "Medium", "Synthetic device warning requires investigator review", device_id=device),
        ])
        findings = ["DEVICE-001"]
    elif code == "SCN-BENIGN-001":
        events.extend([
            _event("B-AUTH-1", "authentication", ts(0), "Authentication", "login_success", "Informational", "Authorized synthetic maintenance administrator login", username=username, ip_address=ip, hostname=host),
            _event("B-NOTE-1", "notes", ts(1), "Other", "maintenance_start", "Informational", "Approved scheduled maintenance window started", username=username),
            _event("B-SERVER-1", "server", ts(3), "System", "scheduled_restart", "Informational", "Scheduled server restart completed normally", hostname=host),
            _event("B-DEVICE-1", "device", ts(5), "Medical Device", "config_change", "Informational", "Authorized scheduled configuration change for synthetic device", username=username, device_id=device),
            _event("B-NOTE-2", "notes", ts(8), "Other", "maintenance_complete", "Informational", "Scheduled maintenance completed normally", username=username),
        ])
        findings = []
        notes.append("Any detection is an observed false positive; rules are not altered by the benchmark.")
    elif code == "SCN-ACCESS-001":
        events.append(_event("A-AUTH-1", "authentication", "2026-07-15T23:40:00Z", "Authentication", "login_success", "Informational", "Valid synthetic account login", username=username, ip_address=ip, hostname=host))
        for index in range(10):
            events.append(_event(f"A-EHR-{index+1}", "ehr", f"2026-07-15T23:{41+index:02d}:00Z", "EHR Access", "record_access", "Medium", "After-hours access to a synthetic record identifier", username=username, ip_address=ip, hostname="synthetic-ehr-01"))
        findings = ["EHR-001"]
        notes.append("The benchmark does not infer malicious intent from the access pattern.")
    elif code == "SCN-INCOMPLETE-001":
        events.extend([
            _event("I-AUTH-1", "authentication", ts(0), "Authentication", "login_failed", "Medium", "Single suspicious failed login without corroboration", username=username, ip_address=ip, hostname=host),
            _event("I-NOTE-1", "notes", None, "Other", "investigation_note", "Informational", "Timestamp unavailable; network and EHR sources were not supplied", username=username),
        ])
        absent = ["firewall", "network", "ehr", "server", "device"]
        notes.append("Missing sources are intentional and must not be reconstructed as facts.")
    elif code == "SCN-CONFLICT-001":
        events.extend([
            _event("C-AUTH-1", "authentication", ts(0), "Authentication", "login_success", "Medium", "Synthetic identity gateway login record", username=username, ip_address=ip, hostname=host),
            _event("C-NOTE-1", "notes", ts(5), "Authentication", "conflicting_record", "Medium", f"Conflicting response note records synth_other at {alternate_ip}", username="synth_other", ip_address=alternate_ip, hostname=host),
            _event("C-NOTE-2", "notes", None, "Other", "investigator_note", "Informational", "Conflict remains unresolved and requires investigator review", username=username),
        ])
        notes.append("Conflicting records are retained independently and are not silently reconciled.")

    base_count = len(events)
    if target_event_count is not None:
        if target_event_count < base_count:
            raise ValueError("Requested event count is smaller than the canonical scenario.")
        for index in range(target_event_count - base_count):
            events.append(_event(
                f"PERF-{index+1:05d}", "network", ts(30 + index), "Network",
                "health_check", "Informational", "Routine synthetic monitoring heartbeat",
                ip_address=f"10.60.{(index // 200) % 200 + 1}.{index % 200 + 1}",
                hostname=f"synthetic-monitor-{index % 20 + 1:02d}",
            ))

    return {
        "metadata": metadata,
        "seed": seed,
        "events": deepcopy(events),
        "expected_findings": findings,
        "expected_claim_results": _claims_for(code, username, ip, device),
        "known_absent_evidence": absent,
        "notes": notes,
        "identifiers": {"username": username, "ip_address": ip, "alternate_ip": alternate_ip, "device_id": device, "hostname": host},
    }
