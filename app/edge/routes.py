"""Authenticated monitoring pages and one machine-only telemetry endpoint."""

from flask import Response, abort, current_app, jsonify, render_template, request
from flask_login import current_user

from app.digital_twin.models import TelemetryRecord, TwinMedicalDevice
from app.extensions import csrf, db, limiter
from app.models import Case
from app.security.audit import record_event
from app.security.permissions import can_read_case, case_scope_statement

from . import edge
from .authentication import EdgeAuthenticationError, authenticate_request, edge_rate_key
from .exporters import session_csv, session_document
from .ingestion import ingest_telemetry
from .models import EdgeDevice, EdgeSession
from .provisioning import (
    ProvisioningError, provision_device, revoke_device, rotate_token, set_enabled,
)
from .status import connection_status
from .validators import EdgeValidationError


def _device_or_404(device_id: int) -> EdgeDevice:
    return db.get_or_404(EdgeDevice, device_id)


def _session_or_404(session_id: int) -> EdgeSession:
    return db.get_or_404(EdgeSession, session_id)


def _visible_devices():
    devices = db.session.scalars(db.select(EdgeDevice).order_by(EdgeDevice.created_at.desc())).all()
    return [device for device in devices if can_read_case(current_user, device.assigned_case_id)]


@edge.get("/devices")
def devices():
    rows = _visible_devices()
    statuses = {device.id: connection_status(device) for device in rows}
    sessions = db.session.scalars(
        db.select(EdgeSession).where(EdgeSession.edge_device_id.in_([row.id for row in rows] or [-1]))
    ).all()
    totals = {
        "provisioned": len(rows),
        "connected": sum(value == "Connected" for value in statuses.values()),
        "idle": sum(value == "Idle" for value in statuses.values()),
        "offline": sum(value == "Offline" for value in statuses.values()),
        "revoked": sum(value == "Revoked" for value in statuses.values()),
        "received": sum(item.events_received for item in sessions),
        "rejected": sum(item.events_rejected for item in sessions),
    }
    return render_template("edge/devices.html", devices=rows, statuses=statuses, totals=totals)


@edge.route("/devices/new", methods=["GET", "POST"])
def new_device():
    cases = db.session.scalars(
        case_scope_statement(current_user, include_research=True)
        .where(Case.is_research_case.is_(True))
        .order_by(Case.created_at.desc())
    ).all()
    twin_devices = db.session.scalars(
        db.select(TwinMedicalDevice).order_by(TwinMedicalDevice.device_name)
    ).all()
    if request.method == "POST":
        try:
            device, token = provision_device(request.form, current_user)
        except ProvisioningError as error:
            return render_template(
                "edge/new_device.html", cases=cases, twin_devices=twin_devices,
                error=str(error), values=request.form,
            ), 400
        record_event(
            "Edge device provisioned", "Edge Gateway", "Success",
            case_id=device.assigned_case_id, target_type="EdgeDevice",
            target_id=device.id, target_reference=device.edge_reference,
            details={"hardware_type": device.hardware_type, "transport": device.transport},
        )
        return render_template("edge/token_once.html", device=device, token=token)
    return render_template("edge/new_device.html", cases=cases, twin_devices=twin_devices, values={})


@edge.get("/devices/<int:device_id>")
def device_detail(device_id):
    device = _device_or_404(device_id)
    recent = db.session.scalars(
        db.select(TelemetryRecord).where(TelemetryRecord.edge_device_id == device.id)
        .order_by(TelemetryRecord.gateway_received_at.desc(), TelemetryRecord.id.desc()).limit(25)
    ).all()
    current_session = next(
        (item for item in device.sessions if item.status in {"Connected", "Active"}), None
    )
    return render_template(
        "edge/device_detail.html", device=device, status=connection_status(device),
        recent=recent, current_session=current_session,
    )


def _audit_device_action(device, action):
    record_event(
        action, "Edge Gateway", "Success", case_id=device.assigned_case_id,
        target_type="EdgeDevice", target_id=device.id, target_reference=device.edge_reference,
    )


@edge.post("/devices/<int:device_id>/rotate-token")
def rotate_device_token(device_id):
    device = _device_or_404(device_id)
    token = rotate_token(device)
    _audit_device_action(device, "Edge device token rotated")
    return render_template("edge/token_once.html", device=device, token=token)


@edge.post("/devices/<int:device_id>/revoke")
def revoke(device_id):
    device = _device_or_404(device_id)
    revoke_device(device)
    _audit_device_action(device, "Edge device revoked")
    return render_template("edge/device_action_result.html", device=device, message="Device access was revoked.")


@edge.post("/devices/<int:device_id>/enable")
def enable(device_id):
    device = _device_or_404(device_id)
    try:
        set_enabled(device, True)
    except ProvisioningError as error:
        return render_template("edge/device_action_result.html", device=device, message=str(error)), 400
    _audit_device_action(device, "Edge device enabled")
    return render_template("edge/device_action_result.html", device=device, message="Device access was enabled.")


@edge.post("/devices/<int:device_id>/disable")
def disable(device_id):
    device = _device_or_404(device_id)
    set_enabled(device, False)
    _audit_device_action(device, "Edge device disabled")
    return render_template("edge/device_action_result.html", device=device, message="Device access was disabled.")


@edge.get("/setup")
def setup():
    return render_template("edge/setup.html")


@edge.get("/sessions/<int:edge_session_id>/export.json")
def export_json(edge_session_id):
    session = _session_or_404(edge_session_id)
    response = jsonify(session_document(session))
    response.headers["Content-Disposition"] = f'attachment; filename="{session.session_reference}.json"'
    return response


@edge.get("/sessions/<int:edge_session_id>/export.csv")
def export_csv(edge_session_id):
    session = _session_or_404(edge_session_id)
    return Response(
        session_csv(session), mimetype="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{session.session_reference}.csv"'},
    )


@edge.post("/v1/telemetry")
@csrf.exempt
@limiter.limit(lambda: current_app.config["EDGE_RATE_LIMIT"], key_func=edge_rate_key)
def telemetry():
    """The sole CSRF-exempt route: a token-authenticated non-browser endpoint."""

    try:
        device = authenticate_request()
    except EdgeAuthenticationError as error:
        record_event(
            "Edge authentication denied", "Edge Gateway", "Denied",
            details={"reason_code": error.code},
        )
        return jsonify({"accepted": False, "error": error.code, "message": error.safe_message}), error.status_code
    if request.mimetype != "application/json":
        return jsonify({"accepted": False, "error": "content_type", "message": "Content-Type must be application/json."}), 415
    content_length = request.content_length
    maximum = int(current_app.config["EDGE_MAX_PAYLOAD_BYTES"])
    if content_length is not None and content_length > maximum:
        return jsonify({"accepted": False, "error": "payload_size", "message": "Telemetry payload is too large."}), 413
    raw = request.get_data(cache=True)
    if len(raw) > maximum:
        return jsonify({"accepted": False, "error": "payload_size", "message": "Telemetry payload is too large."}), 413
    payload = request.get_json(silent=True)
    if payload is None:
        try:
            ingest_telemetry(device, payload)
        except EdgeValidationError:
            return jsonify({"accepted": False, "error": "json", "message": "Telemetry must contain valid JSON."}), 400
    try:
        result = ingest_telemetry(device, payload)
    except EdgeValidationError as error:
        return jsonify({"accepted": False, "error": error.code, "message": error.safe_message}), 422
    return jsonify(result), 202
