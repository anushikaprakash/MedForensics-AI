"""Authenticated, read-only synthetic telemetry feed for MedForensics."""

import secrets

from flask import Blueprint, current_app, jsonify, request

from app.extensions import db
from app.digital_twin.models import TelemetryRecord


monitoring_api = Blueprint("monitoring_api", __name__, url_prefix="/monitoring/v1")


def _authorized() -> bool:
    configured = str(current_app.config.get("MERIDIAN_MONITORING_TOKEN") or "")
    supplied = request.headers.get("Authorization", "")
    if supplied.startswith("Bearer "):
        supplied = supplied[7:]
    return len(configured) >= 24 and secrets.compare_digest(configured, supplied)


@monitoring_api.before_request
def require_collector_token():
    if not _authorized():
        return jsonify({"error": "unauthorized", "message": "A valid collector token is required."}), 401


@monitoring_api.get("/health")
def health():
    return jsonify({"status": "ok", "provider": "meridian", "synthetic": True})


@monitoring_api.get("/events")
def events():
    try:
        cursor = max(0, int(request.args.get("after", 0)))
        limit = min(100, max(1, int(request.args.get("limit", 25))))
    except ValueError:
        return jsonify({"error": "invalid_query"}), 400
    rows = db.session.scalars(
        db.select(TelemetryRecord).where(TelemetryRecord.id > cursor)
        .order_by(TelemetryRecord.id).limit(limit)
    ).all()
    payload = [{
        "cursor": row.id,
        "event_id": row.event_identifier,
        "timestamp": row.simulated_timestamp.isoformat() if row.simulated_timestamp else None,
        "source_type": row.source_type,
        "source_system": row.source_reference,
        "username": row.username,
        "ip_address": row.ip_address,
        "hostname": row.hostname,
        "device_id": row.device_id,
        "event_category": row.event_category,
        "event_action": row.event_action,
        "severity": row.severity,
        "description": row.message,
        "synthetic": True,
    } for row in rows]
    return jsonify({
        "provider": "meridian", "synthetic": True, "events": payload,
        "next_cursor": rows[-1].id if rows else cursor,
        "has_more": len(rows) == limit,
    })


@monitoring_api.post("/demo")
def demo():
    """Generate a bounded normal control or incident scenario for acceptance demos."""
    if not current_app.config.get("FINAL_DEMO_ENABLED", False):
        return jsonify({"error": "demo_disabled"}), 403
    from datetime import datetime, timedelta, timezone
    from app.digital_twin.normal_behavior import NormalBehaviourConfiguration
    from app.digital_twin.scenario_engine import ScenarioConfiguration
    from app.digital_twin.scenario_runs import create_scenario_run, execute_scenario_run
    from app.digital_twin.services import setup_demo_hospital
    mode = request.args.get("mode", "incident").strip().lower()
    scenario_id = {"incident": "SCN-CREDENTIAL-001", "normal": "SCN-NORMAL-001"}.get(mode)
    if scenario_id is None:
        return jsonify({"error": "invalid_mode", "allowed": ["incident", "normal"]}), 400
    hospital, _ = setup_demo_hospital(None)
    normal = NormalBehaviourConfiguration(seed=20260923, start=datetime.now(timezone.utc).replace(microsecond=0), duration=timedelta(minutes=30), volume="LOW")
    run = create_scenario_run(hospital, ScenarioConfiguration(scenario_id, normal, intensity="HIGH"), None)
    generated = execute_scenario_run(run, None)
    return jsonify({"run": run.session_reference, "events": len(generated), "mode": mode, "synthetic": True}), 201
