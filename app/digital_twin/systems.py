"""Default non-clinical system assets for Meridian Care Hospital."""

SYSTEM_TEMPLATES = (
    ("Firewall", "Meridian Edge Firewall", "FW-SIM-01", "10.10.40.1", "Security Network", "Critical"),
    ("Authentication Server", "Identity and Access Server", "AUTH-SRV-01", "10.10.20.10", "Server Network", "Critical"),
    ("EHR Server", "Synthetic EHR Server", "EHR-SRV-01", "10.10.20.20", "Server Network", "Critical"),
    ("File Server", "Clinical File Server", "FILE-SRV-01", "10.10.20.30", "Server Network", "High"),
    ("Application Server", "Hospital Application Server", "APP-SRV-01", "10.10.20.40", "Server Network", "High"),
    ("Database Server", "Synthetic Clinical Database Server", "DB-SRV-01", "10.10.20.50", "Server Network", "Critical"),
    ("Backup Server", "Synthetic Backup Server", "BACKUP-SRV-01", "10.10.20.60", "Server Network", "High"),
    ("Pharmacy System", "Synthetic Pharmacy System", "PHARM-SRV-01", "10.10.20.70", "Server Network", "High"),
    ("Laboratory System", "Synthetic Laboratory System", "LAB-SRV-01", "10.10.20.80", "Server Network", "High"),
    ("Security Monitoring Server", "Security Monitoring Server", "SEC-SRV-01", "10.10.40.10", "Security Network", "Critical"),
)

# Stable simulation-domain context keyed by the persisted synthetic hostname.
# Dependencies are logical relationships only; no service connection is made.
SYSTEM_CONTEXT = {
    "FW-SIM-01": {"id": "SYS-FW-001", "purpose": "Synthetic network security boundary", "department_id": "DEPT-SEC-001", "dependencies": ()},
    "AUTH-SRV-01": {"id": "SYS-AUTH-001", "purpose": "Synthetic identity and authentication context", "department_id": "DEPT-IT-001", "dependencies": ()},
    "EHR-SRV-01": {"id": "SYS-EHR-001", "purpose": "Synthetic electronic health-record application context", "department_id": "DEPT-GEN-001", "dependencies": ("SYS-AUTH-001", "SYS-DB-001")},
    "FILE-SRV-01": {"id": "SYS-FILE-001", "purpose": "Synthetic clinical file-service context", "department_id": "DEPT-GEN-001", "dependencies": ("SYS-AUTH-001",)},
    "APP-SRV-01": {"id": "SYS-APP-001", "purpose": "Synthetic administrative application context", "department_id": "DEPT-ADM-001", "dependencies": ("SYS-AUTH-001", "SYS-DB-001")},
    "DB-SRV-01": {"id": "SYS-DB-001", "purpose": "Synthetic application data-store context; contains no real records", "department_id": "DEPT-IT-001", "dependencies": ()},
    "BACKUP-SRV-01": {"id": "SYS-BACKUP-001", "purpose": "Synthetic backup destination context", "department_id": "DEPT-IT-001", "dependencies": ("SYS-AUTH-001",)},
    "PHARM-SRV-01": {"id": "SYS-PHARM-001", "purpose": "Synthetic pharmacy cybersecurity context only", "department_id": "DEPT-PHARM-001", "dependencies": ("SYS-AUTH-001", "SYS-DB-001")},
    "LAB-SRV-01": {"id": "SYS-LAB-001", "purpose": "Synthetic laboratory cybersecurity context only", "department_id": "DEPT-LAB-001", "dependencies": ("SYS-AUTH-001", "SYS-DB-001")},
    "SEC-SRV-01": {"id": "SYS-SEC-001", "purpose": "Synthetic security logging and monitoring context", "department_id": "DEPT-SEC-001", "dependencies": ("SYS-AUTH-001",)},
}
