"""Default fictional medical-device assets; no clinical measurements are produced."""

DEVICE_TEMPLATES = (
    ("Patient Monitor", "Synthetic Patient Monitor", "PM-SIM-001", "10.10.50.21", "Medical Device Network", "3.8.1", "High"),
    ("Infusion Pump", "Synthetic Infusion Pump", "IP-SIM-001", "10.10.50.22", "Medical Device Network", "2.7.4", "Critical"),
    ("ECG Monitor", "Synthetic ECG Monitor", "ECG-SIM-001", "10.10.50.23", "Medical Device Network", "4.2.0", "High"),
    ("Smart Bed", "Synthetic Smart Bed", "BED-SIM-001", "10.10.50.24", "Medical Device Network", "1.9.6", "Medium"),
    ("Nurse Station Terminal", "Synthetic Nurse Station", "NURSE-SIM-001", "10.10.50.30", "Medical Device Network", "11.2.5", "High"),
)

# Stable logical placement for telemetry-only simulation objects.
DEVICE_CONTEXT = {
    "PM-SIM-001": {"id": "DEV-MON-001", "department_id": "DEPT-EMER-001", "location": "Synthetic Emergency Bay 1", "monitoring_system_id": "SYS-SEC-001"},
    "IP-SIM-001": {"id": "DEV-PUMP-001", "department_id": "DEPT-NUR-001", "location": "Synthetic Nursing Ward A", "monitoring_system_id": "SYS-SEC-001"},
    "ECG-SIM-001": {"id": "DEV-ECG-001", "department_id": "DEPT-EMER-001", "location": "Synthetic Emergency Bay 2", "monitoring_system_id": "SYS-SEC-001"},
    "BED-SIM-001": {"id": "DEV-BED-001", "department_id": "DEPT-NUR-001", "location": "Synthetic Nursing Ward A", "monitoring_system_id": "SYS-SEC-001"},
    "NURSE-SIM-001": {"id": "DEV-NURSE-001", "department_id": "DEPT-NUR-001", "location": "Synthetic Nurse Station A", "monitoring_system_id": "SYS-SEC-001"},
}
