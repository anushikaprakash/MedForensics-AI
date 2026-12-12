from flask import Blueprint, abort, current_app, flash, g, redirect, render_template, request, url_for
from flask_login import current_user
from sqlalchemy import or_
from sqlalchemy.orm import joinedload

from app.evidence.forms import EvidenceActionForm
from app.extensions import db
from app.models import EVENT_CATEGORIES, EVENT_SEVERITIES, Case, Evidence, MFAIAnalysisRun, NormalizedEvent, ParsingRun, utc_now
from app.services.parsing_service import ParsingServiceError, parse_evidence
from app.mfai.forms import MFAIAnalysisForm, MFAIBatchForm, MFAIReviewForm
from app.mfai.services import analyze_event as analyze_mfai_event, is_enabled as mfai_is_enabled, availability


events = Blueprint("events", __name__)


def run_mfai_safely(event, **options):
    """Explain rejected inputs without exposing evidence, paths or engine internals."""
    if str(current_app.config.get('MFAI_MODEL_VERSION', 'v3')).lower() != 'v3':
        # The legacy orchestrator already returns a structured safe-failure card.
        return analyze_mfai_event(event, include_scores=True, **options)
    if event.event_timestamp is None:
        flash('This event has no resolved timestamp. Inspect its source and parsing warnings before MFAI analysis.', 'error')
        return None
    if not availability()['available']:
        flash('MFAI is disabled or its release could not be verified. Open Local MFAI Status; no prediction was created.', 'error')
        return None
    try:
        return analyze_mfai_event(event, include_scores=True, **options)
    except (ValueError, OSError, KeyError, TypeError):
        db.session.rollback()
        flash('MFAI could not safely analyze this input. Inspect the event and model status. No confirmed finding was created.', 'error')
        return None


def get_or_404(model, record_id, label):
    item = db.session.get(model, record_id)
    if item is None:
        flash(f"The requested {label} could not be found.", "error"); abort(404)
    return item


@events.post("/evidence/<int:evidence_id>/parse")
def parse(evidence_id):
    from app.parsers import PARSERS
    evidence = get_or_404(Evidence, evidence_id, "evidence")
    form = EvidenceActionForm()
    if not form.validate_on_submit():
        flash("The parsing request could not be validated.", "error")
        return redirect(url_for("evidence.detail", evidence_id=evidence.id))
    if evidence.file_extension.lower() not in PARSERS:
        flash('This format is not a supported log input. Choose a compatible forensic tool on Evidence Detail instead.', 'error')
        return redirect(url_for('evidence.detail', evidence_id=evidence.id))
    try: run = parse_evidence(evidence)
    except ParsingServiceError as error: flash(str(error), "error")
    else: flash(f"Parsing completed: {run.parsed_records} event(s) extracted.", "success")
    return redirect(url_for("events.evidence_events", evidence_id=evidence.id))


def event_query(case_id=None, evidence_id=None):
    statement = db.select(NormalizedEvent)
    if case_id is not None: statement = statement.where(NormalizedEvent.case_id == case_id)
    if evidence_id is not None: statement = statement.where(NormalizedEvent.evidence_id == evidence_id)
    search = request.args.get("search", "").strip()[:255]
    severity = request.args.get("severity", "").strip(); category = request.args.get("category", "").strip()
    source = request.args.get("source", "").strip()[:150]; evidence_filter = request.args.get("evidence", "").strip()
    sort = request.args.get("sort", "desc")
    if search:
        p = f"%{search.replace('%', '\\%').replace('_', '\\_')}%"
        statement = statement.where(or_(NormalizedEvent.event_number.ilike(p, escape="\\"), NormalizedEvent.username.ilike(p, escape="\\"), NormalizedEvent.ip_address.ilike(p, escape="\\"), NormalizedEvent.device_id.ilike(p, escape="\\"), NormalizedEvent.hostname.ilike(p, escape="\\"), NormalizedEvent.description.ilike(p, escape="\\")))
    if severity in EVENT_SEVERITIES: statement = statement.where(NormalizedEvent.severity == severity)
    elif severity: severity = ""
    if category in EVENT_CATEGORIES: statement = statement.where(NormalizedEvent.event_category == category)
    elif category: category = ""
    if source: statement = statement.where(NormalizedEvent.source_system == source)
    if evidence_filter.isdigit(): statement = statement.where(NormalizedEvent.evidence_id == int(evidence_filter))
    order = NormalizedEvent.event_timestamp.asc() if sort == "asc" else NormalizedEvent.event_timestamp.desc()
    statement = statement.order_by(order, NormalizedEvent.id.asc() if sort == "asc" else NormalizedEvent.id.desc())
    return statement, dict(search=search, selected_severity=severity, selected_category=category, selected_source=source, selected_evidence=evidence_filter, sort=sort)


def render_event_list(case, evidence=None):
    statement, filters = event_query(case.id, evidence.id if evidence else None)
    page = db.paginate(
        statement, page=request.args.get("page", 1, type=int),
        per_page=50, max_per_page=50, error_out=False,
    )
    sources = db.session.scalars(db.select(NormalizedEvent.source_system).where(NormalizedEvent.case_id == case.id).distinct().order_by(NormalizedEvent.source_system)).all()
    evidence_items = db.session.scalars(db.select(Evidence).where(Evidence.case_id == case.id).order_by(Evidence.evidence_number)).all()
    def page_url(number: int) -> str:
        values = request.args.to_dict(); values["page"] = number
        endpoint = "events.evidence_events" if evidence else "events.case_events"
        route_values = {"evidence_id": evidence.id} if evidence else {"case_id": case.id}
        return url_for(endpoint, **route_values, **values)
    return render_template("events/list.html", case=case, evidence=evidence, events=page.items, page=page, page_url=page_url, severities=EVENT_SEVERITIES, categories=EVENT_CATEGORIES, sources=[s for s in sources if s], evidence_items=evidence_items, **filters)


@events.get("/evidence/<int:evidence_id>/events")
def evidence_events(evidence_id):
    evidence = get_or_404(Evidence, evidence_id, "evidence")
    return render_event_list(evidence.case, evidence)


@events.get("/cases/<int:case_id>/events")
def case_events(case_id):
    return render_event_list(get_or_404(Case, case_id, "case"))


@events.get("/events/<int:event_id>")
def detail(event_id):
    return render_template(
        "events/detail.html",
        event=get_or_404(NormalizedEvent, event_id, "event"),
        mfai_enabled=mfai_is_enabled(),
        mfai_form=MFAIAnalysisForm(),
        mfai_result=None,
    )


@events.post("/events/<int:event_id>/mfai/analyze")
def mfai_analyze(event_id):
    g.audit_outcome = 'Rejected'
    event = get_or_404(NormalizedEvent, event_id, "event")
    form = MFAIAnalysisForm()
    if not mfai_is_enabled():
        abort(404)
    if not form.validate_on_submit():
        flash("The MFAI-Core analysis request could not be validated.", "error")
        return redirect(url_for("events.detail", event_id=event.id))
    result = run_mfai_safely(event)
    g.audit_outcome = 'Success' if result and result['mfai']['integrity_status'] == 'VERIFIED' else 'Failed'
    return render_template(
        "events/detail.html", event=event, mfai_enabled=True, mfai_form=form, mfai_result=result
    )


@events.route('/cases/<int:case_id>/mfai', methods=['GET', 'POST'])
def mfai_insights(case_id):
    case = get_or_404(Case, case_id, 'case')
    form = MFAIAnalysisForm()
    selected_event = None
    result = None
    if request.method == 'POST':
        g.audit_outcome = 'Rejected'
        if not form.validate_on_submit():
            abort(400)
        event_id = request.form.get('event_id', type=int)
        selected_event = db.session.scalar(db.select(NormalizedEvent).where(
            NormalizedEvent.id == event_id, NormalizedEvent.case_id == case.id))
        if selected_event is None:
            abort(404)
        if mfai_is_enabled():
            result = run_mfai_safely(selected_event)
            g.audit_outcome = 'Success' if result and result['mfai']['integrity_status'] == 'VERIFIED' else 'Failed'
        else:
            flash('MFAI is disabled. No inference was executed.', 'error')
    page = db.paginate(db.select(NormalizedEvent).options(joinedload(NormalizedEvent.evidence))
        .where(NormalizedEvent.case_id == case.id).order_by(NormalizedEvent.id.desc()),
        page=request.args.get('page', 1, type=int), per_page=25, max_per_page=25, error_out=False)
    runs = db.session.scalars(db.select(MFAIAnalysisRun).where(MFAIAnalysisRun.case_id == case.id)
        .order_by(MFAIAnalysisRun.created_at.desc(), MFAIAnalysisRun.id.desc()).limit(50)).all()
    return render_template('mfai/insights.html', case=case, page=page, form=form,
        batch_form=MFAIBatchForm(), review_form=MFAIReviewForm(), runs=runs,
        state=availability(), selected_event=selected_event, mfai_result=result)


@events.post('/cases/<int:case_id>/mfai/batch')
def mfai_batch(case_id):
    case = get_or_404(Case, case_id, 'case'); form = MFAIBatchForm(); g.audit_outcome = 'Rejected'
    if not mfai_is_enabled(): abort(404)
    if not form.validate_on_submit(): abort(400)
    limit = max(1, min(int(current_app.config.get('MFAI_MAX_BATCH_EVENTS', 25)), 50))
    if not availability()['available']:
        flash('MFAI is unavailable; no batch inference was executed. Open Local MFAI Status.', 'error')
        return redirect(url_for('events.mfai_insights', case_id=case.id))
    items = db.session.scalars(db.select(NormalizedEvent).where(NormalizedEvent.case_id == case.id, NormalizedEvent.event_timestamp.is_not(None))
        .order_by(NormalizedEvent.event_timestamp.desc(), NormalizedEvent.id.desc()).limit(limit)).all()
    completed = 0
    for item in reversed(items):
        if run_mfai_safely(item): completed += 1
    g.audit_outcome = 'Success' if completed == len(items) else 'Failed'
    flash(f'MFAI analyzed or reused {completed} of {len(items)} selected event result(s). Events without resolved timestamps are excluded.', 'success' if completed == len(items) else 'error')
    return redirect(url_for('events.mfai_insights', case_id=case.id))


@events.post('/mfai/runs/<int:mfai_run_id>/review')
def mfai_review(mfai_run_id):
    run = get_or_404(MFAIAnalysisRun, mfai_run_id, 'MFAI analysis run'); form = MFAIReviewForm(); g.audit_outcome = 'Rejected'
    if not form.validate_on_submit(): abort(400)
    run.review_state = form.review_state.data; run.review_note = (form.review_note.data or '').strip() or None
    run.reviewed_by_user_id = current_user.id; run.reviewer_snapshot = current_user.username; run.reviewed_at = utc_now()
    db.session.commit()
    from app.security.audit import record_event
    record_event('MFAI v3 analysis reviewed', 'MFAI Analysis', 'Success', case_id=run.case_id,
                 target_type='MFAI Analysis Run', target_id=run.id, target_reference=run.run_reference,
                 details={'review_state': run.review_state, 'event': run.normalized_event.event_number})
    g.audit_outcome = 'Success'; flash('Investigator review saved.', 'success')
    return redirect(url_for('events.mfai_insights', case_id=run.case_id))


@events.post('/mfai/runs/<int:mfai_run_id>/reanalyze')
def mfai_reanalyze(mfai_run_id):
    prior = get_or_404(MFAIAnalysisRun, mfai_run_id, 'MFAI analysis run'); form = MFAIAnalysisForm(); g.audit_outcome = 'Rejected'
    if not form.validate_on_submit(): abort(400)
    result = run_mfai_safely(prior.normalized_event, force_reanalysis=True)
    if result:
        g.audit_outcome = 'Success'; flash('Explicit reanalysis completed with lineage to the prior run.', 'success')
    return redirect(url_for('events.mfai_insights', case_id=prior.case_id))


@events.get('/mfai/runs/<int:mfai_run_id>')
def mfai_result(mfai_run_id):
    from app.mfai.services import _v3_view, v3_input_features
    import json
    run = get_or_404(MFAIAnalysisRun, mfai_run_id, 'MFAI analysis run')
    return render_template('mfai/detail.html', run=run, case=run.case,
        selected_event=run.normalized_event, mfai_result=_v3_view(run),
        explanation=json.loads(run.explanation_json), input_features=v3_input_features(run),
        form=MFAIAnalysisForm(), review_form=MFAIReviewForm())


@events.get('/cases/<int:case_id>/mfai/status')
def mfai_status(case_id):
    return render_template('mfai/status.html', case=get_or_404(Case, case_id, 'case'), state=availability())


@events.get("/evidence/<int:evidence_id>/parsing-runs")
def parsing_runs(evidence_id):
    evidence = get_or_404(Evidence, evidence_id, "evidence")
    runs = db.session.scalars(db.select(ParsingRun).where(ParsingRun.evidence_id == evidence.id).order_by(ParsingRun.started_at.desc(), ParsingRun.id.desc())).all()
    return render_template("events/parsing_runs.html", evidence=evidence, runs=runs)
