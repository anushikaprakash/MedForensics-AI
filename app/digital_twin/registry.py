"""Single registry for supported, versioned digital-twin scenarios."""

from dataclasses import dataclass

from .constants import SCENARIO_VERSION


@dataclass(frozen=True)
class ScenarioDefinition:
    code: str
    name: str
    description: str
    incident_type: str
    priority: str
    research_scenario_code: str


SCENARIOS = {
    item.code: item for item in (
        ScenarioDefinition("SIM-NORMAL-001", "Normal Operations", "Routine authentication, EHR, device, and network telemetry.", "Other", "Low", "SCN-BENIGN-001"),
        ScenarioDefinition("SIM-RANSOM-001", "Ransomware Progression", "Synthetic multi-stage authentication, file, security, and availability indicators.", "Ransomware", "Critical", "SCN-RANSOM-001"),
        ScenarioDefinition("SIM-AUTH-001", "Authentication Anomaly", "Repeated failures followed by a successful login from the same synthetic source.", "Unauthorized Access", "High", "SCN-AUTH-001"),
        ScenarioDefinition("SIM-EHR-001", "Unusual EHR Access", "Synthetic after-hours access to multiple fictional EHR records.", "Unauthorized Access", "High", "SCN-EHR-001"),
        ScenarioDefinition("SIM-DEVICE-001", "Medical Device Configuration", "Unauthorized configuration changes to synthetic device assets.", "Medical Device Tampering", "Critical", "SCN-DEVICE-001"),
        ScenarioDefinition("SIM-NETWORK-001", "Network Scan Pattern", "Firewall telemetry resembling a synthetic internal scan pattern.", "Network Intrusion", "High", "SCN-NETWORK-001"),
        ScenarioDefinition("SIM-INCOMPLETE-001", "Incomplete Evidence", "Deliberately sparse records and one unresolved timestamp for gap handling.", "Other", "Medium", "SCN-INCOMPLETE-001"),
    )
}


def scenario_for(code: str) -> ScenarioDefinition:
    try:
        return SCENARIOS[code]
    except KeyError as error:
        raise ValueError("Select a supported digital-twin scenario.") from error


def registry_manifest() -> list[dict]:
    return [
        {
            "scenario_code": item.code,
            "name": item.name,
            "description": item.description,
            "incident_type": item.incident_type,
            "version": SCENARIO_VERSION,
            "research_scenario_code": item.research_scenario_code,
        }
        for item in SCENARIOS.values()
    ]
