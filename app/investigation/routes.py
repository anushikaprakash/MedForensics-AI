"""Authenticated unified investigation, lineage, package, search, and demo routes."""

from __future__ import annotations

from flask import (
    abort,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    send_file,
    session,
    url_for,
)
from flask_login import current_user
from sqlalchemy import or_
from sqlalchemy.orm import joinedload

from app.auth.routes import safe_next_url
from app.extensions import db
from app.models import (
    Case,
    Claim,
    ConnectedInvestigation,
    Evidence,
    ForensicFinding,
    ForensicToolRun,
    InvestigationPackage,
    MFAIAnalysisRun,
    NormalizedEvent,
    ParsingRun,
    ReportGenerationRun,
    utc_now,
)
from app.security.audit import record_event
from app.security.permissions import can_read_case, can_write_case, case_scope_statement
from app.services.parsing_service import ParsingServiceError, parse_evidence

from . import investigation
from .demo import demo_readiness
from .forms import ActionForm, ArchiveForm, ConnectedInvestigationForm, ConnectedReviewForm, PackageForm
from .lineage import build_lineage
from .packages import PackageServiceError, create_package, package_path, verify_package
from .pipeline import run_forensic_pipeline
from .workflow import case_workflow, command_center


CONNECTED_TABS = {"overview", "evidence", "ai", "forensics", "report"}


def _connected(investigation_id: int, *, write: bool = False) -> ConnectedInvestigation:
    row = db.session.get(ConnectedInvestigation, investigation_id)
    if row is None or not can_read_case(current_user, row.case_id):
        abort(404)
    if write and not can_write_case(current_user, row.case_id):
        abort(403)
    return row


def _case(case_id: int) -> Case:
    row = db.session.get(Case, case_id)
    if row is None:
        abort(404)
    return row


def _package(package_id: int) -> InvestigationPackage:
    row = db.session.get(InvestigationPackage, package_id)
    if row is None:
        abort(404)
    return row


@investigation.get("/investigation")
def command_center_route():
    return render_template("index.html", dashboard=command_center(current_user))


@investigation.get("/cases-and-incidents")
def detected_incidents():
    """One read-only projection joining incidents, investigations, and cases."""
    from app.monitoring.models import IncidentCandidate

    cases = db.session.scalars(
        case_scope_statement(current_user, include_research=True)
        .order_by(Case.updated_at.desc(), Case.id.desc())
    ).all()
    case_ids = [case.id for case in cases]
    incidents = db.session.scalars(
        db.select(IncidentCandidate).where(
            db.or_(IncidentCandidate.case_id.is_(None), IncidentCandidate.case_id.in_(case_ids or [-1]))
        ).order_by(IncidentCandidate.updated_at.desc(), IncidentCandidate.id.desc())
    ).all()
    incident_by_case = {}
    for item in incidents:
        if item.case_id is not None:
            incident_by_case.setdefault(item.case_id, item)
    rows = []
    for case in cases:
        connected = case.connected_investigation
        mfai = db.session.scalar(db.select(MFAIAnalysisRun).where(
            MFAIAnalysisRun.case_id == case.id, MFAIAnalysisRun.status == "Completed"
        ).order_by(MFAIAnalysisRun.completed_at.desc(), MFAIAnalysisRun.id.desc()))
        report = db.session.scalar(db.select(ReportGenerationRun).where(
            ReportGenerationRun.case_id == case.id,
            ReportGenerationRun.status.in_(("Completed", "Completed With Warnings")),
        ).order_by(ReportGenerationRun.completed_at.desc(), ReportGenerationRun.id.desc()))
        findings = db.session.scalars(db.select(ForensicFinding).where(
            ForensicFinding.case_id == case.id,
            ForensicFinding.status.notin_(("Dismissed",)),
        ).order_by(ForensicFinding.created_at.desc(), ForensicFinding.id.desc())).all()
        incident = incident_by_case.get(case.id)
        rows.append({"incident": incident, "investigation": connected, "case": case,
                     "findings": findings, "mfai": mfai, "report": report})
    for incident in incidents:
        if incident.case_id is None:
            rows.append({"incident": incident, "investigation": None, "case": None,
                         "findings": [], "mfai": None, "report": None})
    all_rows = rows
    active_rows = [row for row in all_rows if row["case"] and row["case"].status in {"Open", "Under Investigation"}]
    alert_rows = [row for row in all_rows if (row["incident"] and row["incident"].status in {"New", "Under Review", "Investigating"}) or any(f.status in {"New", "Under Review", "Needs More Evidence"} for f in row["findings"])]
    counts = {"all": len(all_rows), "active": len(active_rows), "alerts": len(alert_rows)}
    state = request.args.get("state", "all")
    if state == "active":
        rows = active_rows
    elif state == "alerts":
        rows = alert_rows
    return render_template("investigation/detected_incidents.html", rows=rows, state=state, counts=counts)


@investigation.route("/investigations/start", methods=["GET", "POST"])
def connected_start():
    if current_user.role not in {"Administrator", "Investigator"}:
        abort(403)
    from .connected import ConnectedInvestigationError, create_connected_investigation
    form = ConnectedInvestigationForm()
    if form.validate_on_submit():
        submitted_url = form.application_url.data
        submitted_connection_type = form.connection_type.data
        try:
            row = create_connected_investigation({
                "investigation_title": form.investigation_title.data,
                "application_name": form.application_name.data,
                "application_url": form.application_url.data,
                "connection_type": form.connection_type.data,
            }, current_user)
        except ConnectedInvestigationError as error:
            flash(str(error), "error")
        else:
            if row.application_url != submitted_url.rstrip("/"):
                flash("Tracking parameters and URL fragments were removed from the application URL.", "success")
            if row.connection_type != submitted_connection_type:
                flash("This external URL was saved in evidence-upload mode because connected collection is limited to the authorized local demonstration source.", "success")
            flash(f"Investigation {row.investigation_reference} created. No application data is accessed until Analyze Application is selected.", "success")
            return redirect(url_for("investigation.connected_workspace", investigation_id=row.id, tab="overview"))
    elif request.method == "POST":
        for errors in form.errors.values():
            for error in errors:
                flash(error, "error")
    return render_template("investigation/connected_start.html", form=form)


@investigation.get("/investigations/source-status")
def source_status():
    if current_user.role not in {"Administrator", "Investigator"}:
        abort(403)
    from .connected import connector_status
    return jsonify(connector_status())


@investigation.get("/investigations/current")
def connected_current():
    tab = request.args.get("tab", "overview")
    if tab not in CONNECTED_TABS:
        abort(404)
    allowed = case_scope_statement(current_user, include_research=True).with_only_columns(Case.id).order_by(None)
    row = db.session.scalar(db.select(ConnectedInvestigation).where(
        ConnectedInvestigation.case_id.in_(allowed)
    ).order_by(ConnectedInvestigation.updated_at.desc(), ConnectedInvestigation.id.desc()))
    return redirect(url_for("investigation.connected_workspace", investigation_id=row.id, tab=tab)) if row else redirect(url_for("investigation.connected_start"))


@investigation.get("/investigations/<int:investigation_id>")
def connected_workspace(investigation_id: int):
    row = _connected(investigation_id)
    tab = request.args.get("tab", "overview")
    if tab not in CONNECTED_TABS:
        abort(404)
    from .connected import workspace_data
    review_form = ConnectedReviewForm(human_review_state=(
        row.human_review_state if row.human_review_state != "PENDING" else "INCONCLUSIVE"
    ), human_review_note=row.human_review_note)
    return render_template("investigation/connected_workspace.html", investigation=row,
        tab=tab, review_form=review_form, action_form=ActionForm(), **workspace_data(row))


@investigation.post("/investigations/<int:investigation_id>/analyze")
def connected_analyze(investigation_id: int):
    row = _connected(investigation_id, write=True)
    form = ActionForm()
    if not form.validate_on_submit():
        abort(400)
    from .connected import ConnectedInvestigationError, analyze_application
    try:
        result = analyze_application(row, current_user)
        if not result.get("limited"):
            message = "Application analysis completed from preserved connector evidence."
        elif result.get("evidence_ids"):
            message = "Authorized investigator-supplied evidence analyzed; URL-only access remains limited."
        else:
            message = "URL-only investigation recorded with its evidence limitation."
        flash(message, "success")
    except ConnectedInvestigationError as error:
        flash(str(error), "error")
    return redirect(url_for("investigation.connected_workspace", investigation_id=row.id, tab="overview"))


@investigation.post("/investigations/<int:investigation_id>/review")
def connected_review(investigation_id: int):
    row = _connected(investigation_id, write=True)
    form = ConnectedReviewForm()
    if not form.validate_on_submit():
        flash("Select a valid review state and keep the note within 4,000 characters.", "error")
    else:
        from .connected import save_review
        save_review(row, form.human_review_state.data, form.human_review_note.data, current_user)
        flash("Human investigator review saved.", "success")
    destination_tab = request.args.get("next", "ai")
    if destination_tab not in {"ai", "report"}:
        destination_tab = "ai"
    return redirect(url_for("investigation.connected_workspace", investigation_id=row.id, tab=destination_tab))


@investigation.post("/investigations/<int:investigation_id>/report")
def connected_report(investigation_id: int):
    row = _connected(investigation_id, write=True)
    form = ActionForm()
    if not form.validate_on_submit():
        abort(400)
    from .connected import ConnectedInvestigationError, generate_final_report
    try:
        report = generate_final_report(row, current_user)
        flash(f"Final report {report.run_reference} generated and SHA-256 verified.", "success")
    except ConnectedInvestigationError as error:
        flash(str(error), "error")
    return redirect(url_for("investigation.connected_workspace", investigation_id=row.id, tab="report"))


@investigation.post("/investigations/<int:investigation_id>/report/verify")
def connected_report_verify(investigation_id: int):
    row = _connected(investigation_id, write=True)
    form = ActionForm()
    if not form.validate_on_submit() or row.report_run is None:
        abort(400)
    from app.reports.services import verify_pdf
    status = verify_pdf(row.report_run)
    flash(f"Final report integrity: {status}.", "success" if status == "Verified" else "error")
    return redirect(url_for("investigation.connected_workspace", investigation_id=row.id, tab="report"))


@investigation.post("/investigations/<int:investigation_id>/evidence/<int:evidence_id>/verify")
def connected_evidence_verify(investigation_id: int, evidence_id: int):
    row = _connected(investigation_id, write=True)
    form = ActionForm()
    item = db.session.scalar(db.select(Evidence).where(Evidence.id == evidence_id, Evidence.case_id == row.case_id))
    if not form.validate_on_submit() or item is None:
        abort(400)
    from app.evidence.services import verify_evidence_integrity
    status = verify_evidence_integrity(item, current_user.username)
    flash(f"{item.evidence_number} integrity: {status}.", "success" if status == "Verified" else "error")
    return redirect(url_for("investigation.connected_workspace", investigation_id=row.id, tab="evidence"))


@investigation.get("/cases/<int:case_id>/lineage")
def lineage(case_id: int):
    case = _case(case_id)
    graph = build_lineage(
        case,
        focus=request.args.get("focus", "")[:80],
        node_type=request.args.get("type", "")[:40],
        source_type=request.args.get("source", "")[:80],
    )
    return render_template("investigation/lineage.html", case=case, graph=graph)


@investigation.post("/cases/<int:case_id>/parse-pending")
def parse_pending(case_id: int):
    from app.parsers import PARSERS
    case = _case(case_id)
    form = ActionForm()
    if not form.validate_on_submit():
        abort(400)
    workflow = case_workflow(case)
    parsed_ids = set(db.session.scalars(db.select(ParsingRun.evidence_id).where(
        ParsingRun.evidence_id.in_([item.id for item in workflow['evidence']]),
        ParsingRun.status.in_(("Completed", "Completed With Warnings")),
    )).all())
    pending = [
        item for item in workflow["evidence"]
        if item.id not in parsed_ids
    ]
    results = {"completed": 0, "failed": 0, "skipped": 0}
    for item in pending:
        if item.integrity_status in {"Mismatch", "Missing"} or item.file_extension.lower() not in PARSERS:
            results["skipped"] += 1
            continue
        try:
            parse_evidence(item)
            results["completed"] += 1
        except ParsingServiceError:
            results["failed"] += 1
    record_event(
        "Pending evidence parsed", "Forensic Activity", "Success" if not results["failed"] else "Warning",
        case_id=case.id, target_type="Case", target_id=case.id,
        target_reference=case.case_number, details=results,
    )
    flash(
        f"Bulk parsing finished: {results['completed']} completed, {results['failed']} failed, {results['skipped']} skipped.",
        "success" if not results["failed"] else "error",
    )
    return redirect(url_for("cases.detail", case_id=case.id))


@investigation.post("/cases/<int:case_id>/forensic-pipeline")
def forensic_pipeline(case_id: int):
    case = _case(case_id)
    form = ActionForm()
    if not form.validate_on_submit():
        abort(400)
    result = run_forensic_pipeline(case, current_user)
    if result["status"] == "Completed":
        flash(
            f"Forensic pipeline completed: {result['parsing']['parsed_records']} parsed records "
            f"and {result['detection']['findings']} current findings.", "success",
        )
    else:
        failed_stage = next(
            (name for name in ("integrity", "parsing", "timeline", "detection")
             if result[name]["status"] == "Failed"), "analysis",
        )
        flash(f"Forensic pipeline stopped at {failed_stage}; earlier stage results were preserved.", "error")
    return redirect(url_for("cases.detail", case_id=case.id))


@investigation.get("/cases/<int:case_id>/packages")
def packages(case_id: int):
    case = _case(case_id)
    rows = db.session.scalars(
        db.select(InvestigationPackage).where(InvestigationPackage.case_id == case.id)
        .order_by(InvestigationPackage.generated_at.desc(), InvestigationPackage.id.desc())
    ).all()
    return render_template(
        "investigation/packages.html", case=case, packages=rows, form=PackageForm()
    )


@investigation.post("/cases/<int:case_id>/packages")
def create_package_route(case_id: int):
    case = _case(case_id)
    form = PackageForm()
    if not form.validate_on_submit():
        flash("Select at least one valid package artifact.", "error")
        return redirect(url_for("investigation.packages", case_id=case.id))
    try:
        package = create_package(case, current_user, form.selected())
    except (PackageServiceError, OSError, ValueError) as error:
        flash(str(error), "error")
        return redirect(url_for("investigation.packages", case_id=case.id))
    record_event(
        "Investigation package created", "Forensic Activity", "Success",
        case_id=case.id, target_type="InvestigationPackage", target_id=package.id,
        target_reference=package.package_reference,
        details={"artifact_count": len(form.selected()), "original_evidence_included": False},
    )
    flash(f"Investigation package {package.package_reference} created.", "success")
    return redirect(url_for("investigation.package_detail", package_id=package.id))


@investigation.get("/packages/<int:package_id>")
def package_detail(package_id: int):
    return render_template(
        "investigation/package_detail.html", package=_package(package_id), form=ActionForm()
    )


@investigation.get("/packages/<int:package_id>/download")
def package_download(package_id: int):
    package = _package(package_id)
    path = package_path(package)
    if not path.is_file():
        abort(404)
    return send_file(
        path,
        as_attachment=True,
        download_name=f"{package.package_reference}-{package.case.case_number}.zip",
        mimetype="application/zip",
    )


@investigation.post("/packages/<int:package_id>/verify")
def package_verify(package_id: int):
    package = _package(package_id)
    form = ActionForm()
    if not form.validate_on_submit():
        abort(400)
    status = verify_package(package)
    record_event(
        "Investigation package verified", "Forensic Activity", status,
        case_id=package.case_id, target_type="InvestigationPackage", target_id=package.id,
        target_reference=package.package_reference, details={"status": status},
    )
    flash(f"Package integrity: {status}.", "success" if status == "Verified" else "error")
    return redirect(url_for("investigation.package_detail", package_id=package.id))


@investigation.route("/cases/<int:case_id>/archive", methods=["GET", "POST"])
def archive_case(case_id: int):
    case = _case(case_id)
    workflow = case_workflow(case)
    warnings = [
        item["label"] for item in workflow["stages"]
        if item["key"] != "case" and item["state"] not in {"Completed"}
    ]
    form = ArchiveForm()
    if request.method == "POST" and form.validate_on_submit():
        if case.is_archived:
            flash("This case is already archived.", "error")
            return redirect(url_for("cases.detail", case_id=case.id))
        case.is_archived = True
        case.archived_at = utc_now()
        case.archived_by = current_user.username
        db.session.commit()
        record_event(
            "Case archived", "Case Management", "Success", case_id=case.id,
            target_type="Case", target_id=case.id, target_reference=case.case_number,
            details={"warnings_acknowledged": warnings},
        )
        flash(f"Case {case.case_number} was archived and is now read-only.", "success")
        return redirect(url_for("cases.detail", case_id=case.id))
    return render_template(
        "investigation/archive.html", case=case, workflow=workflow, warnings=warnings, form=form
    )


@investigation.post("/cases/<int:case_id>/restore")
def restore_case(case_id: int):
    case = _case(case_id)
    form = ActionForm()
    if not form.validate_on_submit():
        abort(400)
    if not case.is_archived:
        flash("This case is already active.", "error")
        return redirect(url_for("cases.detail", case_id=case.id))
    case.is_archived = False
    case.archived_at = None
    case.archived_by = None
    db.session.commit()
    record_event(
        "Case restored", "Case Management", "Success", case_id=case.id,
        target_type="Case", target_id=case.id, target_reference=case.case_number,
    )
    flash(f"Case {case.case_number} was restored to active workflow.", "success")
    return redirect(url_for("cases.detail", case_id=case.id))


@investigation.get("/demo")
def demo_center():
    return render_template(
        "investigation/demo.html", readiness=demo_readiness()
    )


@investigation.get("/search")
def search():
    query = request.args.get("q", "").strip()[:150]
    results = []
    authorized_ids = (
        case_scope_statement(current_user, include_research=True)
        .with_only_columns(Case.id).order_by(None)
    )
    if query:
        escaped = query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        pattern = f"%{escaped}%"
        for row in db.session.scalars(db.select(Case).where(
            Case.id.in_(authorized_ids),
            or_(Case.case_number.ilike(pattern, escape="\\"), Case.title.ilike(pattern, escape="\\")),
        ).limit(15)).all():
            results.append(("Case", row.case_number, row.title, url_for("cases.detail", case_id=row.id), row.case_number))
        searches = (
            (Evidence, Evidence.evidence_number, "Evidence", lambda row: row.original_filename, lambda row: url_for("evidence.detail", evidence_id=row.id)),
            (NormalizedEvent, NormalizedEvent.event_number, "Event", lambda row: row.event_action or row.event_category, lambda row: url_for("events.detail", event_id=row.id)),
            (ForensicFinding, ForensicFinding.finding_number, "Finding", lambda row: row.title, lambda row: url_for("detection.finding_detail", finding_id=row.id)),
            (Claim, Claim.claim_number, "Claim", lambda row: row.claim_text, lambda row: url_for("claims.detail", claim_id=row.id)),
            (ReportGenerationRun, ReportGenerationRun.run_reference, "Report", lambda row: row.report_title, lambda row: url_for("reports.detail", run_id=row.id)),
            (ForensicToolRun, ForensicToolRun.run_reference, "Tool Result", lambda row: f"{row.tool_name}: {row.summary or row.status}", lambda row: url_for("forensic_tools.run_detail", run_id=row.id)),
        )
        for model, reference, kind, detail, link in searches:
            columns = {
                Evidence: (Evidence.original_filename, Evidence.source_system),
                NormalizedEvent: (NormalizedEvent.event_action, NormalizedEvent.username, NormalizedEvent.hostname, NormalizedEvent.source_system),
                ForensicFinding: (ForensicFinding.title, ForensicFinding.rule_name),
                Claim: (Claim.claim_text,),
                ReportGenerationRun: (ReportGenerationRun.report_title,),
                ForensicToolRun: (ForensicToolRun.tool_name, ForensicToolRun.summary),
            }[model]
            for row in db.session.scalars(db.select(model).options(joinedload(model.case)).where(
                model.case_id.in_(authorized_ids), or_(reference.ilike(pattern, escape="\\"),
                    *(column.ilike(pattern, escape="\\") for column in columns))
            ).order_by(model.id.desc()).limit(15)).all():
                results.append((kind, getattr(row, reference.key), detail(row), link(row), row.case.case_number))
    return render_template("investigation/search.html", query=query, results=results[:60])


@investigation.post("/presentation-mode")
def presentation_mode():
    form = ActionForm()
    if not form.validate_on_submit():
        abort(400)
    requested = request.form.get("mode")
    if requested in {"on", "off"}:
        session["presentation_mode"] = requested == "on"
    else:
        session["presentation_mode"] = not bool(session.get("presentation_mode"))
    destination = safe_next_url(request.form.get("next")) or url_for("investigation.command_center_route")
    return redirect(destination)


@investigation.get("/system-architecture")
def system_architecture():
    from app.guidance.routes import flow_rows
    from app.guidance.services import selected_case
    case, cases = selected_case()
    return render_template('guidance/flow.html', title='System Map', case=case, cases=cases, steps=flow_rows(case), demo=False)


@investigation.get('/system-health')
def system_health():
    from app.security.routes import readiness_checks
    # Authenticated internal health only, without granting access to audit/admin.
    allowed = {'Database', 'Migration revision', 'Evidence storage', 'Report storage',
               'MFAI bundle', 'Runtime dependencies', 'Environment'}
    checks = [row for row in readiness_checks() if row[0] in allowed or row[0].startswith('Forensic tool:')]
    return render_template('security/status.html', checks=checks, internal_health=True)
