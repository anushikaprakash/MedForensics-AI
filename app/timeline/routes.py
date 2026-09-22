from flask import abort, flash, make_response, redirect, render_template, request, url_for
from sqlalchemy import or_

from app.extensions import db
from app.models import (EVENT_CATEGORIES, EVENT_SEVERITIES, TIMELINE_IMPORTANCE,
                        TIMESTAMP_STATUSES, Case, Evidence, NormalizedEvent,
                        TimelineEntry, TimelineRun)

from . import timeline
from .exporters import timeline_csv
from .services import TimelineServiceError, build_timeline, latest_successful_run
from .validators import ImportanceForm, NoteForm, TimelineActionForm


def get_or_404(model, record_id, label):
    item = db.session.get(model, record_id)
    if item is None:
        flash(f"The requested {label} could not be found.", "error")
        abort(404)
    return item


def filtered_entries(run):
    statement = (db.select(TimelineEntry).join(NormalizedEvent)
                 .where(TimelineEntry.timeline_run_id == run.id))
    search = request.args.get("search", "").strip()[:255]
    severity = request.args.get("severity", "").strip()
    category = request.args.get("category", "").strip()
    source = request.args.get("source", "").strip()[:150]
    evidence_id = request.args.get("evidence", "").strip()
    importance = request.args.get("importance", "").strip()
    timestamp_status = request.args.get("timestamp_status", "").strip()
    bookmarked = request.args.get("bookmarked", "") == "1"
    sort = request.args.get("sort", "asc")
    if search:
        escaped = search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        pattern = f"%{escaped}%"
        statement = statement.join(Evidence, NormalizedEvent.evidence_id == Evidence.id).where(or_(
            NormalizedEvent.event_number.ilike(pattern, escape="\\"),
            NormalizedEvent.username.ilike(pattern, escape="\\"),
            NormalizedEvent.ip_address.ilike(pattern, escape="\\"),
            NormalizedEvent.device_id.ilike(pattern, escape="\\"),
            NormalizedEvent.description.ilike(pattern, escape="\\"),
            Evidence.evidence_number.ilike(pattern, escape="\\"),
        ))
    if severity in EVENT_SEVERITIES: statement = statement.where(NormalizedEvent.severity == severity)
    else: severity = ""
    if category in EVENT_CATEGORIES: statement = statement.where(NormalizedEvent.event_category == category)
    else: category = ""
    if source: statement = statement.where(NormalizedEvent.source_system == source)
    if evidence_id.isdigit(): statement = statement.where(NormalizedEvent.evidence_id == int(evidence_id))
    else: evidence_id = ""
    if importance in TIMELINE_IMPORTANCE: statement = statement.where(TimelineEntry.importance == importance)
    else: importance = ""
    if timestamp_status in TIMESTAMP_STATUSES: statement = statement.where(TimelineEntry.timestamp_status == timestamp_status)
    else: timestamp_status = ""
    if bookmarked: statement = statement.where(TimelineEntry.is_bookmarked.is_(True))
    direction = TimelineEntry.displayed_timestamp.desc() if sort == "desc" else TimelineEntry.displayed_timestamp.asc()
    statement = statement.order_by(TimelineEntry.displayed_timestamp.is_(None), direction,
                                   TimelineEntry.sequence_number.desc() if sort == "desc" else TimelineEntry.sequence_number.asc())
    values = dict(search=search, selected_severity=severity, selected_category=category,
                  selected_source=source, selected_evidence=evidence_id,
                  selected_importance=importance, selected_timestamp_status=timestamp_status,
                  bookmarked_only=bookmarked, sort=sort if sort in ("asc", "desc") else "asc")
    return db.session.scalars(statement).all(), values


def render_run(run, historical=False):
    entries, filters = filtered_entries(run)
    chronological = [entry for entry in entries if entry.timestamp_status != "Missing"]
    unresolved = [entry for entry in entries if entry.timestamp_status == "Missing"]
    sources = db.session.scalars(db.select(NormalizedEvent.source_system).where(
        NormalizedEvent.case_id == run.case_id).distinct().order_by(NormalizedEvent.source_system)).all()
    evidence_items = db.session.scalars(db.select(Evidence).where(
        Evidence.case_id == run.case_id).order_by(Evidence.evidence_number)).all()
    return render_template("timeline/detail.html", case=run.case, run=run,
                           chronological=chronological, unresolved=unresolved,
                           historical=historical, severities=EVENT_SEVERITIES,
                           categories=EVENT_CATEGORIES, importance_values=TIMELINE_IMPORTANCE,
                           timestamp_statuses=TIMESTAMP_STATUSES, sources=[s for s in sources if s],
                           evidence_items=evidence_items, build_form=TimelineActionForm(), **filters)


@timeline.get("/cases/<int:case_id>/timeline")
def detail(case_id):
    case = get_or_404(Case, case_id, "case")
    run = latest_successful_run(case.id)
    if run is None:
        return render_template("timeline/detail.html", case=case, run=None,
                               chronological=[], unresolved=[], build_form=TimelineActionForm())
    return render_run(run)


@timeline.post("/cases/<int:case_id>/timeline/build")
def build(case_id):
    case = get_or_404(Case, case_id, "case")
    form = TimelineActionForm()
    if not form.validate_on_submit():
        flash("The timeline request could not be validated.", "error")
    else:
        try: run = build_timeline(case)
        except TimelineServiceError as error: flash(str(error), "error")
        else: flash(f"Timeline {run.run_reference} was reconstructed successfully.", "success")
    return redirect(url_for("timeline.detail", case_id=case.id))


@timeline.get("/cases/<int:case_id>/timeline/runs")
def runs(case_id):
    case = get_or_404(Case, case_id, "case")
    items = db.session.scalars(db.select(TimelineRun).where(
        TimelineRun.case_id == case.id).order_by(TimelineRun.started_at.desc(), TimelineRun.id.desc())).all()
    return render_template("timeline/runs.html", case=case, runs=items)


@timeline.get("/timeline/runs/<int:run_id>")
def historical_run(run_id):
    return render_run(get_or_404(TimelineRun, run_id, "timeline run"), historical=True)


@timeline.get("/timeline/entries/<int:entry_id>")
def entry_detail(entry_id):
    entry = get_or_404(TimelineEntry, entry_id, "timeline entry")
    return render_template("timeline/entry_detail.html", entry=entry,
                           bookmark_form=TimelineActionForm(), importance_form=ImportanceForm(importance=entry.importance),
                           note_form=NoteForm(note=entry.investigator_note or ""))


@timeline.post("/timeline/entries/<int:entry_id>/bookmark")
def bookmark(entry_id):
    entry = get_or_404(TimelineEntry, entry_id, "timeline entry")
    if TimelineActionForm().validate_on_submit():
        entry.is_bookmarked = not entry.is_bookmarked; db.session.commit()
        flash("Timeline bookmark updated.", "success")
    else: flash("The bookmark request was invalid.", "error")
    return redirect(url_for("timeline.entry_detail", entry_id=entry.id))


@timeline.post("/timeline/entries/<int:entry_id>/importance")
def importance(entry_id):
    entry = get_or_404(TimelineEntry, entry_id, "timeline entry")
    form = ImportanceForm()
    if form.validate_on_submit():
        entry.importance = form.importance.data; db.session.commit(); flash("Investigator importance updated.", "success")
    else: flash("Select a valid investigator importance.", "error")
    return redirect(url_for("timeline.entry_detail", entry_id=entry.id))


@timeline.post("/timeline/entries/<int:entry_id>/note")
def note(entry_id):
    entry = get_or_404(TimelineEntry, entry_id, "timeline entry")
    form = NoteForm()
    if form.validate_on_submit():
        entry.investigator_note = " ".join((form.note.data or "").split()) or None
        db.session.commit(); flash("Investigator note updated.", "success")
    else: flash("Investigator notes must be 2,000 characters or fewer.", "error")
    return redirect(url_for("timeline.entry_detail", entry_id=entry.id))


@timeline.get("/cases/<int:case_id>/timeline/export.csv")
def export(case_id):
    case = get_or_404(Case, case_id, "case")
    run = latest_successful_run(case.id)
    if run is None: abort(404)
    response = make_response(timeline_csv(run))
    response.headers["Content-Type"] = "text/csv; charset=utf-8"
    response.headers["Content-Disposition"] = f'attachment; filename="{case.case_number}_timeline.csv"'
    return response
