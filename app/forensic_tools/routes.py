"""Thin authenticated UI for verified case-scoped forensic tool workflows."""

import json

from flask import abort, flash, redirect, render_template, request, send_file, url_for
from flask import current_app
from flask_login import current_user

from app.extensions import db
from app.models import Case, Evidence, ForensicToolArtifact, ForensicToolRun
from app.security.permissions import case_scope_statement

from . import forensic_tools
from .adapters.base import ToolValidationError
from .constants import DISPLAY_NAMES
from .forms import ActionForm, AutopsyImportForm, ToolRunForm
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


@forensic_tools.get("/forensic-tools")
def hub():
    from app.guidance.services import tool_cards
    availability = registry().availability()
    allowed_cases = case_scope_statement(current_user, include_research=True).with_only_columns(Case.id).order_by(None)
    recent = db.session.scalars(db.select(ForensicToolRun).where(ForensicToolRun.case_id.in_(allowed_cases)).order_by(ForensicToolRun.started_at.desc()).limit(20)).all()
    return render_template("forensic_tools/hub.html", availability=availability, recent=recent, display_names=DISPLAY_NAMES, tool_cards=tool_cards(availability=availability))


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
    return render_template("forensic_tools/case_tools.html", case=case, evidence=evidence, form=form, runs=runs, availability=registry().availability())


@forensic_tools.get("/tool-runs/<int:run_id>")
def run_detail(run_id):
    run = _run(run_id)
    try: records = json.loads(run.structured_result_json or "[]")
    except json.JSONDecodeError: records = []
    return render_template("forensic_tools/run_detail.html", run=run, records=records, action_form=ActionForm(), import_form=AutopsyImportForm())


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
