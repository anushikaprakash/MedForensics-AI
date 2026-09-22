"""Allowlisted values and safety boundaries for MF-EDGE/1.0."""

PROTOCOL_VERSION = "MF-EDGE/1.0"
GATEWAY_VERSION = "15.0"
HARDWARE_TYPES = (
    "Virtual Device",
    "ESP32 Synthetic IoMT Device",
)
TRANSPORTS = ("Virtual", "USB Serial")
DEVICE_STATUSES = ("Provisioned", "Connected", "Idle", "Offline", "Revoked", "Error")
SESSION_STATUSES = ("Connected", "Active", "Completed", "Disconnected", "Failed")
EVENT_TYPES = (
    "device_started", "device_stopped", "heartbeat", "authentication_success",
    "authentication_failure", "configuration_access", "configuration_change",
    "service_started", "service_stopped", "network_status", "device_warning",
    "device_disconnected", "demo_marker",
)
CATEGORIES = (
    "Authentication", "Network", "Medical Device", "Configuration Change",
    "System", "Security", "Availability",
)
SEVERITIES = ("Informational", "Low", "Medium", "High", "Critical")
TIME_SOURCES = ("Gateway UTC", "Device Relative Time", "Simulation Time")
PROHIBITED_CLINICAL_KEYS = frozenset({
    "patient_name", "patient_id", "mrn", "diagnosis", "medication", "dosage",
    "prescription", "date_of_birth", "phone", "address", "clinical_note",
})
TOP_LEVEL_KEYS = frozenset({
    "protocol", "sequence", "device_uptime_ms", "event_type", "category",
    "severity", "message", "metadata",
})
PHYSICAL_PENDING = "Physical Hardware Validation: PENDING"
VIRTUAL_PASSED = "Virtual Edge Validation: PASSED"
SYNTHETIC_EDGE_WARNING = (
    "This source contains synthetic cybersecurity telemetry from the optional "
    "MedForensics edge lab. It is not a clinical device or real hospital source."
)
