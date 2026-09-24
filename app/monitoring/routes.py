"""Investigator-facing monitoring and incident inbox routes."""

import json

from flask import abort, flash, redirect, render_template, request, url_for
from flask_login import current_user

from app.extensions import db
from app.models import utc_now

from . import monitoring
from .models import IncidentCandidate, MonitoringEvent
from .providers import FUTURE_CONNECTORS
from .services import collector_state, create_case_from_incident, metrics


@monitoring.get("/live")
def live():
    page = db.paginate(db.select(MonitoringEvent).order_by(MonitoringEvent.received_at.desc(), MonitoringEvent.id.desc()), page=request.args.get("page", 1, type=int), per_page=50, max_per_page=50, error_out=False)
    return render_template("monitoring/live.html", page=page, events=page.items, metrics=metrics(), future_connectors=FUTURE_CONNECTORS)


@monitoring.post("/collect")
def request_collection():
    if current_user.role not in {"Administrator", "Investigator"}:
        abort(403)
    state = collector_state(); state.poll_requested = True; db.session.commit()
    flash("Collection requested. The bounded monitoring worker will process it without holding this web request open.", "success")
    return redirect(url_for("monitoring.live"))


@monitoring.get("/incidents")
def incidents():
    page = db.paginate(db.select(IncidentCandidate).order_by(IncidentCandidate.created_at.desc(), IncidentCandidate.id.desc()), page=request.args.get("page", 1, type=int), per_page=30, max_per_page=30, error_out=False)
    return render_template("monitoring/incidents.html", page=page, incidents=page.items, metrics=metrics())


@monitoring.get("/incidents/<int:incident_id>")
def incident_detail(incident_id):
    incident = db.session.get(IncidentCandidate, incident_id)
    if incident is None: abort(404)
    return render_template("monitoring/incident_detail.html", incident=incident, basis=json.loads(incident.correlation_basis_json), systems=json.loads(incident.systems_json), mfai_classes=json.loads(incident.mfai_classes_json))


@monitoring.post("/incidents/<int:incident_id>/investigate")
def investigate(incident_id):
    incident = db.session.get(IncidentCandidate, incident_id)
    if incident is None: abort(404)
    if current_user.role not in {"Administrator", "Investigator"}: abort(403)
    if incident.status not in {"Case Created", "Dismissed", "Benign"}:
        incident.status = "Investigating"; incident.reviewed_by_id = current_user.id; incident.reviewed_at = utc_now(); db.session.commit()
    flash(f"{incident.incident_number} is now under human investigation.", "success")
    return redirect(url_for("monitoring.incident_detail", incident_id=incident.id))


@monitoring.post("/incidents/<int:incident_id>/create-case")
def create_case_route(incident_id):
    incident = db.session.get(IncidentCandidate, incident_id)
    if incident is None: abort(404)
    if current_user.role not in {"Administrator", "Investigator"}: abort(403)
    try:
        case = create_case_from_incident(incident, current_user._get_current_object())
    except Exception:
        db.session.rollback(); flash("The incident could not be preserved as a case safely. No completed case was claimed.", "error")
        return redirect(url_for("monitoring.incident_detail", incident_id=incident.id))
    flash(f"Case {case.case_number} was created with preserved telemetry, timeline, findings and available MFAI results.", "success")
    return redirect(url_for("cases.detail", case_id=case.id))


@monitoring.post("/incidents/<int:incident_id>/disposition")
def disposition(incident_id):
    incident = db.session.get(IncidentCandidate, incident_id)
    if incident is None: abort(404)
    if current_user.role not in {"Administrator", "Investigator"}: abort(403)
    value = request.form.get("status")
    if value not in {"Dismissed", "Benign"}: abort(400)
    if incident.case_id: abort(409)
    incident.status = value; incident.reviewed_by_id = current_user.id; incident.reviewed_at = utc_now(); db.session.commit()
    flash(f"{incident.incident_number} was marked {value.lower()} by {current_user.username}.", "success")
    return redirect(url_for("monitoring.incident_detail", incident_id=incident.id))
