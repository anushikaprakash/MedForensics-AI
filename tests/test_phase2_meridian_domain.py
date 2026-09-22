"""Phase 2 relationship-aware Meridian domain validation."""

from copy import deepcopy
import json

import pytest

from app.digital_twin.foundation import (
    FoundationValidationError, MeridianDomain, hospital_foundation,
    validate_foundation,
)
from app.digital_twin.services import setup_demo_hospital
from meridian_app import create_meridian_app
from app.extensions import db
from app.models import User


def _admin():
    return db.session.scalar(db.select(User).where(User.username == "test-admin"))


def test_phase2_domain_loads_with_unique_stable_ids_and_departments(app):
    hospital, _ = setup_demo_hospital(_admin())
    first, second = hospital_foundation(hospital), hospital_foundation(hospital)
    assert first == second and first["environment"]["id"] == "ENV-MERIDIAN-001"
    groups = ("departments", "networks", "workstations", "users", "services", "systems", "devices")
    ids = [row["id"] for group in groups for row in first[group]]
    assert len(ids) == len(set(ids))
    assert len(first["departments"]) == 8


def test_query_layer_resolves_users_roles_departments_and_assignments(app):
    hospital, _ = setup_demo_hospital(_admin())
    domain = MeridianDomain(hospital)
    doctor = domain.user_by_id("USER-DOC-001")
    assert doctor["role"] == "doctor" and doctor["identity_type"] == "human"
    assert [row["id"] for row in domain.users_by_role("nurse")] == ["USER-NUR-001"]
    assert {row["id"] for row in domain.users_by_department("DEPT-NUR-001")} == {"USER-NUR-001"}
    assert [row["id"] for row in domain.assigned_workstations("USER-DOC-001")] == ["WS-DOC-001"]
    assert domain.user_by_id("USER-MISSING") is None


def test_query_layer_resolves_normal_access_dependencies_and_network_assets(app):
    hospital, _ = setup_demo_hospital(_admin())
    domain = MeridianDomain(hospital)
    assert {row["id"] for row in domain.normal_systems_for_user("USER-DOC-001")} == {
        "SYS-AUTH-001", "SYS-EHR-001", "SYS-FILE-001",
    }
    assert {row["id"] for row in domain.system_dependencies("SYS-EHR-001")} == {
        "SYS-AUTH-001", "SYS-DB-001",
    }
    assert len(domain.devices_by_network("NET-MED-001")) == 5
    assets = domain.assets_by_network("NET-SEC-001")
    assert {row["id"] for row in assets["workstations"]} == {"WS-IT-001", "WS-SOC-001"}


def test_service_account_and_expected_communications_resolve(app):
    hospital, _ = setup_demo_hospital(_admin())
    data = hospital_foundation(hospital)
    account = next(row for row in data["users"] if row["id"] == "USER-SVC-001")
    service = next(row for row in data["services"] if row["id"] == "SVC-BACKUP-001")
    assert account["identity_type"] == "service" and account["service_ids"] == ("SVC-BACKUP-001",)
    assert service["service_account_id"] == account["id"]
    assert service["source_system_ids"] == ("SYS-FILE-001",)
    assert service["target_system_ids"] == ("SYS-BACKUP-001",)
    assert {("SVC-BACKUP-001", "SYS-BACKUP-001"), ("DEV-ECG-001", "SYS-SEC-001")} <= {
        (row["source_id"], row["target_id"]) for row in data["communications"]
    }


def test_persisted_assets_carry_domain_context_without_rewriting_evidence(app):
    hospital, _ = setup_demo_hospital(_admin())
    system_metadata = [json.loads(row.metadata_json) for row in hospital.systems]
    device_metadata = [json.loads(row.metadata_json) for row in hospital.devices]
    assert all(row["stable_asset_id"].startswith("SYS-") for row in system_metadata)
    assert all(row["dependency_ids"] is not None for row in system_metadata)
    assert all(row["stable_asset_id"].startswith("DEV-") for row in device_metadata)
    assert all(row["telemetry_only"] and not row["control_capability"] for row in device_metadata)


def test_synthetic_identities_are_not_medforensics_login_accounts(app):
    data = hospital_foundation()
    synthetic_ids = {row["id"] for row in data["users"]}
    app_usernames = set(db.session.scalars(db.select(User.username)).all())
    assert synthetic_ids.isdisjoint(app_usernames)
    assert {row["role"] for row in data["users"]}.isdisjoint({"Administrator", "Investigator", "Reviewer"})


@pytest.mark.parametrize(
    ("mutator", "message"),
    (
        (lambda data: data["users"][0].update({"department_id": "DEPT-MISSING"}), "Unknown department"),
        (lambda data: data["users"][0].update({"workstation_ids": ("WS-MISSING",)}), "Unknown workstation"),
        (lambda data: data["users"][0].update({"workstation_ids": ("WS-IT-001",)}), "role is not permitted"),
        (lambda data: data["workstations"][0].update({"network_id": "NET-MISSING"}), "Unknown network"),
        (lambda data: data["workstations"][0].update({"normal_system_ids": ("SYS-MISSING",)}), "Unknown expected-access"),
        (lambda data: data["systems"][0].update({"dependency_ids": ("SYS-MISSING",)}), "Invalid system dependency"),
        (lambda data: data["systems"][1].update({"dependency_ids": ("SYS-EHR-001",)}), "must not contain cycles"),
        (lambda data: data["systems"][2].update({"dependency_ids": ("SYS-AUTH-001", "SYS-AUTH-001")}), "Duplicate system dependency"),
        (lambda data: data["devices"][0].update({"network": "Missing Network"}), "Unknown network"),
        (lambda data: data["users"][0].update({"id": data["users"][1]["id"]}), "identifiers must be unique"),
        (lambda data: data["communications"].append(deepcopy(data["communications"][0])), "relationships must be unique"),
    ),
)
def test_invalid_domain_references_fail_clearly(mutator, message):
    data = hospital_foundation()
    # Convert immutable tuples only at the outer level for deliberate test mutation.
    data = {key: list(value) if isinstance(value, tuple) else value for key, value in data.items()}
    mutator(data)
    with pytest.raises(FoundationValidationError, match=message):
        validate_foundation(data)


def test_phase2_relationship_sections_render(client, app):
    hospital, _ = setup_demo_hospital(_admin())
    meridian = create_meridian_app({"TESTING": True, "SECRET_KEY": app.config["SECRET_KEY"],
        "SQLALCHEMY_DATABASE_URI": app.config["SQLALCHEMY_DATABASE_URI"],
        "UPLOAD_FOLDER": app.config["UPLOAD_FOLDER"], "WTF_CSRF_ENABLED": False})
    meridian_client = meridian.test_client()
    meridian_client.post('/login', data={'username':'test-admin','password':'Harbor Quartz 47! Beacon'})
    response = meridian_client.get(f"/digital-twin/{hospital.id}/topology")
    assert response.status_code == 200
    assert b"Logical departments" in response.data
    assert b"Expected communication context" in response.data
    assert b"WS-DOC-001" in response.data and b"SYS-EHR-001" in response.data
