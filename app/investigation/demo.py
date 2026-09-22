"""Final synthetic demonstration preparation and readiness checks."""

from __future__ import annotations

import os
from pathlib import Path

from flask import current_app

from app.demo import DEMO_FILES, DEMO_MARKER, DEMO_TITLE, setup_demo
from app.digital_twin.models import DigitalTwinHospital
from app.digital_twin.services import setup_demo_hospital
from app.edge.models import EdgeDevice
from app.edge.provisioning import provision_device
from app.extensions import db
from app.models import Case, Evidence, User
from app.research.models import SyntheticScenario
from app.research.services import sync_scenarios


FINAL_EDGE_NAME = "Meridian Final Demo Virtual Edge"


def ensure_demo_environment() -> None:
    if current_app.config.get("ENVIRONMENT_NAME") not in {"development", "testing"}:
        raise RuntimeError("Final demo preparation is restricted to development and testing.")
    if not current_app.config.get("FINAL_DEMO_ENABLED", True):
        raise RuntimeError("Final demo preparation is disabled by configuration.")


def _state(label: str, status: str, detail: str, ready: bool) -> dict:
    return {"label": label, "status": status, "detail": detail, "ready": ready}


def demo_readiness() -> dict:
    demo_case = db.session.scalar(db.select(Case).where(Case.title == DEMO_TITLE))
    valid_demo_case = bool(demo_case and DEMO_MARKER in (demo_case.description or ""))
    evidence_count = (
        db.session.scalar(db.select(db.func.count(Evidence.id)).where(Evidence.case_id == demo_case.id)) or 0
        if valid_demo_case else 0
    )
    admin_count = db.session.scalar(
        db.select(db.func.count(User.id)).where(User.role == "Administrator", User.is_active.is_(True))
    ) or 0
    investigator_count = db.session.scalar(
        db.select(db.func.count(User.id)).where(User.role == "Investigator", User.is_active.is_(True))
    ) or 0
    hospital = db.session.scalar(db.select(DigitalTwinHospital).order_by(DigitalTwinHospital.id))
    virtual_edge = None
    if valid_demo_case:
        virtual_edge = db.session.scalar(
            db.select(EdgeDevice).where(
                EdgeDevice.assigned_case_id == demo_case.id,
                EdgeDevice.hardware_type == "Virtual Device",
            )
        )
    database_ready = True
    try:
        db.session.execute(db.text("SELECT 1"))
    except Exception:
        database_ready = False
    report_root = Path(current_app.config["REPORT_FOLDER"])
    report_ready = report_root.is_dir() and os.access(report_root, os.R_OK | os.W_OK)
    ai_enabled = bool(current_app.config.get("AI_ENABLED"))
    research_count = db.session.scalar(db.select(db.func.count(SyntheticScenario.id))) or 0
    checks = [
        _state("Environment Ready", "Ready" if current_app.config.get("ENVIRONMENT_NAME") in {"development", "testing"} else "Not Ready", "Development/testing synthetic mode", current_app.config.get("ENVIRONMENT_NAME") in {"development", "testing"}),
        _state("Admin Account Available", "Ready" if admin_count else "Not Ready", f"{admin_count} active Administrator account(s)", bool(admin_count)),
        _state("Investigator Account Available", "Ready" if investigator_count else "Needs Attention", f"{investigator_count} active Investigator account(s); an Administrator can still demonstrate the full workflow", bool(investigator_count)),
        _state("Synthetic Case Ready", "Ready" if valid_demo_case else "Not Ready", demo_case.case_number if valid_demo_case else "Reserved Meridian case not prepared", valid_demo_case),
        _state("Evidence Dataset Ready", "Ready" if evidence_count == len(DEMO_FILES) else "Not Ready", f"{evidence_count}/{len(DEMO_FILES)} synthetic raw evidence items", evidence_count == len(DEMO_FILES)),
        _state("Digital Twin Ready", "Ready" if hospital else ("Disabled" if not current_app.config.get("DIGITAL_TWIN_ENABLED") else "Not Ready"), hospital.twin_reference if hospital else "Synthetic hospital topology not prepared", bool(hospital) or not current_app.config.get("DIGITAL_TWIN_ENABLED")),
        _state("Virtual Edge Ready", "Ready" if virtual_edge else ("Disabled" if not current_app.config.get("EDGE_ENABLED") else "Not Ready"), virtual_edge.edge_reference if virtual_edge else "No final-demo virtual source provisioned", bool(virtual_edge) or not current_app.config.get("EDGE_ENABLED")),
        _state("AI Mode", "Ready" if ai_enabled else "Disabled", "Optional AI assistant configured; local MFAI has separate status under AI Insights" if ai_enabled else "Optional AI assistant disabled; local MFAI has separate status under AI Insights. FakeAIProvider is test-only, not MFAI", True),
        _state("Database Ready", "Ready" if database_ready else "Not Ready", "Database connectivity check", database_ready),
        _state("Reports Directory Ready", "Ready" if report_ready else "Not Ready", "Generated-report storage is readable and writable" if report_ready else "Generated-report storage unavailable", report_ready),
        _state("Research Dashboard", "Ready" if current_app.config.get("RESEARCH_ENABLED") and research_count else ("Disabled" if not current_app.config.get("RESEARCH_ENABLED") else "Needs Attention"), f"{research_count} registered synthetic scenario(s)", not current_app.config.get("RESEARCH_ENABLED") or bool(research_count)),
        _state("Physical Hardware Validation", "Optional", "PENDING — no physical ESP32 is required", True),
    ]
    return {
        "checks": checks,
        "ready": not any(item["status"] == "Not Ready" for item in checks),
        "case": demo_case if valid_demo_case else None,
        "hospital": hospital,
        "virtual_edge": virtual_edge,
    }


def prepare_final_demo(actor=None) -> dict:
    """Prepare inputs and source identities; do not run the investigation."""

    ensure_demo_environment()
    investigator = db.session.scalar(
        db.select(User).where(User.role == "Investigator", User.is_active.is_(True)).order_by(User.id)
    )
    result = setup_demo(investigator=investigator, complete=False, with_fake_ai=False)
    hospital = None
    if current_app.config.get("DIGITAL_TWIN_ENABLED"):
        hospital, _ = setup_demo_hospital(actor)
    if current_app.config.get("RESEARCH_ENABLED"):
        sync_scenarios()
    edge_token = None
    device = None
    if current_app.config.get("EDGE_ENABLED"):
        device = db.session.scalar(
            db.select(EdgeDevice).where(
                EdgeDevice.assigned_case_id == result["case"].id,
                EdgeDevice.display_name == FINAL_EDGE_NAME,
            )
        )
        if device is None:
            device, edge_token = provision_device({
                "display_name": FINAL_EDGE_NAME,
                "device_type": "Synthetic IoMT Telemetry Generator",
                "hardware_type": "Virtual Device",
                "transport": "Virtual",
                "assigned_case_id": result["case"].id,
                "digital_twin_device_id": hospital.devices[0].id if hospital and hospital.devices else "",
                "firmware_label": "Virtual MF-EDGE/1.0",
            }, actor)
    return {
        **result,
        "hospital": hospital,
        "edge_device": device,
        "edge_token": edge_token,
        "readiness": demo_readiness(),
    }


def reset_final_demo(actor=None) -> dict:
    """Reset only unused Phase 16 orchestration state and preserve evidence history.

    The Meridian case and its evidence pre-date Phase 16 and are deliberately
    retained. If the final-demo Edge source has activity, it is revoked rather
    than deleted so its provenance remains intact.
    """

    ensure_demo_environment()
    demo_case = db.session.scalar(db.select(Case).where(Case.title == DEMO_TITLE))
    if demo_case is not None and DEMO_MARKER not in (demo_case.description or ""):
        raise RuntimeError("A non-demo case uses the reserved Meridian title; nothing was reset.")
    device = None
    action = "Nothing to reset"
    if demo_case is not None:
        device = db.session.scalar(db.select(EdgeDevice).where(
            EdgeDevice.assigned_case_id == demo_case.id,
            EdgeDevice.display_name == FINAL_EDGE_NAME,
            EdgeDevice.hardware_type == "Virtual Device",
            EdgeDevice.transport == "Virtual",
        ))
    if device is not None:
        if device.sessions or device.telemetry:
            device.is_enabled = False
            device.status = "Revoked"
            action = "Used virtual Edge source revoked and retained"
        else:
            db.session.delete(device)
            action = "Unused virtual Edge source removed"
        db.session.commit()
    from app.security.audit import record_event
    record_event(
        "Final demo preparation reset", "Demonstration", "Success", user=actor,
        case_id=demo_case.id if demo_case else None,
        target_type="Case", target_id=demo_case.id if demo_case else None,
        target_reference=demo_case.case_number if demo_case else None,
        details={
            "action": action,
            "case_and_evidence_preserved": True,
            "normal_cases_affected": 0,
        },
    )
    return {
        "case": demo_case,
        "action": action,
        "case_and_evidence_preserved": True,
    }
