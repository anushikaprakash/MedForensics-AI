from app.extensions import db
from app.models import Evidence,ForensicFinding,NormalizedEvent
def validate(case_id,labels,context):
 allowed={e["evidence_number"] for e in context["evidence"]}|{e["event_number"] for e in context["events"]}|{f["finding_number"] for f in context["findings"]}|{f"TE-{e['entry_id']}" for e in context["timeline"]}
 if any(label not in allowed for label in labels):return False,[]
 links=[]
 for label in labels:
  if label.startswith("EV-"):obj=db.session.scalar(db.select(Evidence).where(Evidence.evidence_number==label));typ="Evidence"
  elif label.startswith("EN-"):obj=db.session.scalar(db.select(NormalizedEvent).where(NormalizedEvent.event_number==label));typ="Normalized Event"
  elif label.startswith("FD-"):obj=db.session.scalar(db.select(ForensicFinding).where(ForensicFinding.finding_number==label));typ="Forensic Finding"
  else:obj=None;typ="Timeline Entry"
  if obj and obj.case_id!=case_id:return False,[]
  links.append((typ,obj.id if obj else int(label.split('-')[1]),label))
 return True,links
