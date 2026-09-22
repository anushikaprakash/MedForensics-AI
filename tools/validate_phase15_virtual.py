"""Repeatable development-only Phase 15 virtual edge acceptance check."""

import json
from pathlib import Path
import sys
import urllib.request

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app import create_app
from app.cases.services import create_case
from app.claims.services import create_claim, run_verification
from app.detection.services import run_detection
from app.digital_twin.models import TelemetryRecord
from app.edge.models import EdgeDevice, EdgeSession
from app.edge.provisioning import provision_device, rotate_token
from app.evidence.services import verify_evidence_integrity
from app.extensions import db
from app.models import Case, NormalizedEvent
from app.reports.services import create_configuration, generate_report
from app.timeline.services import build_timeline
from tools.virtual_edge_device import generate_events


CASE_TITLE = "[EDGE LAB] Virtual Edge Validation"
DEVICE_NAME = "Phase 15 Virtual Validation Device"
ENDPOINT = "http://127.0.0.1:5077/edge/v1/telemetry"


def _post(token, event):
    request = urllib.request.Request(
        ENDPOINT,
        data=json.dumps(event, separators=(",", ":")).encode("utf-8"),
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=10) as response:
        if response.status != 202:
            raise RuntimeError(f"Gateway returned unexpected HTTP {response.status}.")
        return json.loads(response.read().decode("utf-8"))


def main():
    app = create_app()
    if not app.config.get("EDGE_ENABLED") or app.config.get("ENVIRONMENT_NAME") == "production":
        raise SystemExit("Virtual validation is available only in an edge-enabled development environment.")
    with app.app_context():
        case = db.session.scalar(db.select(Case).where(Case.title == CASE_TITLE))
        if case is None:
            case = create_case(
                title=CASE_TITLE,
                hospital_name="MedForensics Synthetic Edge Laboratory",
                incident_type="Unauthorized Access",
                description=(
                    "[MEDFORENSICS_EDGE_LAB] Deterministic virtual cybersecurity telemetry only. "
                    "No patient, clinical, real hospital, real medical-device, or control data."
                ),
                status="Under Investigation",
                priority="Medium",
                investigator_name="Phase 15 Automated Validation",
                is_research_case=True,
            )
            db.session.commit()
        device = db.session.scalar(
            db.select(EdgeDevice).where(EdgeDevice.display_name == DEVICE_NAME)
        )
        if device is None:
            device, token = provision_device({
                "display_name": DEVICE_NAME,
                "hardware_type": "Virtual Device",
                "transport": "Virtual",
                "assigned_case_id": str(case.id),
                "firmware_label": "virtual-edge-1.0",
            }, None)
        else:
            token = rotate_token(device)

        results = [_post(token, event) for event in generate_events("auth")]
        db.session.expire_all()
        device = db.session.get(EdgeDevice, device.id)
        session = db.session.scalar(
            db.select(EdgeSession).where(EdgeSession.edge_device_id == device.id)
            .order_by(EdgeSession.created_at.desc(), EdgeSession.id.desc())
        )
        if len(results) != 10 or not all(item["accepted"] for item in results):
            raise RuntimeError("The gateway did not accept the complete virtual sequence.")
        if session.events_accepted != 10 or session.events_rejected != 0:
            raise RuntimeError("The edge session counters do not match the virtual sequence.")
        if len(session.batches) < 1 or not all(batch.evidence and batch.sha256_hash for batch in session.batches):
            raise RuntimeError("The shared evidence batching boundary did not complete.")
        for batch in session.batches:
            if batch.sha256_hash != batch.evidence.sha256_hash:
                raise RuntimeError("Evidence and batch SHA-256 values do not match.")
            if verify_evidence_integrity(batch.evidence, "Phase 15 virtual validation") != "Verified":
                raise RuntimeError("Evidence integrity verification failed.")
        telemetry_count = db.session.scalar(
            db.select(db.func.count(TelemetryRecord.id)).where(TelemetryRecord.edge_session_id == session.id)
        )
        event_count = db.session.scalar(
            db.select(db.func.count(NormalizedEvent.id)).where(
                NormalizedEvent.evidence_id.in_([batch.evidence_id for batch in session.batches])
            )
        )
        if telemetry_count != 10 or event_count != 10:
            raise RuntimeError("Telemetry-to-normalized-event provenance is incomplete.")

        first_timeline = build_timeline(case)
        rebuilt_timeline = build_timeline(case)
        if first_timeline.id == rebuilt_timeline.id or rebuilt_timeline.total_events < 10:
            raise RuntimeError("Timeline build/rebuild validation failed.")
        detection = run_detection(case)
        if detection.findings_created < 1:
            raise RuntimeError("The existing detection engine produced no supported finding.")
        authentication_event = db.session.scalar(
            db.select(NormalizedEvent).where(
                NormalizedEvent.case_id == case.id,
                NormalizedEvent.event_category == "Authentication",
            ).order_by(NormalizedEvent.id.desc())
        )
        claim = create_claim(
            case,
            "The account edge_demo_account had authentication activity from 10.255.0.10 "
            f"at {authentication_event.event_timestamp.strftime('%Y-%m-%dT%H:%M:%SZ')}.",
            "Authentication",
            "Phase 15 Automated Validation",
            "Synthetic edge telemetry",
        )
        verification = run_verification(claim, "Phase 15 Automated Validation")
        if verification.system_result != "Supported":
            raise RuntimeError(f"Expected a Supported claim; received {verification.system_result}.")
        configuration = create_configuration(case, {
            "report_title": "Phase 15 Virtual Edge Validation Report",
            "report_type": "Full Forensic Investigation Report",
            "purpose": "Synthetic virtual edge software validation; no physical board was tested.",
            "prepared_by": "Phase 15 Automated Validation",
            "organization_name": "MedForensics AI",
        })
        report = generate_report(case, configuration)
        if report.status != "Completed With Warnings" or "synthetic edge-lab telemetry" not in (report.warning_summary or "").lower():
            raise RuntimeError("The report did not preserve the synthetic edge warning.")

        print("Virtual Edge Validation: PASSED")
        print("Physical Hardware Validation: PENDING")
        print(f"device={device.edge_reference}")
        print(f"session={session.session_reference}")
        print(f"case={case.case_number}")
        print(f"telemetry={telemetry_count}")
        print(f"normalized_events={event_count}")
        print(f"evidence_batches={len(session.batches)}")
        print(f"timeline={rebuilt_timeline.run_reference}")
        print(f"findings={detection.findings_created}")
        print(f"claim={verification.run_reference}:{verification.system_result}")
        print(f"report={report.run_reference}:{report.status}")
        print("external_network_interaction=none")
        print("real_patient_data=none")


if __name__ == "__main__":
    main()
