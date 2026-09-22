"""HTTP routes for the Phase 3 case-management module."""

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import (
    AIAnalysisRun,
    CASE_PRIORITIES,
    CASE_STATUSES,
    Case,
    CaseAssignment,
    Claim,
    Evidence,
    ForensicFinding,
    InvestigatorVerificationReview,
    NormalizedEvent,
    ReportGenerationRun,
    InvestigationPackage,
    VerificationRun,
)
from flask_login import current_user
from app.security.permissions import case_scope_statement
from app.ai_assistant.services import configured as ai_configured
from app.timeline.services import latest_successful_run
from app.detection.services import latest_successful_run as latest_detection_run

from .forms import CaseForm, DeleteForm, StatusForm
from .services import create_case, normalized_optional


cases = Blueprint("cases", __name__, url_prefix="/cases")


def get_case_or_404(case_id: int) -> Case:
    """Load a case or show a safe missing-case message and 404 page."""
    case = db.session.get(Case, case_id)
    if case is None:
        flash("The requested case could not be found.", "error")
        abort(404)
    return case


def flash_form_errors(form) -> None:
    """Expose WTForms validation messages through the shared flash region."""
    for messages in form.errors.values():
        for message in messages:
            flash(message, "error")


def form_case_data(form: CaseForm) -> dict:
    """Map validated form fields to the Case model."""
    return {
        "title": form.title.data,
        "hospital_name": form.hospital_name.data,
        "incident_type": form.incident_type.data,
        "description": normalized_optional(form.description.data),
        "status": form.status.data,
        "priority": form.priority.data,
        "investigator_name": normalized_optional(form.investigator_name.data),
    }


@cases.get("")
def list_cases():
    """List cases newest-first with optional search and filters."""
    search = request.args.get("search", "").strip()[:150]
    status = request.args.get("status", "").strip()
    priority = request.args.get("priority", "").strip()
    archive = request.args.get("archive", "active").strip().lower()

    statement = case_scope_statement(current_user)
    if search:
        escaped = search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        pattern = f"%{escaped}%"
        statement = statement.where(
            or_(
                Case.case_number.ilike(pattern, escape="\\"),
                Case.title.ilike(pattern, escape="\\"),
                Case.hospital_name.ilike(pattern, escape="\\"),
            )
        )
    if status in CASE_STATUSES:
        statement = statement.where(Case.status == status)
    elif status:
        flash("The requested status filter is invalid and was ignored.", "error")
        status = ""
    if priority in CASE_PRIORITIES:
        statement = statement.where(Case.priority == priority)
    elif priority:
        flash("The requested priority filter is invalid and was ignored.", "error")
        priority = ""
    if archive == "active":
        statement = statement.where(Case.is_archived.is_(False))
    elif archive == "archived":
        statement = statement.where(Case.is_archived.is_(True))
    elif archive != "all":
        flash("The requested archive filter is invalid and was reset to active cases.", "error")
        archive = "active"
        statement = statement.where(Case.is_archived.is_(False))

    statement = statement.order_by(Case.created_at.desc(), Case.id.desc())
    page = db.paginate(
        statement,
        page=request.args.get("page", 1, type=int),
        per_page=25,
        max_per_page=25,
        error_out=False,
    )

    def page_url(number: int) -> str:
        values = request.args.to_dict()
        values["page"] = number
        return url_for("cases.list_cases", **values)

    return render_template(
        "cases/list.html",
        cases=page.items,
        page=page,
        page_url=page_url,
        search=search,
        selected_status=status,
        selected_priority=priority,
        selected_archive=archive,
        statuses=CASE_STATUSES,
        priorities=CASE_PRIORITIES,
    )


@cases.route("/new", methods=["GET", "POST"])
def create():
    """Create a new case after server-side form validation."""
    form = CaseForm()
    if form.validate_on_submit():
        try:
            case = create_case(**form_case_data(form))
            db.session.flush()
            db.session.add(CaseAssignment(
                case_id=case.id,
                user_id=current_user.id,
                access_level="Owner",
                assigned_by_id=current_user.id,
            ))
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            flash("A unique case number could not be reserved. Please try again.", "error")
        except Exception:
            db.session.rollback()
            flash("The case could not be created safely. No changes were saved.", "error")
        else:
            flash(f"Case {case.case_number} was created successfully.", "success")
            return redirect(url_for("cases.detail", case_id=case.id))
    elif request.method == "POST":
        flash_form_errors(form)

    return render_template("cases/create.html", form=form)


@cases.get("/<int:case_id>")
def detail(case_id: int):
    """Display a complete case record and its available actions."""
    case = get_case_or_404(case_id)
    from app.edge.models import EdgeDevice
    edge_devices = db.session.scalars(
        db.select(EdgeDevice).where(EdgeDevice.assigned_case_id == case.id)
        .order_by(EdgeDevice.created_at.desc())
    ).all()
    status_form = StatusForm(status=case.status)
    delete_form = DeleteForm()
    evidence_count = db.session.scalar(
        db.select(db.func.count(Evidence.id)).where(Evidence.case_id == case.id)
    )
    latest_evidence = db.session.scalars(
        db.select(Evidence)
        .where(Evidence.case_id == case.id)
        .order_by(Evidence.uploaded_at.desc(), Evidence.id.desc())
        .limit(3)
    ).all()
    event_count = db.session.scalar(db.select(db.func.count(NormalizedEvent.id)).where(NormalizedEvent.case_id == case.id))
    latest_events = db.session.scalars(db.select(NormalizedEvent).where(NormalizedEvent.case_id == case.id).order_by(NormalizedEvent.event_timestamp.desc(), NormalizedEvent.id.desc()).limit(3)).all()
    timeline_run = latest_successful_run(case.id)
    detection_run = latest_detection_run(case.id)
    verified_evidence_count = db.session.scalar(
        db.select(db.func.count(Evidence.id)).where(
            Evidence.case_id == case.id, Evidence.integrity_status == "Verified"
        )
    ) or 0
    finding_total = db.session.scalar(
        db.select(db.func.count(ForensicFinding.id)).where(ForensicFinding.case_id == case.id)
    ) or 0
    finding_counts = {"critical": 0, "high": 0, "unreviewed": 0}
    if detection_run:
        finding_counts["critical"] = db.session.scalar(db.select(db.func.count(ForensicFinding.id)).where(ForensicFinding.detection_run_id == detection_run.id, ForensicFinding.severity == "Critical"))
        finding_counts["high"] = db.session.scalar(db.select(db.func.count(ForensicFinding.id)).where(ForensicFinding.detection_run_id == detection_run.id, ForensicFinding.severity == "High"))
        finding_counts["unreviewed"] = db.session.scalar(db.select(db.func.count(ForensicFinding.id)).where(ForensicFinding.detection_run_id == detection_run.id, ForensicFinding.status == "New"))
    ai_runs = db.session.scalars(db.select(AIAnalysisRun).where(AIAnalysisRun.case_id == case.id).order_by(AIAnalysisRun.created_at.desc()).limit(3)).all()
    claim_count = db.session.scalar(db.select(db.func.count(Claim.id)).where(Claim.case_id == case.id)) or 0
    verified_claims = db.session.scalar(db.select(db.func.count(Claim.id)).where(Claim.case_id == case.id, Claim.status.in_(("Verified", "Under Investigator Review", "Closed")))) or 0
    claim_results = {value: db.session.scalar(db.select(db.func.count(VerificationRun.id)).where(VerificationRun.case_id == case.id, VerificationRun.system_result == value)) or 0 for value in ("Supported", "Partially Supported", "Contradicted", "Insufficient Evidence")}
    latest_verification = db.session.scalar(db.select(VerificationRun).where(VerificationRun.case_id == case.id, VerificationRun.status.in_(("Completed", "Completed With Warnings"))).order_by(VerificationRun.completed_at.desc()))
    reviewed_claim_count = db.session.scalar(
        db.select(db.func.count(db.distinct(VerificationRun.claim_id)))
        .join(InvestigatorVerificationReview, InvestigatorVerificationReview.verification_run_id == VerificationRun.id)
        .where(VerificationRun.case_id == case.id)
    ) or 0
    report_count = db.session.scalar(
        db.select(db.func.count(ReportGenerationRun.id)).where(
            ReportGenerationRun.case_id == case.id,
            ReportGenerationRun.status.in_(("Completed", "Completed With Warnings")),
        )
    ) or 0
    latest_report = db.session.scalar(
        db.select(ReportGenerationRun)
        .where(
            ReportGenerationRun.case_id == case.id,
            ReportGenerationRun.status.in_(("Completed", "Completed With Warnings")),
        )
        .order_by(ReportGenerationRun.completed_at.desc(), ReportGenerationRun.id.desc())
    )
    activity_times = [
        case.updated_at,
        latest_evidence[0].uploaded_at if latest_evidence else None,
        timeline_run.completed_at if timeline_run else None,
        detection_run.completed_at if detection_run else None,
        latest_verification.completed_at if latest_verification else None,
        latest_report.completed_at if latest_report else None,
    ]
    last_activity = max(timestamp for timestamp in activity_times if timestamp is not None)

    from app.investigation.workflow import case_alerts, case_health, case_workflow
    integrated_workflow = case_workflow(case)
    investigation_health = case_health(case, integrated_workflow)
    investigation_alerts = case_alerts(case, integrated_workflow)
    package_count = db.session.scalar(
        db.select(db.func.count(InvestigationPackage.id)).where(
            InvestigationPackage.case_id == case.id
        )
    ) or 0

    def stage(label: str, complete: bool, available: bool = False) -> dict:
        return {
            "label": label,
            "state": "Completed" if complete else ("Needs attention" if available else "Not started"),
            "css": "stage-complete" if complete else ("stage-attention" if available else ""),
        }

    progress_stages = (
        stage("Case created", True),
        stage("Evidence added", bool(evidence_count)),
        stage("Integrity verified", bool(evidence_count) and verified_evidence_count == evidence_count, bool(evidence_count)),
        stage("Evidence parsed", bool(event_count), bool(evidence_count)),
        stage("Timeline built", bool(timeline_run), bool(event_count)),
        stage("Detection completed", bool(detection_run), bool(event_count)),
        stage("Claims reviewed", bool(claim_count) and reviewed_claim_count >= claim_count, bool(claim_count)),
        stage("Report generated", bool(report_count), bool(detection_run or reviewed_claim_count)),
    )
    return render_template(
        "cases/detail.html",
        case=case,
        status_form=status_form,
        delete_form=delete_form,
        evidence_count=evidence_count,
        latest_evidence=latest_evidence,
        event_count=event_count,
        latest_events=latest_events,
        timeline_run=timeline_run,
        timeline_form=DeleteForm(),
        detection_run=detection_run,
        detection_form=DeleteForm(),
        finding_counts=finding_counts,
        ai_runs=ai_runs,
        ai_configured=ai_configured(),
        ai_form=DeleteForm(),
        claim_count=claim_count,
        unverified_claim_count=max(0, claim_count-verified_claims),
        claim_results=claim_results,
        latest_verification=latest_verification,
        verified_evidence_count=verified_evidence_count,
        finding_total=finding_total,
        reviewed_claim_count=reviewed_claim_count,
        report_count=report_count,
        latest_report=latest_report,
        last_activity=last_activity,
        progress_stages=integrated_workflow["stages"],
        investigation_workflow=integrated_workflow,
        investigation_health=investigation_health,
        investigation_alerts=investigation_alerts,
        package_count=package_count,
        edge_devices=edge_devices,
    )


@cases.route("/<int:case_id>/edit", methods=["GET", "POST"])
def edit(case_id: int):
    """Edit the descriptive fields and workflow attributes of a case."""
    case = get_case_or_404(case_id)
    form = CaseForm(obj=case)
    if form.validate_on_submit():
        for field, value in form_case_data(form).items():
            setattr(case, field, value)
        try:
            db.session.commit()
        except Exception:
            db.session.rollback()
            flash("The case could not be updated safely. No changes were saved.", "error")
        else:
            flash(f"Case {case.case_number} was updated successfully.", "success")
            return redirect(url_for("cases.detail", case_id=case.id))
    elif request.method == "POST":
        flash_form_errors(form)

    return render_template("cases/edit.html", form=form, case=case)


@cases.post("/<int:case_id>/status")
def update_status(case_id: int):
    """Update only the status field for a case."""
    case = get_case_or_404(case_id)
    form = StatusForm()
    if not form.validate_on_submit():
        flash_form_errors(form)
        return redirect(url_for("cases.detail", case_id=case.id))

    case.status = form.status.data
    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        flash("The status could not be updated safely.", "error")
    else:
        flash(f"Case status changed to {case.status}.", "success")
    return redirect(url_for("cases.detail", case_id=case.id))


@cases.post("/<int:case_id>/delete")
def delete(case_id: int):
    """Delete a case only after a valid CSRF-protected confirmation POST."""
    case = get_case_or_404(case_id)
    form = DeleteForm()
    if not form.validate_on_submit():
        flash_form_errors(form)
        return redirect(url_for("cases.detail", case_id=case.id))

    evidence_count = db.session.scalar(
        db.select(db.func.count(Evidence.id)).where(Evidence.case_id == case.id)
    )
    if evidence_count:
        flash(
            "Delete the case's evidence items before deleting the case record.",
            "error",
        )
        return redirect(url_for("cases.detail", case_id=case.id))

    case_number = case.case_number
    try:
        db.session.delete(case)
        db.session.commit()
    except Exception:
        db.session.rollback()
        flash("The case could not be deleted safely.", "error")
        return redirect(url_for("cases.detail", case_id=case.id))

    flash(f"Case {case_number} was deleted successfully.", "success")
    return redirect(url_for("cases.list_cases"))
