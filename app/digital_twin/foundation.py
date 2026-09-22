"""Deterministic, queryable, synthetic-only Meridian hospital domain model.

All relationships are contextual simulation metadata. They implement no real
network, authentication, clinical workflow, treatment, or device control.
"""

from copy import deepcopy

from .devices import DEVICE_CONTEXT, DEVICE_TEMPLATES
from .systems import SYSTEM_CONTEXT, SYSTEM_TEMPLATES


ENVIRONMENT = {
    "id": "ENV-MERIDIAN-001", "name": "Meridian Care Hospital Digital Twin",
    "version": "2.0", "synthetic": True, "fictional": True,
    "external_connections": False,
}

DEPARTMENTS = (
    {"id": "DEPT-EMER-001", "name": "Emergency / Clinical Care"},
    {"id": "DEPT-GEN-001", "name": "General Medicine"},
    {"id": "DEPT-NUR-001", "name": "Nursing"},
    {"id": "DEPT-LAB-001", "name": "Laboratory"},
    {"id": "DEPT-PHARM-001", "name": "Pharmacy"},
    {"id": "DEPT-ADM-001", "name": "Administration"},
    {"id": "DEPT-IT-001", "name": "Information Technology"},
    {"id": "DEPT-SEC-001", "name": "Security Operations"},
)

NETWORK_SEGMENTS = (
    {"id": "NET-CLIN-001", "name": "Clinical Network", "cidr": "10.10.10.0/24", "purpose": "Clinical workstations only"},
    {"id": "NET-SRV-001", "name": "Server Network", "cidr": "10.10.20.0/24", "purpose": "Synthetic hospital services"},
    {"id": "NET-ADMIN-001", "name": "Administration Network", "cidr": "10.10.30.0/24", "purpose": "Administrative workstations"},
    {"id": "NET-SEC-001", "name": "Security Network", "cidr": "10.10.40.0/24", "purpose": "Management and monitoring"},
    {"id": "NET-MED-001", "name": "Medical Device Network", "cidr": "10.10.50.0/24", "purpose": "Simulated telemetry sources only"},
)

WORKSTATIONS = (
    {"id": "WS-DOC-001", "name": "Synthetic Doctor Workstation", "type": "Doctor Workstation", "department_id": "DEPT-GEN-001", "network_id": "NET-CLIN-001", "permitted_roles": ("doctor",), "normal_system_ids": ("SYS-AUTH-001", "SYS-EHR-001", "SYS-FILE-001")},
    {"id": "WS-NUR-001", "name": "Synthetic Nurse Workstation", "type": "Nurse Workstation", "department_id": "DEPT-NUR-001", "network_id": "NET-CLIN-001", "permitted_roles": ("nurse",), "normal_system_ids": ("SYS-AUTH-001", "SYS-EHR-001")},
    {"id": "WS-ADM-001", "name": "Synthetic Administrative Workstation", "type": "Administrative Workstation", "department_id": "DEPT-ADM-001", "network_id": "NET-ADMIN-001", "permitted_roles": ("administrative staff",), "normal_system_ids": ("SYS-AUTH-001", "SYS-APP-001")},
    {"id": "WS-IT-001", "name": "Synthetic IT Administration Workstation", "type": "IT Administration Workstation", "department_id": "DEPT-IT-001", "network_id": "NET-SEC-001", "permitted_roles": ("IT administrator",), "normal_system_ids": ("SYS-AUTH-001", "SYS-BACKUP-001", "SYS-SEC-001", "SYS-FW-001")},
    {"id": "WS-SOC-001", "name": "Synthetic Security Analyst Workstation", "type": "Security Analyst Workstation", "department_id": "DEPT-SEC-001", "network_id": "NET-SEC-001", "permitted_roles": ("security analyst",), "normal_system_ids": ("SYS-AUTH-001", "SYS-SEC-001")},
    {"id": "WS-NURSE-STATION-001", "name": "Synthetic Nurse Station Workstation", "type": "Nurse Station", "department_id": "DEPT-NUR-001", "network_id": "NET-CLIN-001", "permitted_roles": ("nurse",), "normal_system_ids": ("SYS-AUTH-001", "SYS-EHR-001")},
)

SYNTHETIC_USERS = (
    {"id": "USER-DOC-001", "display_name": "Dr. Mira Meridian", "identity_type": "human", "role": "doctor", "department_id": "DEPT-GEN-001", "workstation_ids": ("WS-DOC-001",), "active": True, "synthetic": True},
    {"id": "USER-NUR-001", "display_name": "Nurse Nova Meridian", "identity_type": "human", "role": "nurse", "department_id": "DEPT-NUR-001", "workstation_ids": ("WS-NUR-001", "WS-NURSE-STATION-001"), "active": True, "synthetic": True},
    {"id": "USER-ADM-001", "display_name": "Avery Meridian", "identity_type": "human", "role": "administrative staff", "department_id": "DEPT-ADM-001", "workstation_ids": ("WS-ADM-001",), "active": True, "synthetic": True},
    {"id": "USER-IT-001", "display_name": "Ira Meridian", "identity_type": "human", "role": "IT administrator", "department_id": "DEPT-IT-001", "workstation_ids": ("WS-IT-001",), "active": True, "synthetic": True},
    {"id": "USER-SOC-001", "display_name": "Sage Meridian", "identity_type": "human", "role": "security analyst", "department_id": "DEPT-SEC-001", "workstation_ids": ("WS-SOC-001",), "active": True, "synthetic": True},
    {"id": "USER-SVC-001", "display_name": "Meridian Backup Service", "identity_type": "service", "role": "service account", "department_id": "DEPT-IT-001", "workstation_ids": (), "service_ids": ("SVC-BACKUP-001",), "normal_system_ids": ("SYS-FILE-001", "SYS-BACKUP-001"), "active": True, "synthetic": True},
)

SERVICES = (
    {"id": "SVC-BACKUP-001", "name": "Synthetic Scheduled Backup Service", "department_id": "DEPT-IT-001", "service_account_id": "USER-SVC-001", "source_system_ids": ("SYS-FILE-001",), "target_system_ids": ("SYS-BACKUP-001",), "synthetic": True},
)

ALLOWED_ROLES = {"doctor", "nurse", "IT administrator", "security analyst", "administrative staff", "service account"}


class FoundationValidationError(ValueError):
    """Raised when a deterministic foundation definition is inconsistent."""


def _system_definitions():
    rows = []
    for system_type, name, hostname, ip_address, network, criticality in SYSTEM_TEMPLATES:
        context = SYSTEM_CONTEXT[hostname]
        rows.append({
            "id": context["id"], "name": name, "type": system_type,
            "hostname": hostname, "ip_address": ip_address, "network": network,
            "department_id": context["department_id"], "purpose": context["purpose"],
            "dependency_ids": context["dependencies"], "criticality": criticality,
            "synthetic": True,
        })
    return tuple(rows)


def _device_definitions():
    rows = []
    for device_type, name, device_id, ip_address, network, firmware, criticality in DEVICE_TEMPLATES:
        context = DEVICE_CONTEXT[device_id]
        rows.append({
            "id": context["id"], "name": name, "type": device_type,
            "device_id": device_id, "ip_address": ip_address, "network": network,
            "department_id": context["department_id"], "location": context["location"],
            "monitoring_system_id": context["monitoring_system_id"],
            "firmware": firmware, "criticality": criticality, "synthetic": True,
            "telemetry_only": True, "control_capability": False,
        })
    return tuple(rows)


SYSTEMS = _system_definitions()
MEDICAL_DEVICES = _device_definitions()

EXPECTED_COMMUNICATIONS = tuple(
    {"source_id": workstation["id"], "target_id": target_id, "purpose": "normal synthetic access"}
    for workstation in WORKSTATIONS for target_id in workstation["normal_system_ids"]
) + (
    {"source_id": "SYS-EHR-001", "target_id": "SYS-DB-001", "purpose": "logical application dependency"},
    {"source_id": "SVC-BACKUP-001", "target_id": "SYS-FILE-001", "purpose": "synthetic backup source"},
    {"source_id": "SVC-BACKUP-001", "target_id": "SYS-BACKUP-001", "purpose": "synthetic backup destination"},
) + tuple(
    {"source_id": device["id"], "target_id": device["monitoring_system_id"], "purpose": "synthetic security telemetry"}
    for device in MEDICAL_DEVICES
)


def _raw_definition() -> dict:
    return {
        "environment": ENVIRONMENT, "departments": DEPARTMENTS,
        "networks": NETWORK_SEGMENTS, "workstations": WORKSTATIONS,
        "users": SYNTHETIC_USERS, "services": SERVICES, "systems": SYSTEMS,
        "devices": MEDICAL_DEVICES, "communications": EXPECTED_COMMUNICATIONS,
    }


def validate_foundation(definition=None, *, system_names=None, device_zones=None) -> None:
    """Validate identifiers and every domain relationship; never ignore bad refs."""
    data = definition or _raw_definition()
    entity_groups = ("departments", "networks", "workstations", "users", "services", "systems", "devices")
    ids = [row["id"] for group in entity_groups for row in data[group]]
    if len(ids) != len(set(ids)):
        raise FoundationValidationError("Digital Twin entity identifiers must be unique.")
    known_ids = set(ids)
    department_ids = {row["id"] for row in data["departments"]}
    network_by_name = {row["name"]: row["id"] for row in data["networks"]}
    network_ids = set(network_by_name.values())
    workstation_by_id = {row["id"]: row for row in data["workstations"]}
    workstation_ids = set(workstation_by_id)
    system_ids = {row["id"] for row in data["systems"]}
    service_ids = {row["id"] for row in data["services"]}
    user_by_id = {row["id"]: row for row in data["users"]}

    for group in ("workstations", "users", "services", "systems", "devices"):
        for row in data[group]:
            if row["department_id"] not in department_ids:
                raise FoundationValidationError(f"Unknown department on {row['id']}.")
    for row in data["workstations"]:
        if row["network_id"] not in network_ids:
            raise FoundationValidationError(f"Unknown network segment on {row['id']}.")
        if not set(row["normal_system_ids"]) <= system_ids:
            raise FoundationValidationError(f"Unknown expected-access system on {row['id']}.")
    for row in data["users"]:
        if row["role"] not in ALLOWED_ROLES:
            raise FoundationValidationError(f"Unknown synthetic user role on {row['id']}.")
        if not set(row.get("workstation_ids", ())) <= workstation_ids:
            raise FoundationValidationError(f"Unknown workstation reference on {row['id']}.")
        if any(row["role"] not in workstation_by_id[item]["permitted_roles"] for item in row.get("workstation_ids", ())):
            raise FoundationValidationError(f"User role is not permitted on an assigned workstation for {row['id']}.")
        if not set(row.get("service_ids", ())) <= service_ids:
            raise FoundationValidationError(f"Unknown service reference on {row['id']}.")
        if not set(row.get("normal_system_ids", ())) <= system_ids:
            raise FoundationValidationError(f"Unknown expected-access system on {row['id']}.")
    for row in data["systems"]:
        if row["network"] not in network_by_name:
            raise FoundationValidationError(f"Unknown network segment on {row['id']}.")
        dependencies = row["dependency_ids"]
        if len(dependencies) != len(set(dependencies)):
            raise FoundationValidationError(f"Duplicate system dependency on {row['id']}.")
        if row["id"] in dependencies or not set(dependencies) <= system_ids:
            raise FoundationValidationError(f"Invalid system dependency on {row['id']}.")
    for row in data["devices"]:
        if row["network"] not in network_by_name:
            raise FoundationValidationError(f"Unknown network segment on {row['id']}.")
        if row["monitoring_system_id"] not in system_ids:
            raise FoundationValidationError(f"Unknown monitoring system on {row['id']}.")
    for row in data["services"]:
        account = user_by_id.get(row["service_account_id"])
        if account is None or account["identity_type"] != "service":
            raise FoundationValidationError(f"Unknown service account on {row['id']}.")
        if row["id"] not in account.get("service_ids", ()):
            raise FoundationValidationError(f"Service account relationship is not reciprocal on {row['id']}.")
        if not set(row["source_system_ids"] + row["target_system_ids"]) <= system_ids:
            raise FoundationValidationError(f"Unknown service system on {row['id']}.")
    pairs = [(row["source_id"], row["target_id"]) for row in data["communications"]]
    if len(pairs) != len(set(pairs)):
        raise FoundationValidationError("Expected communication relationships must be unique.")
    if any(source not in known_ids or target not in known_ids for source, target in pairs):
        raise FoundationValidationError("Expected communication references an unknown entity.")
    dependency_graph = {row["id"]: row["dependency_ids"] for row in data["systems"]}
    visiting, visited = set(), set()

    def visit(system_id):
        if system_id in visiting:
            raise FoundationValidationError("System dependencies must not contain cycles.")
        if system_id in visited:
            return
        visiting.add(system_id)
        for dependency_id in dependency_graph[system_id]:
            visit(dependency_id)
        visiting.remove(system_id)
        visited.add(system_id)

    for system_id in dependency_graph:
        visit(system_id)
    if system_names is not None and {row["name"] for row in data["systems"]} != set(system_names):
        raise FoundationValidationError("Persisted systems do not match the Meridian definition.")
    if device_zones is not None and not set(device_zones) <= set(network_by_name):
        raise FoundationValidationError("A medical device references an unknown network segment.")


def hospital_foundation(hospital=None) -> dict:
    """Return an isolated, deterministic presentation and simulation manifest."""
    system_names = {row.name for row in hospital.systems} if hospital is not None else None
    device_zones = {row.network_zone for row in hospital.devices} if hospital is not None else None
    data = _raw_definition()
    validate_foundation(data, system_names=system_names, device_zones=device_zones)
    result = deepcopy(data)
    network_names = {row["id"]: row["name"] for row in result["networks"]}
    department_names = {row["id"]: row["name"] for row in result["departments"]}
    system_names_by_id = {row["id"]: row["name"] for row in result["systems"]}
    for row in result["workstations"]:
        row["network"] = network_names[row["network_id"]]
        row["department"] = department_names[row["department_id"]]
        row["systems"] = tuple(system_names_by_id[item] for item in row["normal_system_ids"])
    for row in result["users"]:
        row["department"] = department_names[row["department_id"]]
        row["workstations"] = row["workstation_ids"]
    result.update({
        "fictional": result["environment"]["fictional"],
        "external_connections": result["environment"]["external_connections"],
    })
    return result


class MeridianDomain:
    """Small read-only query layer for future deterministic simulation logic."""

    def __init__(self, hospital=None):
        self._data = hospital_foundation(hospital)

    def _one(self, group, entity_id):
        row = next((item for item in self._data[group] if item["id"] == entity_id), None)
        return deepcopy(row) if row else None

    def manifest(self):
        """Return a defensive copy of the validated domain definition."""
        return deepcopy(self._data)

    def user_by_id(self, user_id):
        return self._one("users", user_id)

    def workstation_by_id(self, workstation_id):
        return self._one("workstations", workstation_id)

    def users_by_role(self, role):
        return deepcopy([row for row in self._data["users"] if row["role"] == role])

    def users_by_department(self, department_id):
        return deepcopy([row for row in self._data["users"] if row["department_id"] == department_id])

    def assigned_workstations(self, user_id):
        user = self.user_by_id(user_id)
        return [] if not user else [self.workstation_by_id(item) for item in user["workstation_ids"]]

    def normal_systems_for_user(self, user_id):
        user = self.user_by_id(user_id)
        if not user:
            return []
        system_ids = set(user.get("normal_system_ids", ()))
        for workstation in self.assigned_workstations(user_id):
            system_ids.update(workstation["normal_system_ids"])
        return deepcopy([row for row in self._data["systems"] if row["id"] in system_ids])

    def system_dependencies(self, system_id):
        system = self._one("systems", system_id)
        return [] if not system else deepcopy([
            row for row in self._data["systems"] if row["id"] in system["dependency_ids"]
        ])

    def devices_by_network(self, network_id):
        network = self._one("networks", network_id)
        return [] if not network else deepcopy([
            row for row in self._data["devices"] if row["network"] == network["name"]
        ])

    def assets_by_network(self, network_id):
        network = self._one("networks", network_id)
        if not network:
            return {"systems": [], "devices": [], "workstations": []}
        return deepcopy({
            "systems": [row for row in self._data["systems"] if row["network"] == network["name"]],
            "devices": [row for row in self._data["devices"] if row["network"] == network["name"]],
            "workstations": [row for row in self._data["workstations"] if row["network_id"] == network_id],
        })
