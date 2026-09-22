"""Authorized research dashboard, execution, replay, export, and reports."""

import json
from pathlib import Path

from flask import abort, current_app, flash, make_response, redirect, render_template, request, url_for
from flask_login import current_user

from app.extensions import db
from .exporters import csv_export, experiment_payload, research_report_html, research_report_pdf
from .forms import ActionForm, ExperimentForm, ManualTimingForm, ReplayForm
from .models import Experiment, ExperimentRun, MetricResult, SyntheticScenario
from .replay_engine import apply_replay_action, replay_snapshot
from .services import ResearchServiceError, create_experiment, execute_experiment, record_manual_baseline, sync_scenarios
from .validators import safe_artifact_directory

from . import research


def _enabled():
    if not current_app.config.get("RESEARCH_ENABLED"):
        abort(404)


def _experiment(experiment_id):
    value = db.session.get(Experiment, experiment_id)
    if value is None: abort(404)
    return value


def _run(run_id):
    value = db.session.get(ExperimentRun, run_id)
    if value is None: abort(404)
    return value


def _load_result(value):
    try: return json.loads(value) if value else None
    except json.JSONDecodeError: return None


@research.get("")
def dashboard():
    _enabled(); sync_scenarios()
    experiments = db.session.scalars(db.select(Experiment).order_by(Experiment.created_at.desc(), Experiment.id.desc()).limit(25)).all()
    counts = {
        "total": db.session.scalar(db.select(db.func.count(Experiment.id))) or 0,
        "completed": db.session.scalar(db.select(db.func.count(Experiment.id)).where(Experiment.status.in_(("Completed", "Completed With Warnings")))) or 0,
        "failed": db.session.scalar(db.select(db.func.count(Experiment.id)).where(Experiment.status == "Failed")) or 0,
        "scenarios": db.session.scalar(db.select(db.func.count(db.func.distinct(Experiment.scenario_id)))) or 0,
        "runs": db.session.scalar(db.select(db.func.count(ExperimentRun.id))) or 0,
    }
    latest = {}
    for category, name, label in (
        ("Parser", "Field Extraction Accuracy", "Parser Accuracy"), ("Timeline", "Ordering Accuracy", "Timeline Accuracy"),
        ("Detection", "Precision", "Detection Precision"), ("Detection", "Recall", "Detection Recall"),
        ("Detection", "F1 Score", "Detection F1"), ("Claim", "Classification Accuracy", "Claim Accuracy"),
        ("Traceability", "Traceability Rate", "Traceability"), ("AI", "Grounding Success Rate", "AI Grounding"),
    ):
        metric = db.session.scalar(db.select(MetricResult).where(MetricResult.metric_category == category, MetricResult.metric_name == name, MetricResult.metric_value.is_not(None)).order_by(MetricResult.created_at.desc(), MetricResult.id.desc()))
        latest[label] = metric.metric_value if metric else None
    return render_template("research/dashboard.html", experiments=experiments, counts=counts, latest_metrics=latest)


@research.route("/experiments/new", methods=["GET", "POST"])
def new_experiment():
    _enabled(); sync_scenarios(); form = ExperimentForm()
    scenarios = db.session.scalars(db.select(SyntheticScenario).order_by(SyntheticScenario.scenario_code)).all()
    form.scenario_code.choices = [(item.scenario_code, f"{item.scenario_code} - {item.name}") for item in scenarios]
    if form.validate_on_submit():
        modules = ["Parser", "Claims"]
        if form.evaluate_timeline.data: modules.append("Timeline")
        if form.evaluate_detection.data: modules.append("Detection")
        if form.evaluate_ai.data: modules.append("AI")
        if form.evaluate_report.data: modules.append("Report")
        try:
            experiment = create_experiment(name=form.name.data, description=form.description.data, scenario_code=form.scenario_code.data, seed=form.seed.data, run_count=form.run_count.data, dataset_size=form.dataset_size.data, ai_mode=form.ai_mode.data if form.evaluate_ai.data else "Disabled", replay_mode=form.replay_mode.data, modules=modules, created_by=current_user.display_name, created_by_id=current_user.id, notes=form.notes.data)
        except (ValueError, ResearchServiceError) as error:
            flash(str(error), "error")
        else:
            flash(f"Experiment {experiment.experiment_reference} created. No metrics exist until it is run.", "success")
            return redirect(url_for("research.experiment_detail", experiment_id=experiment.id))
    return render_template("research/new_experiment.html", form=form)


@research.get("/experiments/<int:experiment_id>")
def experiment_detail(experiment_id):
    _enabled(); experiment = _experiment(experiment_id)
    return render_template("research/experiment_detail.html", experiment=experiment, action_form=ActionForm(), timing_form=ManualTimingForm())


@research.post("/experiments/<int:experiment_id>/run")
def run_experiment(experiment_id):
    _enabled(); experiment = _experiment(experiment_id); form = ActionForm()
    if not form.validate_on_submit(): abort(400)
    try: execute_experiment(experiment)
    except ResearchServiceError as error: flash(str(error), "error")
    else: flash(f"Experiment {experiment.experiment_reference} finished with status {experiment.status}.", "success")
    return redirect(url_for("research.experiment_detail", experiment_id=experiment.id))


@research.post("/experiments/<int:experiment_id>/manual-timing")
def manual_timing(experiment_id):
    _enabled(); experiment = _experiment(experiment_id); form = ManualTimingForm()
    if not form.validate_on_submit(): flash("Enter a measured duration between 1 ms and 24 hours.", "error")
    else:
        try: record_manual_baseline(experiment, form.milliseconds.data)
        except ResearchServiceError as error: flash(str(error), "error")
        else: flash("Measured manual baseline saved. Existing automated results were not changed.", "success")
    return redirect(url_for("research.experiment_detail", experiment_id=experiment.id))


@research.get("/runs/<int:run_id>")
def run_detail(run_id):
    _enabled(); run = _run(run_id)
    results = {key: _load_result(getattr(run, f"{key}_result")) for key in ("parser", "timeline", "detection", "claim", "ai", "report", "performance", "traceability")}
    return render_template("research/run_detail.html", run=run, results=results)


@research.route("/replay/<int:run_id>", methods=["GET", "POST"])
def replay(run_id):
    _enabled(); run = _run(run_id)
    if not run.artifact_directory: abort(404)
    root = Path(current_app.config["RESEARCH_DATA_FOLDER"]); directory = safe_artifact_directory(root, run.artifact_directory)
    truth_path = directory / "ground_truth.json"
    if not truth_path.is_file(): abort(404)
    truth = json.loads(truth_path.read_text(encoding="utf-8")); form = ReplayForm(speed=run.replay_speed)
    if form.validate_on_submit():
        try: snapshot = apply_replay_action(run, truth, form.action.data, form.speed.data)
        except ValueError as error: flash(str(error), "error")
        else: db.session.commit(); flash(f"Replay is now {snapshot['status']}.", "success")
        return redirect(url_for("research.replay", run_id=run.id))
    return render_template("research/replay.html", run=run, snapshot=replay_snapshot(run, truth), form=form)


@research.get("/experiments/<int:experiment_id>/export.json")
def export_json(experiment_id):
    _enabled(); experiment = _experiment(experiment_id)
    response = make_response(json.dumps(experiment_payload(experiment), indent=2, sort_keys=True, ensure_ascii=False) + "\n")
    response.headers["Content-Type"] = "application/json; charset=utf-8"; response.headers["Content-Disposition"] = f'attachment; filename="{experiment.experiment_reference}.json"'
    return response


@research.get("/experiments/<int:experiment_id>/export.csv")
def export_csv(experiment_id):
    _enabled(); experiment = _experiment(experiment_id); response = make_response(csv_export(experiment))
    response.headers["Content-Type"] = "text/csv; charset=utf-8"; response.headers["Content-Disposition"] = f'attachment; filename="{experiment.experiment_reference}.csv"'
    return response


@research.get("/experiments/<int:experiment_id>/report.html")
def report_html(experiment_id):
    _enabled(); experiment = _experiment(experiment_id); return research_report_html(experiment)


@research.get("/experiments/<int:experiment_id>/report.json")
def report_json(experiment_id):
    return export_json(experiment_id)


@research.get("/experiments/<int:experiment_id>/report.pdf")
def report_pdf(experiment_id):
    _enabled(); experiment = _experiment(experiment_id)
    if not experiment.runs: abort(404)
    root = Path(current_app.config["RESEARCH_DATA_FOLDER"]); directory = safe_artifact_directory(root, experiment.runs[-1].artifact_directory)
    path = directory / "research_evaluation_report.pdf"; research_report_pdf(experiment, path)
    response = make_response(path.read_bytes()); response.headers["Content-Type"] = "application/pdf"; response.headers["Content-Disposition"] = f'attachment; filename="{experiment.experiment_reference}-research-report.pdf"'
    return response

