"""Authenticated dashboard and controls for the local synthetic digital twin."""

from datetime import datetime, timedelta, timezone

from flask import abort, current_app, flash, jsonify, make_response, redirect, render_template, request, url_for
from flask_login import current_user

from app.detection.services import run_detection
from app.extensions import db
from app.security.permissions import can_read_case, can_write_case, case_scope_statement
from app.timeline.services import build_timeline

from . import digital_twin
from .constants import BATCH_SIZES, SIMULATION_SPEEDS, SYNTHETIC_WARNING
from .exporters import export_csv, export_json, export_manifest
from .foundation import hospital_foundation
from .live_state import session_state
from .models import DigitalTwinHospital, SimulationSession, TwinMedicalDevice, TwinSystem
from .network import topology_for
from .registry import registry_manifest
from .scenario_engine import INTENSITY_COUNTS, ScenarioConfiguration, ScenarioValidationError
from .scenario_library import scenario_manifest
from .scenario_runs import (
    SCENARIO_RUN_MODE, create_scenario_run, execute_scenario_run,
    reproduce_scenario_run,
)
from .normal_behavior import NormalBehaviourConfiguration, VOLUME_CYCLES
from .run_management import NORMAL_RUN_MODE, SimulationRunError, reproduce_normal_run
from .services import (
    DigitalTwinServiceError, advance_session, create_session, generate_session_report,
    ingest_pending, pause_session, replay_session, resume_session, setup_demo_hospital,
    stop_session,
)
from .validators import DigitalTwinValidationError
from .ui import run_view


def _medforensics_import_url():
    """Bounded operator URL used only as a visible hand-off destination."""
    from urllib.parse import urlsplit
    destination = current_app.config.get("MEDFORENSICS_BASE_URL", "")
    if not destination and current_app.config.get("ENVIRONMENT_NAME") != "production":
        destination = "http://127.0.0.1:5077/evidence/import-meridian"
    parsed = urlsplit(destination)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username or parsed.password:
        return None
    return destination


def _hospital(hospital_id):
    row = db.session.get(DigitalTwinHospital, hospital_id)
    if row is None:
        abort(404)
    return row


def _session(session_id, *, write=False):
    row = db.session.get(SimulationSession, session_id)
    if row is None:
        abort(404)
    if row.case_id:
        allowed = can_write_case(current_user, row.case_id) if write else can_read_case(current_user, row.case_id)
    else:
        allowed = current_user.role == "Administrator" or row.created_by_id == current_user.id
    if not allowed:
        abort(403)
    return row


@digital_twin.get("")
def dashboard():
    hospitals = db.session.scalars(db.select(DigitalTwinHospital).order_by(DigitalTwinHospital.name)).all()
    sessions = db.session.scalars(db.select(SimulationSession).order_by(SimulationSession.created_at.desc()).limit(30)).all()
    visible_sessions = [row for row in sessions if (
        can_read_case(current_user, row.case_id) if row.case_id else
        current_user.role == "Administrator" or row.created_by_id == current_user.id
    )]
    foundations = {hospital.id: hospital_foundation(hospital) for hospital in hospitals}
    return render_template(
        "digital_twin/dashboard.html", hospitals=hospitals, foundations=foundations,
        sessions=visible_sessions, warning=SYNTHETIC_WARNING,
        scenarios=scenario_manifest(), volumes=tuple(VOLUME_CYCLES),
        intensities=tuple(INTENSITY_COUNTS),
        demo_start=datetime.now(timezone.utc).replace(second=0, microsecond=0).strftime("%Y-%m-%dT%H:%M"),
    )


@digital_twin.post("/setup")
def setup():
    if current_user.role != "Administrator":
        abort(403)
    try:
        hospital, created = setup_demo_hospital(current_user)
        flash("Digital-twin hospital created." if created else "Digital-twin hospital is already configured.", "success")
        return redirect(url_for("digital_twin.dashboard", _anchor="simulation-control"))
    except DigitalTwinServiceError as error:
        flash(str(error), "error")
        return redirect(url_for("digital_twin.dashboard"))


@digital_twin.get("/<int:hospital_id>/topology")
def topology(hospital_id):
    hospital = _hospital(hospital_id)
    return render_template("digital_twin/topology.html", hospital=hospital, topology=topology_for(hospital))


@digital_twin.get("/<int:hospital_id>/systems/<int:system_id>")
def system_detail(hospital_id, system_id):
    hospital = _hospital(hospital_id)
    system = db.session.get(TwinSystem, system_id)
    if system is None or system.hospital_id != hospital.id:
        abort(404)
    recent = db.session.scalars(db.select(__import__('app.digital_twin.models', fromlist=['TelemetryRecord']).TelemetryRecord).where(__import__('app.digital_twin.models', fromlist=['TelemetryRecord']).TelemetryRecord.source_reference == system.system_reference).order_by(__import__('app.digital_twin.models', fromlist=['TelemetryRecord']).TelemetryRecord.id.desc()).limit(20)).all()
    return render_template("digital_twin/asset_detail.html", hospital=hospital, asset=system, asset_kind="System", recent=recent)


@digital_twin.get("/<int:hospital_id>/devices/<int:device_id>")
def device_detail(hospital_id, device_id):
    hospital = _hospital(hospital_id)
    device = db.session.get(TwinMedicalDevice, device_id)
    if device is None or device.hospital_id != hospital.id:
        abort(404)
    from .models import TelemetryRecord
    recent = db.session.scalars(db.select(TelemetryRecord).where(TelemetryRecord.source_reference == device.device_reference).order_by(TelemetryRecord.id.desc()).limit(20)).all()
    edge_devices = []
    if not current_app.config.get("MERIDIAN_STANDALONE"):
        from app.edge.models import EdgeDevice
        edge_devices = db.session.scalars(
            db.select(EdgeDevice).where(EdgeDevice.digital_twin_device_id == device.id)
            .order_by(EdgeDevice.created_at.desc())
        ).all()
    return render_template(
        "digital_twin/asset_detail.html", hospital=hospital, asset=device,
        asset_kind="Medical Device", recent=recent, edge_devices=edge_devices,
    )


@digital_twin.get("/systems/<int:system_id>")
def system_direct(system_id):
    system = db.session.get(TwinSystem, system_id)
    if system is None:
        abort(404)
    return redirect(url_for("digital_twin.system_detail", hospital_id=system.hospital_id, system_id=system.id))


@digital_twin.get("/devices/<int:device_id>")
def device_direct(device_id):
    device = db.session.get(TwinMedicalDevice, device_id)
    if device is None:
        abort(404)
    return redirect(url_for("digital_twin.device_detail", hospital_id=device.hospital_id, device_id=device.id))


@digital_twin.route("/<int:hospital_id>/control", methods=["GET", "POST"])
def control(hospital_id):
    hospital = _hospital(hospital_id)
    if request.method == "GET":
        return redirect(url_for("digital_twin.dashboard", _anchor="simulation-control"))
    if request.method == "POST":
        if current_user.role not in {"Administrator", "Investigator"}:
            abort(403)
        action = request.form.get("action", "")
        if current_app.config.get("MERIDIAN_STANDALONE") and action not in {
            "start", "advance", "pause", "resume", "stop", "reset"
        }:
            abort(404)
        try:
            if action == "start":
                scenario_code = request.form.get("scenario_code", "")
                if scenario_code.startswith("SCN-"):
                    start_value = datetime.fromisoformat(request.form.get("simulation_start", ""))
                    if start_value.tzinfo is None:
                        start_value = start_value.replace(tzinfo=timezone.utc)
                    normal = NormalBehaviourConfiguration(
                        seed=int(request.form.get("random_seed", "42")),
                        start=start_value,
                        duration=timedelta(minutes=int(request.form.get("duration_minutes", "60"))),
                        volume=request.form.get("event_volume", "LOW"),
                        department_ids=tuple(request.form.getlist("department_ids")),
                        user_ids=tuple(request.form.getlist("user_ids")),
                        system_ids=tuple(request.form.getlist("system_ids")),
                        device_ids=tuple(request.form.getlist("device_ids")),
                    )
                    configuration = ScenarioConfiguration(
                        scenario_id=scenario_code, normal=normal,
                        intensity=request.form.get("intensity", "MEDIUM"),
                        target_user_id=request.form.get("target_user_id") or None,
                        target_system_id=request.form.get("target_system_id") or None,
                        target_device_id=request.form.get("target_device_id") or None,
                    )
                    session = create_scenario_run(hospital, configuration, current_user)
                    execute_scenario_run(session, current_user)
                else:
                    # Preserve the pre-Phase-4 session workflow for historical tests/data.
                    session = create_session(hospital, {
                        "scenario_code": scenario_code,
                        "speed_multiplier": request.form.get("speed_multiplier", "Instant"),
                        "random_seed": request.form.get("random_seed", 42),
                        "batch_size": request.form.get("batch_size", 10),
                        "auto_ingest": request.form.get("auto_ingest") == "1",
                        "auto_parse": request.form.get("auto_parse") == "1",
                        "auto_timeline": request.form.get("auto_timeline") == "1",
                        "auto_detection": request.form.get("auto_detection") == "1",
                    }, current_user)
                    advance_session(session, current_user)
            else:
                session = _session(int(request.form.get("session_id", 0)), write=True)
                if session.hospital_id != hospital.id:
                    abort(404)
                actions = {
                    "advance": advance_session,
                    "pause": pause_session,
                    "resume": resume_session,
                    "stop": stop_session,
                }
                if action == "reset":
                    session = replay_session(session, current_user)
                elif action == "ingest":
                    ingest_pending(session, current_user)
                elif action == "timeline":
                    build_timeline(session.case)
                elif action == "detection":
                    run_detection(session.case)
                elif action == "report":
                    generate_session_report(session, current_user)
                elif action in actions:
                    actions[action](session, current_user)
                else:
                    raise DigitalTwinValidationError("Select a supported simulation action.")
            flash("Digital-twin action completed.", "success")
            return redirect(url_for("digital_twin.live", hospital_id=hospital.id, session_id=session.id))
        except (DigitalTwinServiceError, DigitalTwinValidationError,
                ScenarioValidationError, SimulationRunError, ValueError) as error:
            flash(str(error), "error")
    return redirect(url_for("digital_twin.dashboard", _anchor="simulation-control"))


@digital_twin.get("/<int:hospital_id>/live")
def live(hospital_id):
    hospital = _hospital(hospital_id)
    value = request.args.get("session_id", "")
    session = _session(int(value)) if value.isdigit() else next((row for row in hospital.sessions if can_read_case(current_user, row.case_id)), None)
    if session and session.hospital_id != hospital.id:
        abort(404)
    return render_template(
        "digital_twin/live.html", hospital=hospital, session=session,
        state=session_state(session) if session and session.run_mode == "Scenario" else None,
        view=run_view(session) if session else None, reproduction=None,
        medforensics_import_url=_medforensics_import_url(),
    )


@digital_twin.post("/sessions/<int:session_id>/generate-evidence")
def generate_evidence(session_id):
    session = _session(session_id, write=True)
    from .evidence_generation import EvidenceGenerationError, generate_evidence_artifacts
    try:
        manifest = generate_evidence_artifacts(session, current_user)
        flash(f"Generated and verified {manifest['artifact_count']} forensic evidence artifacts.", "success")
    except EvidenceGenerationError as error:
        flash(str(error), "error")
    return redirect(url_for("digital_twin.live", hospital_id=session.hospital_id, session_id=session.id))


@digital_twin.post("/sessions/<int:session_id>/reproduce")
def reproduce(session_id):
    session = _session(session_id, write=True)
    try:
        if session.run_mode == SCENARIO_RUN_MODE:
            result = reproduce_scenario_run(session, current_user)
        elif session.run_mode == NORMAL_RUN_MODE:
            result = reproduce_normal_run(session, current_user)
        else:
            raise SimulationRunError("This historical session uses replay rather than digest reproduction.")
        return render_template(
            "digital_twin/live.html", hospital=session.hospital, session=session,
            state=None, view=run_view(session), reproduction=result,
            medforensics_import_url=_medforensics_import_url(),
        )
    except SimulationRunError as error:
        flash(str(error), "error")
        return redirect(url_for("digital_twin.live", hospital_id=session.hospital_id, session_id=session.id))


@digital_twin.get("/sessions/<int:session_id>/state.json")
def state_json(session_id):
    return jsonify(session_state(_session(session_id)))


@digital_twin.get("/sessions/<int:session_id>/export.<string:format_name>")
def export(session_id, format_name):
    session = _session(session_id)
    exporters = {
        "json": (export_json, "application/json"),
        "csv": (export_csv, "text/csv"),
        "manifest": (export_manifest, "application/json"),
    }
    if format_name not in exporters:
        abort(404)
    exporter, mimetype = exporters[format_name]
    from app.security.audit import record_event
    record_event(
        "Simulation artifact exported", "Digital Twin", user=current_user,
        case_id=session.case_id, target_type="SimulationSession", target_id=session.id,
        target_reference=session.session_reference, details={"format": format_name},
    )
    response = make_response(exporter(session))
    response.mimetype = mimetype
    response.headers["Content-Disposition"] = f'attachment; filename="{session.session_reference}.{format_name if format_name != "manifest" else "manifest.json"}"'
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response

@digital_twin.get("/sessions/<int:session_id>/evidence-package.zip")
def evidence_package(session_id):
    if not current_app.config.get("MERIDIAN_STANDALONE"):
        abort(404)
    session=_session(session_id)
    from .package_export import build_evidence_package
    try: content,_manifest=build_evidence_package(session,current_user)
    except (ValueError,DigitalTwinServiceError) as error:
        flash(str(error),"error")
        return redirect(url_for("digital_twin.live",hospital_id=session.hospital_id,session_id=session.id))
    response=make_response(content);response.mimetype="application/zip"
    response.headers["Content-Disposition"]=f'attachment; filename="{session.session_reference}-evidence-package.zip"'
    response.headers["X-Content-Type-Options"]="nosniff"
    return response


@digital_twin.get("/sessions/<int:session_id>/ground-truth")
def ground_truth_detail(session_id):
    """Protected evaluation-only truth; intentionally separate from state/export routes."""
    session = db.session.get(SimulationSession, session_id)
    if session is None:
        abort(404)
    if current_user.role not in {"Administrator", "Reviewer", "Auditor"}:
        abort(403)
    manifest = session.ground_truth_manifest
    if manifest is None:
        abort(404)
    from .ground_truth import protected_manifest
    return jsonify(protected_manifest(manifest, current_user))


@digital_twin.get("/sessions/<int:session_id>/ground-truth/verify")
def ground_truth_verify(session_id):
    session = db.session.get(SimulationSession, session_id)
    if session is None:
        abort(404)
    if current_user.role not in {"Administrator", "Reviewer", "Auditor"}:
        abort(403)
    manifest = session.ground_truth_manifest
    if manifest is None:
        abort(404)
    from .ground_truth import verify_manifest
    return jsonify({"manifest_reference": manifest.manifest_reference,
                    "integrity_sha256": manifest.integrity_sha256,
                    "verified": verify_manifest(manifest, current_user)})


@digital_twin.get("/sessions/<int:session_id>/import")
def import_artifacts(session_id):
    if current_user.role not in {"Administrator", "Investigator"}:
        abort(403)
    session = db.session.get(SimulationSession, session_id)
    if session is None:
        abort(404)
    from app.models import Case
    from .case_integration import import_status
    from .evidence_generation import EvidenceGenerationError, load_artifact_manifest
    try:
        artifact_manifest = load_artifact_manifest(session.session_reference)
    except EvidenceGenerationError:
        artifact_manifest = None
    cases = db.session.scalars(
        case_scope_statement(current_user).where(Case.is_archived.is_(False))
        .order_by(Case.case_number.desc())
    ).all()
    return render_template(
        "digital_twin/import.html", session=session, artifact_manifest=artifact_manifest,
        import_state=import_status(session),
        cases=[case for case in cases if can_write_case(current_user, case.id)],
    )


@digital_twin.post("/sessions/<int:session_id>/import/new")
def import_new_case(session_id):
    session = db.session.get(SimulationSession, session_id)
    if session is None:
        abort(404)
    from .case_integration import DigitalTwinImportError, create_case_from_simulation
    try:
        result = create_case_from_simulation(
            session, current_user, title=request.form.get("title"),
            description=request.form.get("description"),
        )
    except PermissionError:
        abort(403)
    except DigitalTwinImportError as error:
        flash(str(error), "error")
        return redirect(url_for("digital_twin.import_artifacts", session_id=session.id))
    flash(f"Created {result['case_number']} and imported {result['artifacts_imported']} synthetic artifacts.", "success")
    return redirect(url_for("cases.detail", case_id=result["case_id"]))


@digital_twin.post("/sessions/<int:session_id>/import/cases/<int:case_id>")
def import_existing_case(session_id, case_id):
    from app.models import Case
    session = db.session.get(SimulationSession, session_id)
    case = db.session.get(Case, case_id)
    if session is None or case is None:
        abort(404)
    from .case_integration import DigitalTwinImportError, attach_simulation_to_case
    try:
        result = attach_simulation_to_case(session, case, current_user)
    except PermissionError:
        abort(403)
    except DigitalTwinImportError as error:
        flash(str(error), "error")
        return redirect(url_for("digital_twin.import_artifacts", session_id=session.id))
    flash(f"Imported {result['artifacts_imported']} and skipped {result['artifacts_skipped']} existing artifacts.", "success")
    return redirect(url_for("cases.detail", case_id=case.id))
