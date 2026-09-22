from datetime import timezone
from app.extensions import db
from app.models import Evidence, ForensicFinding, NormalizedEvent, TimelineEntry
from .extraction import parse_claim_time
from .scoring import time_score

def records_for_case(case_id):
    return {
      "Evidence": db.session.scalars(db.select(Evidence).where(Evidence.case_id==case_id)).all(),
      "Normalized Event": db.session.scalars(db.select(NormalizedEvent).where(NormalizedEvent.case_id==case_id)).all(),
      "Timeline Entry": db.session.scalars(db.select(TimelineEntry).where(TimelineEntry.case_id==case_id)).all(),
      "Forensic Finding": db.session.scalars(db.select(ForensicFinding).where(ForensicFinding.case_id==case_id)).all(),
    }

def record_case_id(reference_type,obj): return obj.case_id
def record_label(reference_type,obj):
    return {"Evidence":obj.evidence_number if reference_type=="Evidence" else None,
            "Normalized Event":obj.event_number if reference_type=="Normalized Event" else None,
            "Timeline Entry":f"TE-{obj.id}" if reference_type=="Timeline Entry" else None,
            "Forensic Finding":obj.finding_number if reference_type=="Forensic Finding" else None}[reference_type]

def get_record(reference_type,reference_id):
    model={"Evidence":Evidence,"Normalized Event":NormalizedEvent,"Timeline Entry":TimelineEntry,"Forensic Finding":ForensicFinding}.get(reference_type)
    return db.session.get(model,int(reference_id)) if model else None

def _event_text(event):
    return " ".join(str(x or "") for x in (event.event_number,event.event_action,event.event_category,event.username,event.ip_address,event.device_id,event.hostname,event.source_system,event.description,event.evidence.evidence_number)).lower()

def match_event(event,elements):
    text=_event_text(event); matched=[]; conflicts=[]; temporal=0.0
    explicit_ref=any(e.element_type=="Event Number" and e.normalized_value==event.event_number.lower() for e in elements)
    for e in elements:
        value=e.normalized_value
        if e.element_type=="Timestamp":
            wanted=parse_claim_time(e.element_value)
            if wanted and event.event_timestamp:
                actual=event.event_timestamp
                if wanted.tzinfo and actual.tzinfo is None:wanted=wanted.replace(tzinfo=None)
                if not wanted.tzinfo and actual.tzinfo:actual=actual.replace(tzinfo=None)
                if wanted.year==1900: seconds=abs((actual.hour*3600+actual.minute*60+actual.second)-(wanted.hour*3600+wanted.minute*60+wanted.second))
                else: seconds=(actual-wanted).total_seconds()
                temporal=time_score(seconds); (matched if temporal>0 else conflicts).append(e)
        elif value in text:matched.append(e)
        elif explicit_ref and e.element_type in ("Username","IP Address","Hostname","Device ID","Event Action"):conflicts.append(e)
    required=[e for e in elements if e.is_required]
    ratio=len({e.id for e in matched if e.is_required})/len(required) if required else 0
    opposite=("successful" in " ".join(e.normalized_value for e in elements) and any(x in text for x in ("failed","denied"))) or ("failed" in " ".join(e.normalized_value for e in elements) and "success" in text)
    if opposite: conflicts.extend([e for e in elements if e.element_type=="Event Action"])
    return {"matched":matched,"conflicts":conflicts,"ratio":ratio,"temporal":temporal,"opposite":opposite,"explicit_ref":explicit_ref}

def find_matches(claim):
    records=records_for_case(claim.case_id); links=[]; supported=set(); contradicted=set(); warnings=[]; sources=set(); best_temporal=0; exact=False; action=False; parser=[]
    for event in records["Normalized Event"]:
        result=match_event(event,claim.elements); best_temporal=max(best_temporal,result["temporal"])
        if result["conflicts"] and (result["explicit_ref"] or result["opposite"]):
            relationship="Contradictory Evidence";score=max(.6,result["ratio"]);contradicted.update(e.id for e in result["conflicts"])
        elif result["ratio"]>=.75:
            relationship="Direct Support";score=result["ratio"];supported.update(e.id for e in result["matched"])
        elif result["ratio"]>0:
            relationship="Partial Support";score=result["ratio"];supported.update(e.id for e in result["matched"])
        else:continue
        if event.evidence.integrity_status in ("Mismatch","Missing"):
            warnings.append(f"{event.evidence.evidence_number} has integrity status {event.evidence.integrity_status}; it was not used as direct support.")
            if relationship=="Direct Support":relationship="Context"
        else:sources.add(event.evidence_id)
        exact=exact or any(e.element_type in ("Event Number","Evidence Number","Username","IP Address","Hostname","Device ID","Finding Number") for e in result["matched"])
        action=action or any(e.element_type=="Event Action" for e in result["matched"]);parser.append(event.confidence)
        links.append(("Normalized Event",event.id,event.event_number,relationship,score,f"Matched {len(result['matched'])} extracted element(s); {len(result['conflicts'])} direct conflict(s)."))
    low=claim.normalized_claim_text
    for finding in records["Forensic Finding"]:
        if finding.finding_number.lower() in low or finding.rule_name.lower() in low or finding.category.lower() in low:
            links.append(("Forensic Finding",finding.id,finding.finding_number,"Context",.4,"The finding is relevant context; its rule output is not independent proof."))
    for evidence in records["Evidence"]:
        if evidence.evidence_number.lower() in low or evidence.original_filename.lower() in low:
            rel="Context" if evidence.integrity_status in ("Mismatch","Missing") else "Partial Support"
            links.append(("Evidence",evidence.id,evidence.evidence_number,rel,.5,"The claim explicitly references this evidence record."))
            if rel!="Context":sources.add(evidence.id)
    return {"records":records,"links":links,"supported":supported,"contradicted":contradicted,"sources":sources,"temporal":best_temporal,"exact":exact,"action":action,"integrity":1.0 if sources else 0.0,"parser":sum(parser)/len(parser) if parser else 0.0,"warnings":warnings}
