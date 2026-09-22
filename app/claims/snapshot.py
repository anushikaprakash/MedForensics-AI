import hashlib,json
from app.extensions import db
from app.models import Evidence, ForensicFinding, NormalizedEvent, TimelineEntry, VerificationRecordLink, VerificationRun

def build_snapshot(claim):
    events=db.session.scalars(db.select(NormalizedEvent).where(NormalizedEvent.case_id==claim.case_id).order_by(NormalizedEvent.id)).all()
    evidence=db.session.scalars(db.select(Evidence).where(Evidence.case_id==claim.case_id).order_by(Evidence.id)).all()
    entries=db.session.scalars(db.select(TimelineEntry).where(TimelineEntry.case_id==claim.case_id).order_by(TimelineEntry.id)).all()
    findings=db.session.scalars(db.select(ForensicFinding).where(ForensicFinding.case_id==claim.case_id).order_by(ForensicFinding.id)).all()
    latest=db.session.scalar(db.select(VerificationRun).where(VerificationRun.claim_id==claim.id).order_by(VerificationRun.id.desc()))
    manual=[(x.reference_type,x.reference_id,x.relationship) for x in latest.record_links if x.manually_added] if latest else []
    return {"claim":claim.claim_text,"elements":[(e.element_type,e.normalized_value,e.is_required) for e in claim.elements],"evidence":[(e.id,e.evidence_number,e.integrity_status,e.sha256_hash) for e in evidence],"events":[(e.id,e.event_number,str(e.event_timestamp),e.username,e.ip_address,e.device_id,e.hostname,e.event_action,e.event_category,e.confidence,e.evidence_id) for e in events],"timeline":[(e.id,e.normalized_event_id,str(e.displayed_timestamp),e.timestamp_status) for e in entries],"findings":[(f.id,f.finding_number,f.rule_id,f.status,f.updated_at.isoformat()) for f in findings],"manual":manual}

def snapshot_hash(context):return hashlib.sha256(json.dumps(context,sort_keys=True,separators=(",",":"),default=str).encode()).hexdigest()
def current_hash(claim):return snapshot_hash(build_snapshot(claim))
def is_stale(run):return current_hash(run.claim)!=run.source_snapshot_hash
