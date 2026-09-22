"""Self-AI scenario adapter using established MedForensics event semantics."""

from datetime import datetime, timedelta, timezone
import random


FAMILY_PLANS = {
    "SF-BENIGN-OPERATIONS": [("intentional_benign", 20)],
    "SF-BENIGN-MAINTENANCE": [("hard_negative", 20)],
    "SF-AUTHENTICATION-SEQUENCE": [("credential_failure_burst", 42), ("credential_success_after_failures", 3), ("hard_negative", 5)],
    "SF-NETWORK-ACTIVITY": [("blocked_scan_burst", 35), ("host_sweep", 10), ("hard_negative", 5)],
    "SF-EHR-ACCESS": [("ehr_access_burst", 40), ("abnormal_ehr_access", 5), ("hard_negative", 5)],
    "SF-RANSOMWARE-PROGRESSION": [("rapid_file_change", 28), ("ransom_note_indicator", 2), ("credential_failure_burst", 5), ("blocked_scan_burst", 5), ("abnormal_ehr_access", 4), ("unauthorized_device_change", 5), ("unscheduled_availability_loss", 7), ("intentional_benign", 4)],
    "SF-MEDICAL-DEVICE-CONFIGURATION": [("unauthorized_device_change", 45), ("hard_negative", 5)],
    "SF-SYSTEM-AVAILABILITY": [("unscheduled_availability_loss", 45), ("hard_negative", 5)],
    "SF-INCOMPLETE-EVIDENCE": [("insufficient_evidence", 20)],
    "SF-CONFLICTING-EVIDENCE": [("insufficient_evidence", 20)],
}

FAMILY_SOURCE_CODES = {
    "SF-BENIGN-OPERATIONS": "SIM-NORMAL-001",
    "SF-BENIGN-MAINTENANCE": "SCN-BENIGN-001",
    "SF-AUTHENTICATION-SEQUENCE": "SIM-AUTH-001",
    "SF-NETWORK-ACTIVITY": "SIM-NETWORK-001",
    "SF-EHR-ACCESS": "SIM-EHR-001",
    "SF-RANSOMWARE-PROGRESSION": "SIM-RANSOM-001",
    "SF-MEDICAL-DEVICE-CONFIGURATION": "SIM-DEVICE-001",
    "SF-SYSTEM-AVAILABILITY": "SCN-RANSOM-001",
    "SF-INCOMPLETE-EVIDENCE": "SIM-INCOMPLETE-001",
    "SF-CONFLICTING-EVIDENCE": "SCN-CONFLICT-001",
}


def _observable(role, rng, index):
    suffix = rng.randint(1000, 9999)
    username = f"synthetic.user{rng.randint(10, 999)}"
    ip = (f"10.{rng.randint(10, 200)}.{rng.randint(0, 254)}.{rng.randint(1, 254)}" if rng.random() < .86 else f"198.51.100.{rng.randint(1, 254)}")
    host = f"synthetic-host-{rng.randint(1, 120):03d}"
    device = f"SIM-DEVICE-{rng.randint(1, 80):03d}"
    base = {"actor": username if rng.random() < .35 else None, "username": username, "ip_address": ip, "hostname": host, "device_id": None}
    if role == "credential_failure_burst": return {**base, "event_category":"Authentication","event_action":"login_failed","severity":rng.choice(["Low","Medium","High"]),"description":"Synthetic login attempt failed."}
    if role == "credential_success_after_failures": return {**base,"event_category":"Authentication","event_action":"login_success","severity":"High","description":"Synthetic login succeeded after earlier attempts."}
    if role in ("blocked_scan_burst","host_sweep"): return {**base,"username":None,"event_category":"Network","event_action":"connection_blocked","severity":rng.choice(["Medium","High"]),"description":"Synthetic firewall connection was blocked."}
    if role in ("abnormal_ehr_access","ehr_access_burst"): return {**base,"event_category":"EHR Access","event_action":rng.choice(["record_view","bulk_record_view"]),"severity":rng.choice(["Medium","High"]),"description":"Controlled access to fictional EHR record identifier."}
    if role == "rapid_file_change": return {**base,"ip_address":None,"event_category":"File Activity","event_action":rng.choice(["file_rename","extension_change","bulk_file_change"]),"severity":rng.choice(["High","Critical"]),"description":"Rapid synthetic file modification activity recorded."}
    if role == "ransom_note_indicator": return {**base,"username":None,"ip_address":None,"event_category":"Malware","event_action":"note_indicator","severity":"Critical","description":"Synthetic extortion-note-style indicator recorded; no executable content."}
    if role == "unauthorized_device_change": return {**base,"hostname":None,"device_id":device,"event_category":rng.choice(["Medical Device","Configuration Change"]),"event_action":rng.choice(["config_change","firmware_change","calibration_change","mode_changed","access_control_change"]),"severity":rng.choice(["Medium","High"]),"description":"Unexpected synthetic device setting change recorded."}
    if role == "unscheduled_availability_loss": return {**base,"username":None,"ip_address":None,"event_category":rng.choice(["System","Other"]),"event_action":rng.choice(["service_stopped","service_unavailable","system_offline","connection_lost","device_disconnected"]),"severity":rng.choice(["Medium","High","Critical"]),"description":"Unscheduled synthetic service availability loss recorded."}
    if role == "hard_negative":
        choices = [
            {**base,"event_category":"Authentication","event_action":"login_failed","severity":"Low","description":"Isolated failed login followed by authorized workflow."},
            {**base,"event_category":"Network","event_action":"connection_blocked","severity":"Informational","description":"Approved maintenance connectivity was blocked by policy."},
            {**base,"event_category":"EHR Access","event_action":"bulk_record_view","severity":"Informational","description":"Authorized synthetic administrative record review."},
            {**base,"hostname":None,"device_id":device,"event_category":"Configuration Change","event_action":"config_change","severity":"Informational","description":"Scheduled authorized synthetic device configuration change."},
            {**base,"username":None,"event_category":"System","event_action":"scheduled_restart","severity":"Informational","description":"Scheduled maintenance shutdown and recovery completed."},
            {**base,"ip_address":None,"event_category":"File Activity","event_action":"bulk_file_change","severity":"Informational","description":"Authorized synthetic archival file changes completed."},
            {**base,"username":None,"ip_address":None,"event_category":"Malware","event_action":"alert_validation","severity":"Informational","description":"Benign synthetic security alert validation completed."},
            {**base,"username":None,"ip_address":None,"event_category":"System","event_action":"service_unavailable","severity":"Low","description":"Transient synthetic availability probe false alarm; service remained operational."},
        ]
        return rng.choice(choices)
    if role == "insufficient_evidence": return {**base,"event_category":rng.choice(["Authentication","Other","Medical Device"]),"event_action":"status_observed","severity":"Unknown","description":f"Sparse or conflicting synthetic observation {suffix}; investigator review required."}
    choices = [
        {**base,"event_category":"Authentication","event_action":"login_success","severity":"Informational","description":"Authorized routine synthetic login succeeded."},
        {**base,"event_category":"Network","event_action":"connection_allowed","severity":"Informational","description":"Routine internal synthetic connection allowed."},
        {**base,"event_category":"EHR Access","event_action":"record_view","severity":"Informational","description":"Authorized fictional EHR record view."},
        {**base,"hostname":None,"device_id":device,"event_category":"Medical Device","event_action":"heartbeat_received","severity":"Informational","description":"Routine synthetic device heartbeat received."},
        {**base,"username":None,"event_category":"System","event_action":"scheduled_task_completed","severity":"Informational","description":"Scheduled synthetic task completed normally."},
    ]
    return rng.choice(choices)


def generate_instance(family_id: str, seed: int, instance_index: int, limit=None):
    if family_id not in FAMILY_PLANS: raise ValueError("Unsupported scenario family")
    rng = random.Random(seed)
    instance_id = f"MFAI-SCN-{instance_index:05d}"
    environment_id = f"MFAI-HOSP-{seed % 97:02d}"
    start = datetime(2026, 1, 1, tzinfo=timezone.utc) + timedelta(days=seed % 330, hours=rng.randint(0, 23), minutes=rng.randint(0, 59))
    roles = [role for role, count in FAMILY_PLANS[family_id] for _ in range(count)]
    rng.shuffle(roles)
    if limit is not None: roles = roles[:limit]
    events=[]; elapsed=0
    for index, role in enumerate(roles, 1):
        elapsed += rng.randint(3, 75)
        observable = _observable(role, rng, index)
        # Preserve same identities/hosts in bursts often enough for sequential features.
        if index > 1 and role == roles[index-2] and rng.random() < .8:
            prior=events[-1]["observable"]
            for key in ("username","ip_address","hostname","device_id"):
                if prior.get(key): observable[key]=prior[key]
        timestamp = None if family_id == "SF-INCOMPLETE-EVIDENCE" and index % 5 == 0 else start + timedelta(seconds=elapsed)
        events.append({"source_event_id":f"{instance_id}-E{index:04d}","timestamp":timestamp.isoformat().replace("+00:00","Z") if timestamp else None,"source_system":f"Synthetic {observable['event_category']} Source {seed % 31:02d}","observable":observable,"ground_truth_event_role":role})
    return {"scenario_instance_id":instance_id,"replay_lineage_id":instance_id,"family_id":family_id,"source_scenario_code":FAMILY_SOURCE_CODES[family_id],"seed":seed,"environment_id":environment_id,"start":events[0]["timestamp"] if events else None,"end":events[-1]["timestamp"] if events else None,"events":events}
