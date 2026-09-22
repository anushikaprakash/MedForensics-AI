"""Independent event-role ground-truth annotation."""

from . import ANNOTATION_RULE_VERSION


ROLE_LABELS = {
    "intentional_benign": (0, "NORMAL"),
    "hard_negative": (0, "NORMAL"),
    "insufficient_evidence": (0, "NORMAL"),
    "credential_failure_burst": (1, "AUTHENTICATION_ANOMALY"),
    "credential_success_after_failures": (1, "AUTHENTICATION_ANOMALY"),
    "blocked_scan_burst": (2, "NETWORK_ANOMALY"),
    "host_sweep": (2, "NETWORK_ANOMALY"),
    "abnormal_ehr_access": (3, "SUSPICIOUS_EHR_ACCESS"),
    "ehr_access_burst": (3, "SUSPICIOUS_EHR_ACCESS"),
    "rapid_file_change": (4, "FILE_RANSOMWARE_ACTIVITY"),
    "ransom_note_indicator": (4, "FILE_RANSOMWARE_ACTIVITY"),
    "unauthorized_device_change": (5, "MEDICAL_DEVICE_CONFIGURATION_ACTIVITY"),
    "unscheduled_availability_loss": (6, "SYSTEM_AVAILABILITY_INCIDENT"),
}


def annotate(event: dict) -> dict:
    role = event.get("ground_truth_event_role")
    if role not in ROLE_LABELS:
        raise ValueError(f"Unclassifiable generated event role: {role!r}")
    label_id, label_name = ROLE_LABELS[role]
    return {
        "label_id": label_id,
        "label_name": label_name,
        "annotation_basis": f"event-role:{role}",
        "annotation_rule_version": ANNOTATION_RULE_VERSION,
        "ground_truth_event_role": role,
    }
