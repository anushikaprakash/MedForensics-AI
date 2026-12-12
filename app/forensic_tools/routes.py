"""Thin authenticated UI for verified case-scoped forensic tool workflows."""

import json

from flask import abort, flash, redirect, render_template, request, send_file, url_for
from flask import current_app
from flask_login import current_user

from app.extensions import db
from app.models import Case, Evidence, ForensicAcquisition, ForensicToolArtifact, ForensicToolRun
from app.security.permissions import can_write_case, case_scope_statement

from . import forensic_tools
from .adapters.base import ToolValidationError
from .constants import DISPLAY_NAMES
from .acquisition import capability_status, create_raw_acquisition
from .compatibility import compatibility_matrix
from .forms import ActionForm, AutopsyImportForm, ForensicAcquisitionForm, ToolRunForm
from .intelligence import correlation_summary, evidence_guidance, metadata_view, result_interpretation
from .registry import registry
from .services import (
    artifact_path, execute_cli, import_autopsy_result, launch_autopsy,
    launch_wireshark, prepare_autopsy,
)


def _case(case_id):
    row = db.session.get(Case, case_id)
    if row is None: abort(404)
    return row


def _run(run_id):
    row = db.session.get(ForensicToolRun, run_id)
    if row is None: abort(404)
    return row


def _acquisition(acquisition_id):
    row = db.session.get(ForensicAcquisition, acquisition_id)
    if row is None: abort(404)
    return row


@forensic_tools.get("/forensic-tools")
def hub():
    from app.guidance.services import tool_cards
    availability = registry().availability()
    allowed_cases = case_scope_statement(current_user, include_research=True).with_only_columns(Case.id).order_by(None)
    recent = db.session.scalars(db.select(ForensicToolRun).where(ForensicToolRun.case_id.in_(allowed_cases)).order_by(ForensicToolRun.started_at.desc()).limit(20)).all()
    acquisitions = db.session.scalars(db.select(ForensicAcquisition).where(ForensicAcquisition.case_id.in_(allowed_cases)).order_by(ForensicAcquisition.started_at.desc()).limit(10)).all()
    return render_template("forensic_tools/hub.html", availability=availability, recent=recent,
                           acquisitions=acquisitions, acquisition_capabilities=capability_status(),
                           display_names=DISPLAY_NAMES, tool_cards=tool_cards(availability=availability))


@forensic_tools.route("/cases/<int:case_id>/tools", methods=["GET", "POST"])
def case_tools(case_id):
    case = _case(case_id)
    evidence = db.session.scalars(db.select(Evidence).where(Evidence.case_id == case.id).order_by(Evidence.uploaded_at.desc())).all()
    form = ToolRunForm()
    form.evidence_id.choices = [(item.id, f"{item.evidence_number} · {item.original_filename}") for item in evidence]
    if request.method == 'GET':
        selected_id = request.args.get('evidence_id', type=int)
        if selected_id is not None:
            if not any(item.id == selected_id for item in evidence): abort(404)
            form.evidence_id.data = selected_id
        tool = request.args.get('tool')
        if tool in DISPLAY_NAMES: form.tool_id.data = tool
    if form.validate_on_submit():
        selected = db.session.scalar(db.select(Evidence).where(Evidence.id == form.evidence_id.data, Evidence.case_id == case.id))
        if selected is None: abort(400)
        try:
            execution_mode = current_app.config.get("FORENSIC_EXECUTION_MODE", "local")
            if execution_mode == "worker":
                from app.forensic_worker.services import queue_job
                if form.tool_id.data == "wireshark":
                    raise ToolValidationError("Wireshark is a local desktop companion; use TShark for a persisted worker result.")
                options = {"plugin": form.volatility_plugin.data} if form.tool_id.data == "volatility3" else None
                run = queue_job(selected, form.tool_id.data, current_user, options)
            elif execution_mode == "disabled":
                raise ToolValidationError("External forensic execution is disabled for this deployment.")
            elif form.tool_id.data == "autopsy":
                run = prepare_autopsy(selected, current_user)
            elif form.tool_id.data == "wireshark":
                run = launch_wireshark(selected, current_user)
            else:
                options = {"plugin": form.volatility_plugin.data} if form.tool_id.data == "volatility3" else None
                run = execute_cli(selected, form.tool_id.data, current_user, options)
            flash(f"{run.run_reference}: {run.status}.", "success" if run.status.startswith("Completed") else "error" if run.status == "Failed" else "success")
            return redirect(url_for("forensic_tools.run_detail", run_id=run.id))
        except ToolValidationError as exc:
            flash(str(exc), "error")
    runs = db.session.scalars(db.select(ForensicToolRun).where(ForensicToolRun.case_id == case.id).order_by(ForensicToolRun.started_at.desc())).all()
    evidence_routes = {item.id: compatibility_matrix(item) for item in evidence}
    return render_template("forensic_tools/case_tools.html", case=case, evidence=evidence,
                           evidence_routes=evidence_routes, form=form, runs=runs,
                           correlation=correlation_summary(case.id), availability=registry().availability())


@forensic_tools.get("/tool-runs/<int:run_id>")
def run_detail(run_id):
    run = _run(run_id)
    try: records = json.loads(run.structured_result_json or "[]")
    except (json.JSONDecodeError, TypeError): records = []
    if isinstance(records, dict):
        records = [records]
    elif not isinstance(records, list):
        records = []
    return render_template("forensic_tools/run_detail.html", run=run, records=records,
                           interpretation=result_interpretation(run), metadata=metadata_view(run),
                           action_form=ActionForm(), import_form=AutopsyImportForm())


@forensic_tools.route("/forensic-tools/acquisition", methods=["GET", "POST"])
def acquisition_create():
    writable_cases = [case for case in db.session.scalars(
        case_scope_statement(current_user, include_research=True)
        .where(Case.is_archived.is_(False)).order_by(Case.updated_at.desc(), Case.id.desc())
    ).all() if can_write_case(current_user, case.id)]
    form = ForensicAcquisitionForm()
    form.case_id.choices = [(case.id, f"{case.case_number} — {case.title}") for case in writable_cases]
    if request.method == "GET":
        selected = request.args.get("case_id", type=int)
        if selected is not None:
            if selected not in {case.id for case in writable_cases}: abort(404)
            form.case_id.data = selected
    if form.validate_on_submit():
        case = db.session.get(Case, form.case_id.data)
        if case is None or not can_write_case(current_user, case.id): abort(404)
        try:
            acquisition = create_raw_acquisition(
                case=case, upload=form.source_file.data,
                source_description=form.source_description.data,
                source_type=form.source_type.data, evidence_type=form.evidence_type.data,
                notes=form.notes.data, user=current_user._get_current_object(),
                authorization_confirmed=form.authorization_confirmed.data,
            )
        except (ToolValidationError, OSError, ValueError) as exc:
            flash(str(exc), "error")
        else:
            flash(f"{acquisition.acquisition_reference}: RAW/DD image created and verified.", "success")
            return redirect(url_for("forensic_tools.acquisition_detail", acquisition_id=acquisition.id))
    elif request.method == "POST":
        for messages in form.errors.values():
            for message in messages: flash(message, "error")
    return render_template("forensic_tools/acquisition.html", form=form,
                           capabilities=capability_status(), writable_cases=writable_cases)


@forensic_tools.get("/forensic-acquisitions/<int:acquisition_id>")
def acquisition_detail(acquisition_id):
    acquisition = _acquisition(acquisition_id)
    guidance = evidence_guidance(acquisition.evidence) if acquisition.evidence else None
    return render_template("forensic_tools/acquisition_detail.html",
                           acquisition=acquisition, guidance=guidance,
                           capabilities=capability_status())


@forensic_tools.post("/tool-runs/<int:run_id>/launch-autopsy")
def autopsy_launch(run_id):
    run = _run(run_id)
    form = ActionForm()
    if not form.validate_on_submit(): abort(400)
    try:
        launch_autopsy(run, current_user)
        flash("Autopsy was launched. Complete the analysis there, export a result, then return to this run.", "success")
    except ToolValidationError as exc:
        flash(str(exc), "error")
    return redirect(url_for("forensic_tools.run_detail", run_id=run.id))


@forensic_tools.post("/tool-runs/<int:run_id>/import-autopsy")
def autopsy_import(run_id):
    run = _run(run_id)
    form = AutopsyImportForm()
    if not form.validate_on_submit():
        flash("Select a supported real Autopsy export.", "error")
        return redirect(url_for("forensic_tools.run_detail", run_id=run.id))
    try:
        import_autopsy_result(run, form.result_file.data, current_user, analysis_attested=form.analysis_attested.data)
        flash("The investigator-attested Autopsy export was hashed, parsed, and linked to this case and evidence.", "success")
    except (ToolValidationError, OSError, ValueError, json.JSONDecodeError) as exc:
        flash(str(exc), "error")
    return redirect(url_for("forensic_tools.run_detail", run_id=run.id))


@forensic_tools.get("/tool-artifacts/<int:artifact_id>/download")
def artifact_download(artifact_id):
    artifact = db.session.get(ForensicToolArtifact, artifact_id)
    if artifact is None: abort(404)
    path = artifact_path(artifact)
    if not path.is_file(): abort(404)
    return send_file(path, as_attachment=True, download_name=f"{artifact.artifact_reference}-{artifact.storage_filename}", mimetype=artifact.media_type)
