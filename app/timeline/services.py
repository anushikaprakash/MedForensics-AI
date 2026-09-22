"""Transactional orchestration for timeline reconstruction."""

from datetime import datetime, timezone

from sqlalchemy import text

from app.extensions import db
from app.models import NormalizedEvent, TimelineEntry, TimelineRun

from .grouping import group_for, related_reason
from .reconstruction import event_label, ordered_events, timestamp_status


class TimelineServiceError(RuntimeError):
    pass


def generate_run_reference():
    year = datetime.now(timezone.utc).year
    value = db.session.execute(
        text("INSERT INTO timeline_run_sequences (year, last_number) VALUES (:year, 1) "
             "ON CONFLICT(year) DO UPDATE SET last_number = last_number + 1 RETURNING last_number"),
        {"year": year},
    ).scalar_one()
    return f"TL-{year}-{value:04d}"


def latest_successful_run(case_id):
    return db.session.scalar(
        db.select(TimelineRun).where(
            TimelineRun.case_id == case_id,
            TimelineRun.status.in_(("Completed", "Completed With Warnings")),
        ).order_by(TimelineRun.completed_at.desc(), TimelineRun.id.desc())
    )


def build_timeline(case):
    events = db.session.scalars(
        db.select(NormalizedEvent).where(NormalizedEvent.case_id == case.id)
    ).all()
    if not events:
        raise TimelineServiceError("Parse this case's evidence before building a timeline.")

    previous = latest_successful_run(case.id)
    prior_annotations = {}
    if previous:
        prior_annotations = {
            entry.normalized_event_id: (entry.importance, entry.investigator_note, entry.is_bookmarked)
            for entry in previous.entries
        }

    run = TimelineRun(case_id=case.id, run_reference=generate_run_reference())
    db.session.add(run)
    db.session.commit()
    try:
        ordered = ordered_events(events)
        warnings = []
        seen = []
        for sequence, event in enumerate(ordered, 1):
            status = timestamp_status(event)
            if status != "Confirmed":
                warnings.append(f"{event.event_number}: {status} timestamp")
            importance, note, bookmarked = prior_annotations.get(event.id, ("Normal", None, False))
            entry = TimelineEntry(
                timeline_run_id=run.id, case_id=case.id, normalized_event_id=event.id,
                sequence_number=sequence, displayed_timestamp=event.event_timestamp,
                timestamp_status=status, event_group=group_for(event), event_label=event_label(event),
                related_event_reason=related_reason(event, seen), importance=importance,
                investigator_note=note, is_bookmarked=bookmarked,
            )
            db.session.add(entry)
            seen.append(event)
        timestamped = sum(event.event_timestamp is not None for event in ordered)
        db.session.query(TimelineRun).filter(
            TimelineRun.case_id == case.id, TimelineRun.id != run.id
        ).update({TimelineRun.is_current: False})
        run.total_events = len(ordered)
        run.timestamped_events = timestamped
        run.untimestamped_events = len(ordered) - timestamped
        run.grouped_events = sum(group_for(event) != "Other" for event in ordered)
        run.warning_count = len(warnings)
        run.warning_summary = "\n".join(warnings)[:4000] or None
        run.status = "Completed With Warnings" if warnings else "Completed"
        run.completed_at = datetime.now(timezone.utc)
        run.is_current = True
        db.session.commit()
        return run
    except Exception as error:
        db.session.rollback()
        failed = db.session.get(TimelineRun, run.id)
        failed.status = "Failed"
        failed.completed_at = datetime.now(timezone.utc)
        failed.error_count = 1
        failed.error_summary = "Timeline reconstruction could not be completed safely."
        db.session.commit()
        raise TimelineServiceError("Timeline reconstruction failed; the previous timeline was preserved.") from error
