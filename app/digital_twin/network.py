"""Static private topology metadata; this module performs no network activity."""

from .foundation import hospital_foundation


def topology_for(hospital) -> dict:
    foundation = hospital_foundation(hospital)
    return {
        "hospital": {"reference": hospital.twin_reference, "name": hospital.name, "status": hospital.status},
        "zones": [
            {
                "name": name,
                "cidr": cidr,
                "systems": [item.system_reference for item in hospital.systems if item.network_zone == name],
                "devices": [item.device_reference for item in hospital.devices if item.network_zone == name],
            }
            for segment in foundation["networks"]
            for name, cidr in ((segment["name"], segment["cidr"]),)
        ],
        "connections": [
            {"from": "Clinical Network", "to": "Server Network", "via": "Firewall"},
            {"from": "Administration Network", "to": "Server Network", "via": "Firewall"},
            {"from": "Security Network", "to": "Server Network", "via": "Firewall"},
            {"from": "Medical Device Network", "to": "Security Network", "via": "Firewall", "purpose": "synthetic telemetry only"},
        ],
        "workstations": foundation["workstations"],
        "users": foundation["users"],
        "departments": foundation["departments"],
        "expected_communications": foundation["communications"],
        "notice": "Synthetic private topology metadata only; no network discovery or traffic is performed.",
    }
