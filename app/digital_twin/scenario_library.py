"""Versioned safe scenario definitions for the Meridian scenario engine."""

from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class IncidentScenarioDefinition:
    scenario_id: str
    name: str
    description: str
    version: str = "1.0"
    enabled: bool = True
    target_kind: str = "user"
    synthetic_only: bool = True


_DEFINITIONS = (
    IncidentScenarioDefinition("SCN-NORMAL-001", "Normal Hospital Day", "Phase 3 normal activity without incident injection.", target_kind="none"),
    IncidentScenarioDefinition("SCN-RANSOMWARE-001", "Ransomware-Like Incident", "Telemetry indicators consistent with ransomware-like progression; no encryption or malware."),
    IncidentScenarioDefinition("SCN-EHR-ACCESS-001", "Unauthorized EHR Access", "Unusual synthetic record access outside normal role context."),
    IncidentScenarioDefinition("SCN-CREDENTIAL-001", "Credential Compromise", "Authentication and access telemetry consistent with possible credential compromise."),
    IncidentScenarioDefinition("SCN-INSIDER-001", "Insider Misuse", "Authorized identity with unusual access volume and context; intent is not inferred."),
    IncidentScenarioDefinition("SCN-NETWORK-001", "Network Intrusion", "Synthetic connection-attempt and policy telemetry; no scan or packets."),
    IncidentScenarioDefinition("SCN-DEVICE-001", "Medical Device Configuration Tampering", "Suspicious configuration telemetry for a simulated device; no control action.", target_kind="device"),
    IncidentScenarioDefinition("SCN-EXFILTRATION-001", "Data Exfiltration-Like Activity", "Unusual access, export and outbound-transfer indicators; no data transfer."),
    IncidentScenarioDefinition("SCN-AMBIGUOUS-001", "Incomplete / Ambiguous Incident", "Sparse suspicious telemetry with an explicit collection gap and no definitive conclusion."),
    IncidentScenarioDefinition("SCN-CONFLICT-001", "Conflicting Evidence", "Two synthetic sources retain an unresolved account of the same logical session."),
)

SCENARIO_LIBRARY = {item.scenario_id: item for item in _DEFINITIONS}


class ScenarioDefinitionError(ValueError):
    """Raised for unknown or disabled Phase 5 scenario definitions."""


def scenario_definition(scenario_id: str) -> IncidentScenarioDefinition:
    try:
        definition = SCENARIO_LIBRARY[scenario_id]
    except KeyError as error:
        raise ScenarioDefinitionError("Select a registered Phase 5 scenario.") from error
    if not definition.enabled:
        raise ScenarioDefinitionError("The selected scenario is disabled.")
    return definition


def scenario_manifest() -> list[dict]:
    return [asdict(SCENARIO_LIBRARY[key]) for key in sorted(SCENARIO_LIBRARY)]
