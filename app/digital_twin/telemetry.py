"""Deterministic synthetic cybersecurity telemetry generation.

The generator returns metadata records only. It never opens a socket, discovers a
device, sends a packet, changes a system, or produces clinical measurements.
"""

import random
from datetime import datetime, timedelta, timezone

from .registry import scenario_for


def _asset_maps(hospital):
    systems = {item.system_type: item for item in hospital.systems}
    devices = {item.device_type: item for item in hospital.devices}
    return systems, devices


def generate_telemetry(hospital, scenario_code: str, seed: int) -> list[dict]:
    """Return the complete deterministic event sequence for one scenario seed."""

    scenario_for(scenario_code)
    systems, devices = _asset_maps(hospital)
    randomizer = random.Random(seed)
    day_offset = randomizer.randint(0, 20)
    base = datetime(2026, 8, 1, 9, 0, tzinfo=timezone.utc) + timedelta(days=day_offset)
    source_ip = f"10.10.30.{100 + randomizer.randint(1, 30)}"
    suspicious_user = f"synthetic.user{randomizer.randint(10, 99)}"
    records = []

    def add(offset, asset, category, action, severity, message, **fields):
        is_device = hasattr(asset, "device_reference")
        reference = asset.device_reference if is_device else asset.system_reference
        records.append({
            "source_type": "Medical Device" if is_device else "System",
            "source_reference": reference,
            "simulated_timestamp": None if offset is None else base + timedelta(seconds=offset),
            "event_category": category,
            "event_action": action,
            "severity": severity,
            "username": fields.get("username"),
            "ip_address": fields.get("ip_address") or asset.ip_address,
            "hostname": fields.get("hostname") or (None if is_device else asset.hostname),
            "device_id": asset.device_id if is_device else fields.get("device_id"),
            "message": message,
            "payload": {
                "synthetic": True,
                "scenario_code": scenario_code,
                "scenario_version": "1.0",
                "source_reference": reference,
            },
        })

    auth = systems["Authentication Server"]
    ehr = systems["EHR Server"]
    file_server = systems["File Server"]
    app_server = systems["Application Server"]
    firewall = systems["Firewall"]
    security = systems["Security Monitoring Server"]
    pump = devices["Infusion Pump"]
    monitor = devices["Patient Monitor"]

    if scenario_code == "SIM-NORMAL-001":
        add(0, auth, "Authentication", "login_success", "Informational", "Authorized routine login succeeded.", username="nurse.synthetic", ip_address="10.10.30.20")
        add(60, ehr, "EHR Access", "record_view", "Informational", "Authorized synthetic EHR record view recorded.", username="nurse.synthetic")
        add(120, monitor, "Medical Device", "device_connected", "Informational", "Routine synthetic device connection recorded.")
        add(150, pump, "Medical Device", "authorized_settings_review", "Informational", "Authorized routine settings review completed; no setting changed.", username="device.admin")
        add(180, firewall, "Network", "connection_allowed", "Informational", "Routine internal connection allowed.", ip_address="10.10.30.20", hostname="mch-ehr-01")
        add(240, app_server, "System", "scheduled_task_completed", "Informational", "Scheduled synthetic server task completed.")
        add(300, monitor, "Medical Device", "heartbeat_received", "Informational", "Routine synthetic device heartbeat received.")
    elif scenario_code == "SIM-RANSOM-001":
        for index in range(5):
            add(index * 25, auth, "Authentication", "login_failed", "Medium", "Synthetic login failed.", username=suspicious_user, ip_address=source_ip)
        add(135, auth, "Authentication", "login_success", "High", "Synthetic login success followed repeated failures.", username=suspicious_user, ip_address=source_ip)
        add(150, app_server, "System", "application_access", "Medium", "Synthetic application server access recorded after unusual login.", username=suspicious_user, ip_address=source_ip)
        add(160, ehr, "EHR Access", "record_view", "High", "Synthetic EHR access recorded after unusual login; no clinical content included.", username=suspicious_user, ip_address=source_ip)
        add(170, file_server, "File Activity", "file_access", "Medium", "Synthetic file access recorded.", username=suspicious_user)
        add(180, firewall, "Network", "connection_blocked", "Medium", "Outbound connection blocked by synthetic policy.", ip_address="10.10.20.30", hostname="external-sim.invalid")
        for index in range(10):
            add(190 + index * 12, file_server, "File Activity", "bulk_encrypt", "High", f"Synthetic encryption indicator for fictional file set {index + 1}.", username=suspicious_user)
        add(325, security, "Security", "ransom_note_indicator", "Critical", "Synthetic ransom note indicator detected; no malware or executable content exists.")
        add(335, pump, "Medical Device", "settings_accessed", "Medium", "Unexpected synthetic device settings access recorded; no command was sent.", username=suspicious_user)
        add(345, pump, "Configuration Change", "config_change", "High", "Unexpected synthetic device configuration change label recorded; no device was modified.", username=suspicious_user)
        add(360, file_server, "Availability", "service_stopped", "Critical", "Synthetic file service stopped and unavailable.")
        add(380, app_server, "Availability", "service_unavailable", "High", "Synthetic application unavailable event recorded.")
        add(400, security, "Security", "incident_response_started", "Informational", "Synthetic incident-response workflow event recorded.")
    elif scenario_code == "SIM-AUTH-001":
        for index in range(6):
            add(index * 45, auth, "Authentication", "login_failed", "Medium", "Synthetic login failed.", username=suspicious_user, ip_address=source_ip)
        add(300, auth, "Authentication", "login_success", "High", "Synthetic login success followed repeated failures.", username=suspicious_user, ip_address=source_ip)
    elif scenario_code == "SIM-EHR-001":
        base = base.replace(hour=23, minute=30)
        add(0, auth, "Authentication", "login_success", "Medium", "Synthetic after-hours authentication succeeded.", username=suspicious_user, ip_address=source_ip)
        for index in range(11):
            add(30 + index * 35, ehr, "EHR Access", "bulk_record_view", "High", f"Unauthorized synthetic access to fictional record REC-TEST-{index + 1:03d}; no clinical content included.", username=suspicious_user, ip_address=source_ip)
        add(450, auth, "Authentication", "logout", "Informational", "Synthetic user logout recorded.", username=suspicious_user, ip_address=source_ip)
    elif scenario_code == "SIM-DEVICE-001":
        add(0, pump, "Medical Device", "device_connected", "Informational", "Normal synthetic device connection recorded.")
        add(45, auth, "Authentication", "admin_login_success", "Informational", "Authorized synthetic device administrator login.", username="device.admin")
        add(90, auth, "Authentication", "unexpected_login_success", "High", "Unexpected synthetic device authentication.", username=suspicious_user, ip_address=source_ip)
        add(135, pump, "Medical Device", "settings_accessed", "Medium", "Synthetic device settings interface accessed; no control command was sent.", username=suspicious_user)
        add(180, pump, "Configuration Change", "config_change", "High", "Unauthorized synthetic device configuration change recorded; no real equipment was modified.", username=suspicious_user)
        add(225, pump, "Medical Device", "service_warning", "Medium", "Synthetic device service warning recorded; no clinical effect inferred.")
        add(270, pump, "Medical Device", "device_reconnected", "Informational", "Synthetic device reconnect recorded.")
    elif scenario_code == "SIM-NETWORK-001":
        targets = ["mch-auth-01", "mch-ehr-01", "mch-file-01", "mch-app-01", "mch-sec-01"]
        for index in range(12):
            add(index * 20, firewall, "Network", "connection_blocked", "Medium", "Synthetic internal connection blocked during scan-pattern simulation.", ip_address=source_ip, hostname=targets[index % len(targets)])
        add(260, auth, "Authentication", "login_failed", "Medium", "Synthetic authentication attempt from scan source failed.", username=suspicious_user, ip_address=source_ip)
        add(280, app_server, "System", "server_access_denied", "High", "Synthetic application server access denied.", username=suspicious_user, ip_address=source_ip)
    elif scenario_code == "SIM-INCOMPLETE-001":
        add(0, auth, "Authentication", "login_failed", "Low", "Sparse synthetic login failure with incomplete context.", username=suspicious_user, ip_address=source_ip)
        add(None, pump, "Medical Device", "status_observed", "Informational", "Synthetic device status record intentionally lacks a timestamp.")

    for index, record in enumerate(records, 1):
        record["sequence_number"] = index
        record["event_identifier"] = f"{scenario_code}-S{seed}-E{index:04d}"
    return records
