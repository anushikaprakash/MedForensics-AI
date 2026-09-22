"""Transactional orchestration for local synthetic digital-twin simulations."""

import json
from datetime import datetime, timezone

from flask import current_app
from sqlalchemy import text

from app.cases.services import create_case
from app.extensions import db
from app.models import CaseAssignment
from app.security.audit import record_event

from .constants import SCENARIO_VERSION, SYNTHETIC_WARNING
from .devices import DEVICE_CONTEXT, DEVICE_TEMPLATES
from .foundation import hospital_foundation, validate_foundation
from .hospital import HOSPITAL_DESCRIPTION, HOSPITAL_NAME
from .ingestion import process_pending_batches, queue_generated_telemetry
from .models import DigitalTwinHospital, SimulationSession, TwinMedicalDevice, TwinSystem
from .registry import scenario_for
from .scenario_runner import run_step
from .systems import SYSTEM_CONTEXT, SYSTEM_TEMPLATES
from .validators import validate_session_options


class DigitalTwinServiceError(RuntimeError):
    """A safe simulation-orchestration failure."""


def ensure_digital_twin_allowed() -> None:
    # Unit-level domain/service tests may exercise deterministic Meridian logic
    # through an isolated TESTING app without granting MedForensics route ownership.
    if not current_app.config.get("DIGITAL_TWIN_ENABLED") and not current_app.config.get("TESTING"):
        raise DigitalTwinServiceError("The digital twin is disabled in this environment.")


def _reference(kind: str, prefix: str, now=None) -> str:
    year = (now or datetime.now(timezone.utc)).year
    number = db.session.execute(text(
        "INSERT INTO digital_twin_sequences(kind,year,last_number) VALUES(:kind,:year,1) "
        "ON CONFLICT(kind,year) DO UPDATE SET last_number=last_number+1 RETURNING last_number"
    ), {"kind": kind, "year": year}).scalar_one()
    return f"{prefix}-{year}-{number:04d}"


def setup_demo_hospital(actor=None) -> tuple[DigitalTwinHospital, bool]:
    """Idempotently create the bounded Meridian digital-twin topology."""

    ensure_digital_twin_allowed()
    existing = db.session.scalar(db.select(DigitalTwinHospital).where(DigitalTwinHospital.name == HOSPITAL_NAME))
    actor_name = getattr(actor, "display_name", None) or "Local Digital Twin Setup"
    hospital = existing or DigitalTwinHospital(
        twin_reference=_reference("hospital", "DT"),
        name=HOSPITAL_NAME,
        description=HOSPITAL_DESCRIPTION,
        status="Ready",
        simulation_seed=42,
        created_by_id=getattr(actor, "id", None),
        created_by=actor_name,
    )
    if not existing:
        db.session.add(hospital)
    db.session.flush()
    existing_systems = {row.hostname: row for row in hospital.systems}
    for system_type, name, hostname, ip_address, zone, criticality in SYSTEM_TEMPLATES:
        system = existing_systems.get(hostname)
        context = SYSTEM_CONTEXT[hostname]
        metadata = {
            "synthetic": True, "telemetry_only": True,
            "stable_asset_id": context["id"], "department_id": context["department_id"],
            "dependency_ids": context["dependencies"], "purpose": context["purpose"],
        }
        if system:
            system.system_type, system.name, system.ip_address = system_type, name, ip_address
            system.network_zone, system.criticality = zone, criticality
            system.metadata_json = json.dumps(metadata, sort_keys=True)
            continue
        db.session.add(TwinSystem(
            hospital_id=hospital.id,
            system_reference=_reference("system", "SYS"),
            system_type=system_type,
            name=name,
            hostname=hostname,
            ip_address=ip_address,
            network_zone=zone,
            criticality=criticality,
            status="Online",
            metadata_json=json.dumps(metadata, sort_keys=True),
        ))
    existing_devices = {row.device_id: row for row in hospital.devices}
    for device_type, name, device_id, ip_address, zone, firmware, criticality in DEVICE_TEMPLATES:
        device = existing_devices.get(device_id)
        context = DEVICE_CONTEXT[device_id]
        metadata = {
            "synthetic": True, "clinical_measurements": False,
            "control_capability": False, "stable_asset_id": context["id"],
            "telemetry_only": True, "department_id": context["department_id"],
            "logical_location": context["location"],
            "monitoring_system_id": context["monitoring_system_id"],
        }
        if device:
            device.device_type, device.device_name, device.ip_address = device_type, name, ip_address
            device.network_zone, device.firmware_version = zone, firmware
            device.criticality = criticality
            device.metadata_json = json.dumps(metadata, sort_keys=True)
            continue
        db.session.add(TwinMedicalDevice(
            hospital_id=hospital.id,
            device_reference=_reference("device", "DEV"),
            device_type=device_type,
            device_name=name,
            device_id=device_id,
            ip_address=ip_address,
            network_zone=zone,
            firmware_version=firmware,
            criticality=criticality,
            status="Online",
            metadata_json=json.dumps(metadata, sort_keys=True),
        ))
    db.session.flush()
    validate_foundation(
        system_names={row[1] for row in SYSTEM_TEMPLATES},
        device_zones={row[4] for row in DEVICE_TEMPLATES},
    )
    db.session.commit()
    for system in hospital.systems:
        record_event(
            "Synthetic system created", "Digital Twin", "Success", user=actor,
            target_type="TwinSystem", target_id=system.id, target_reference=system.system_reference,
            details={"system_type": system.system_type, "network_zone": system.network_zone},
        )
    for device in hospital.devices:
        record_event(
            "Synthetic device created", "Digital Twin", "Success", user=actor,
            target_type="TwinMedicalDevice", target_id=device.id, target_reference=device.device_reference,
            details={"device_type": device.device_type, "network_zone": device.network_zone},
        )
    record_event(
        "Digital twin configured", "Digital Twin", "Success", user=actor,
        target_type="DigitalTwinHospital", target_id=hospital.id,
        target_reference=hospital.twin_reference,
        details={"hospital": hospital.name, "systems": len(SYSTEM_TEMPLATES), "devices": len(DEVICE_TEMPLATES)},
    )
    # Building the manifest here is an additional post-persistence integrity check.
    hospital_foundation(hospital)
    return hospital, not bool(existing)


def _create_simulation_case(hospital, scenario, actor):
    actor_name = getattr(actor, "display_name", None) or "Local Simulator"
    case = create_case(
        title=f"[DIGITAL TWIN] {scenario.name}",
        hospital_name=hospital.name,
        incident_type=scenario.incident_type,
        description=(
            "[MEDFORENSICS_DIGITAL_TWIN] Environment: Synthetic Digital Twin. "
            f"Scenario: {scenario.code} version {SCENARIO_VERSION}. {SYNTHETIC_WARNING} "
            "This case contains cybersecurity telemetry only and makes no clinical or patient-impact conclusion."
        ),
        status="Under Investigation",
        priority=scenario.priority,
        investigator_name=actor_name,
        is_research_case=True,
    )
    db.session.flush()
    if actor is not None and getattr(actor, "role", None) == "Investigator":
        db.session.add(CaseAssignment(
            case_id=case.id,
            user_id=actor.id,
            access_level="Owner",
            assigned_by_id=actor.id,
            is_active=True,
        ))
    return case


def create_session(hospital, data: dict, actor, *, parent=None) -> SimulationSession:
    ensure_digital_twin_allowed()
    options = validate_session_options(data)
    scenario = scenario_for(options["scenario_code"])
    case = _create_simulation_case(hospital, scenario, actor)
    session = SimulationSession(
        session_reference=_reference("session", "SIM"),
        hospital_id=hospital.id,
        case_id=case.id,
        parent_session_id=parent.id if parent else None,
        scenario_version=SCENARIO_VERSION,
        created_by_id=getattr(actor, "id", None),
        created_by=getattr(actor, "display_name", None) or "Local Simulator",
        **options,
    )
    db.session.add(session)
    db.session.flush()
    case.description += f" Simulation Session: {session.session_reference}."
    db.session.commit()
    record_event(
        "Simulation session created", "Digital Twin", "Success", user=actor,
        case_id=case.id, target_type="SimulationSession", target_id=session.id,
        target_reference=session.session_reference,
        details={
            "scenario": session.scenario_code, "version": session.scenario_version,
            "seed": session.random_seed, "speed": session.speed_multiplier,
            "batch_size": session.batch_size, "auto_ingest": session.auto_ingest,
            "auto_parse": session.auto_parse, "auto_timeline": session.auto_timeline,
            "auto_detection": session.auto_detection,
        },
    )
    return session


def _derived_analysis(session) -> None:
    if not session.auto_parse or not session.ingested_event_count:
        return
    if session.auto_timeline:
        from app.timeline.services import build_timeline
        build_timeline(session.case)
    if session.auto_detection:
        from app.detection.services import run_detection
        run_detection(session.case)


def advance_session(session, actor):
    if session.status in {"Stopped", "Failed", "Completed"}:
        raise DigitalTwinServiceError("This session cannot be advanced from its current state.")
    first_step = session.started_at is None
    if first_step:
        session.started_at = datetime.now(timezone.utc)
    session.status = "Running"
    session.hospital.status = "Running"
    db.session.commit()
    rows = run_step(session)
    if session.auto_ingest:
        process_pending_batches(session)
        _derived_analysis(session)
    else:
        queue_generated_telemetry(session)
    generated_batch_ids = {row.batch_id for row in rows if row.batch_id is not None}
    generated_batches = [batch for batch in session.batches if batch.id in generated_batch_ids]
    if first_step:
        record_event(
            "Simulation started", "Digital Twin", "Success", user=actor,
            case_id=session.case_id, target_type="SimulationSession", target_id=session.id,
            target_reference=session.session_reference,
            details={"scenario": session.scenario_code, "seed": session.random_seed},
        )
    if generated_batches:
        record_event(
            "Evidence batches generated", "Digital Twin", "Success", user=actor,
            case_id=session.case_id, target_type="SimulationSession", target_id=session.id,
            target_reference=session.session_reference,
            details={"batch_count": len(generated_batches), "events": len(rows)},
        )
    if session.status == "Completed":
        session.hospital.status = "Ready"
        db.session.commit()
    record_event(
        "Simulation advanced", "Digital Twin", "Success", user=actor,
        case_id=session.case_id, target_type="SimulationSession", target_id=session.id,
        target_reference=session.session_reference,
        details={"generated_this_step": len(rows), "generated_total": session.generated_event_count, "status": session.status},
    )
    return session


def pause_session(session, actor):
    if session.status != "Running":
        raise DigitalTwinServiceError("Only a running session can be paused.")
    session.status = "Paused"
    session.paused_at = datetime.now(timezone.utc)
    session.hospital.status = "Paused"
    db.session.commit()
    record_event("Simulation paused", "Digital Twin", user=actor, case_id=session.case_id, target_type="SimulationSession", target_id=session.id, target_reference=session.session_reference)
    return session


def resume_session(session, actor):
    if session.status != "Paused":
        raise DigitalTwinServiceError("Only a paused session can be resumed.")
    session.paused_at = None
    result = advance_session(session, actor)
    record_event("Simulation resumed", "Digital Twin", user=actor, case_id=session.case_id, target_type="SimulationSession", target_id=session.id, target_reference=session.session_reference)
    return result


def stop_session(session, actor):
    if session.status in {"Stopped", "Completed", "Failed"}:
        raise DigitalTwinServiceError("This session is already terminal.")
    session.status = "Stopped"
    session.completed_at = datetime.now(timezone.utc)
    session.hospital.status = "Ready"
    db.session.commit()
    record_event("Simulation stopped", "Digital Twin", user=actor, case_id=session.case_id, target_type="SimulationSession", target_id=session.id, target_reference=session.session_reference)
    return session


def replay_session(session, actor) -> SimulationSession:
    """Create a linked reproduction session; source telemetry and evidence stay unchanged."""

    replay = create_session(session.hospital, {
        "scenario_code": session.scenario_code,
        "speed_multiplier": session.speed_multiplier,
        "random_seed": session.random_seed,
        "batch_size": session.batch_size,
        "auto_ingest": session.auto_ingest,
        "auto_parse": session.auto_parse,
        "auto_timeline": session.auto_timeline,
        "auto_detection": session.auto_detection,
    }, actor, parent=session)
    record_event(
        "Simulation replay created", "Digital Twin", user=actor,
        case_id=replay.case_id, target_type="SimulationSession", target_id=replay.id,
        target_reference=replay.session_reference, details={"source_session": session.session_reference},
    )
    return replay


def ingest_pending(session, actor):
    evidence = process_pending_batches(session)
    _derived_analysis(session)
    record_event(
        "Simulation evidence ingested", "Digital Twin", user=actor,
        case_id=session.case_id, target_type="SimulationSession", target_id=session.id,
        target_reference=session.session_reference, details={"evidence_batches": len(evidence)},
    )
    return evidence


def generate_session_report(session, actor):
    from app.reports.services import create_configuration, generate_report
    configuration = create_configuration(session.case, {
        "report_title": f"Synthetic Digital Twin Investigation {session.session_reference}",
        "report_type": "Full Forensic Investigation Report",
        "purpose": f"{SYNTHETIC_WARNING} Session {session.session_reference}; scenario {session.scenario_code}.",
        "prepared_for": "MedForensics AI Digital Twin Demonstration",
        "prepared_by": getattr(actor, "display_name", None) or session.created_by,
        "organization_name": "MedForensics AI",
    })
    report = generate_report(session.case, configuration)
    record_event(
        "Simulation report generated", "Digital Twin", user=actor,
        case_id=session.case_id, target_type="ReportGenerationRun", target_id=report.id,
        target_reference=report.run_reference, details={"session": session.session_reference},
    )
    return report
