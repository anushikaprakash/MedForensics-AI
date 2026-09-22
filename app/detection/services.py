import hashlib,json
from datetime import datetime,timezone
from sqlalchemy import text
from app.extensions import db
from app.models import DetectionRun,FindingEventLink,ForensicFinding,NormalizedEvent
from .engine import execute
from .registry import enabled_rules
class DetectionServiceError(RuntimeError):pass
def _number(table,year): return db.session.execute(text(f"INSERT INTO {table} (year,last_number) VALUES (:year,1) ON CONFLICT(year) DO UPDATE SET last_number=last_number+1 RETURNING last_number"),{"year":year}).scalar_one()
def generate_run_reference(now=None):
    year=(now or datetime.now(timezone.utc)).year; return f"DR-{year}-{_number('detection_run_sequences',year):04d}"
def generate_finding_number(now=None):
    year=(now or datetime.now(timezone.utc)).year; return f"FD-{year}-{_number('finding_number_sequences',year):06d}"
def latest_successful_run(case_id): return db.session.scalar(db.select(DetectionRun).where(DetectionRun.case_id==case_id,DetectionRun.status.in_(("Completed","Completed With Warnings"))).order_by(DetectionRun.completed_at.desc(),DetectionRun.id.desc()))
def run_detection(case):
    events=db.session.scalars(db.select(NormalizedEvent).where(NormalizedEvent.case_id==case.id).order_by(NormalizedEvent.event_timestamp,NormalizedEvent.id)).all()
    if not events: raise DetectionServiceError("Parse this case's evidence before running detection.")
    run=DetectionRun(run_reference=generate_run_reference(),case_id=case.id,total_rules=len(enabled_rules()),events_analyzed=len(events)); db.session.add(run); db.session.commit()
    try:
        results,warnings=execute(events); seen=set(); triggered=set(); count=0
        for rule,result,support in results:
            conditions=json.dumps(result.trigger_conditions,sort_keys=True)
            fingerprint=hashlib.sha256(f"{rule.rule_id}|{sorted(e.id for e in support)}|{conditions}".encode()).hexdigest()
            if fingerprint in seen: continue
            seen.add(fingerprint); triggered.add(rule.rule_id)
            times=[e.event_timestamp for e in support if e.event_timestamp]
            finding=ForensicFinding(finding_number=generate_finding_number(),detection_run_id=run.id,case_id=case.id,fingerprint=fingerprint,rule_id=rule.rule_id,rule_name=rule.name,rule_version=rule.version,title=result.title,category=rule.category,severity=result.severity,confidence=result.confidence,confidence_basis=result.confidence_basis,summary=result.summary,explanation=result.explanation,trigger_conditions=conditions,observed_values=json.dumps(result.observed_values,sort_keys=True),recommended_action=result.recommended_action,first_event_time=min(times) if times else None,last_event_time=max(times) if times else None,event_count=len(support)); db.session.add(finding); db.session.flush()
            for i,event in enumerate(support): db.session.add(FindingEventLink(finding_id=finding.id,normalized_event_id=event.id,relationship="Trigger Event" if i==0 else "Supporting Event",contribution=f"Event {event.event_number} directly met {rule.rule_id} conditions."))
            count+=1
        db.session.query(DetectionRun).filter(DetectionRun.case_id==case.id,DetectionRun.id!=run.id).update({DetectionRun.is_current:False})
        run.rules_triggered=len(triggered); run.findings_created=count; run.warning_count=len(warnings); run.warning_summary="\n".join(warnings) or None; run.status="Completed With Warnings" if warnings else "Completed"; run.completed_at=datetime.now(timezone.utc); run.is_current=True; db.session.commit(); return run
    except Exception as error:
        db.session.rollback(); failed=db.session.get(DetectionRun,run.id); failed.status="Failed"; failed.completed_at=datetime.now(timezone.utc); failed.error_count=1; failed.error_summary="Detection could not be completed safely."; db.session.commit(); raise DetectionServiceError("Detection failed; previous findings were preserved.") from error
