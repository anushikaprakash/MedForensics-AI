import json
from datetime import datetime,timezone
from sqlalchemy import text
from app.extensions import db
from app.models import Claim,ClaimElement,InvestigatorVerificationReview,VerificationRecordLink,VerificationRun
from .constants import ENGINE_VERSION
from .engine import verify
from .extraction import extract_elements
from .matching import get_record,record_case_id,record_label
from .snapshot import build_snapshot,snapshot_hash
from .validators import normalize_text,validate_claim_text

class ClaimServiceError(RuntimeError):pass

def _reference(table,prefix,now=None):
    year=(now or datetime.now(timezone.utc)).year
    try:value=db.session.execute(text(f"INSERT INTO {table}(year,last_number) VALUES(:year,1) ON CONFLICT(year) DO UPDATE SET last_number=last_number+1 RETURNING last_number"),{"year":year}).scalar_one()
    except Exception as error:raise ClaimServiceError("A unique reference number could not be generated.") from error
    return f"{prefix}-{year}-{value:04d}"
def generate_claim_number(now=None):return _reference("claim_number_sequences","CL",now)
def generate_run_reference(now=None):return _reference("verification_run_sequences","VR",now)

def replace_elements(claim):
    claim.elements.clear();db.session.flush()
    for item in extract_elements(claim.claim_text,claim.case):db.session.add(ClaimElement(claim=claim,**item))

def create_claim(case,claim_text,claim_type="General",submitted_by="Local Investigator",claim_source=None,status="Ready for Verification"):
    ok,value=validate_claim_text(claim_text)
    if not ok:raise ClaimServiceError(value)
    claim=Claim(claim_number=generate_claim_number(),case_id=case.id,claim_text=value,normalized_claim_text=value.lower(),claim_type=claim_type,submitted_by=normalize_text(submitted_by) or "Local Investigator",claim_source=normalize_text(claim_source) or None,status=status);db.session.add(claim);db.session.flush();replace_elements(claim);db.session.commit();return claim

def update_claim(claim,**values):
    ok,text_value=validate_claim_text(values.get("claim_text",claim.claim_text))
    if not ok:raise ClaimServiceError(text_value)
    claim.claim_text=text_value;claim.normalized_claim_text=text_value.lower()
    for key in ("claim_type","submitted_by","claim_source","status"):
        if key in values:setattr(claim,key,normalize_text(values[key]) or (None if key=="claim_source" else getattr(claim,key)))
    replace_elements(claim);db.session.commit();return claim

def latest_run(claim):return db.session.scalar(db.select(VerificationRun).where(VerificationRun.claim_id==claim.id).order_by(VerificationRun.created_at.desc(),VerificationRun.id.desc()))

def run_verification(claim,created_by="Local Investigator"):
    previous=latest_run(claim);manual=[(x.reference_type,x.reference_id,x.reference_label,x.relationship,x.match_score,x.match_explanation,x.added_by) for x in previous.record_links if x.manually_added] if previous else []
    context=build_snapshot(claim);run=VerificationRun(run_reference=generate_run_reference(),claim_id=claim.id,case_id=claim.case_id,engine_version=ENGINE_VERSION,source_snapshot_hash=snapshot_hash(context),created_by=created_by);db.session.add(run);db.session.commit()
    try:
        outcome=verify(claim);scores=outcome["scores"]
        for typ,rid,label,relationship,score,why in outcome["links"]:db.session.add(VerificationRecordLink(verification_run_id=run.id,reference_type=typ,reference_id=rid,reference_label=label,relationship=relationship,match_score=score,match_explanation=why))
        for typ,rid,label,relationship,score,why,actor in manual:
            if get_record(typ,rid):db.session.add(VerificationRecordLink(verification_run_id=run.id,reference_type=typ,reference_id=rid,reference_label=label,relationship=relationship,match_score=score,match_explanation=why,manually_added=True,added_by=actor))
        relationships=[x[3] for x in outcome["links"]]+[x[3] for x in manual]
        run.system_result=outcome["result"];run.overall_confidence=scores["confidence"];run.support_score=scores["support"];run.contradiction_score=scores["contradiction"];run.completeness_score=scores["completeness"];run.temporal_score=scores["temporal"];run.identity_score=scores["identity"];run.source_diversity_score=scores["diversity"];run.result_summary=outcome["summary"];run.result_explanation=outcome["explanation"];run.evidence_gaps=json.dumps(outcome["gaps"]);run.limitations=outcome["limitations"];run.total_records_reviewed=outcome["reviewed"];run.supporting_record_count=sum(x in ("Direct Support","Partial Support") for x in relationships);run.contradictory_record_count=relationships.count("Contradictory Evidence");run.context_record_count=relationships.count("Context");run.warning_count=len(outcome["warnings"]);run.warning_summary="\n".join(outcome["warnings"]) or None;run.status="Completed With Warnings" if outcome["warnings"] else "Completed";run.completed_at=datetime.now(timezone.utc);claim.status="Verified";db.session.commit();return run
    except Exception as error:
        db.session.rollback();failed=db.session.get(VerificationRun,run.id);failed.status="Failed";failed.error_count=1;failed.error_summary="Claim verification could not be completed safely.";failed.completed_at=datetime.now(timezone.utc);db.session.commit();raise ClaimServiceError("Verification failed; previous runs were preserved.") from error

def add_manual_link(claim,reference_type,reference_id,relationship,added_by):
    run=latest_run(claim)
    if not run:raise ClaimServiceError("Verify the claim before adding a manual record link.")
    try:obj=get_record(reference_type,int(reference_id))
    except (TypeError,ValueError):obj=None
    if not obj:raise ClaimServiceError("The selected record does not exist.")
    if record_case_id(reference_type,obj)!=claim.case_id:raise ClaimServiceError("Cross-case record links are not permitted.")
    link=VerificationRecordLink(verification_run_id=run.id,reference_type=reference_type,reference_id=obj.id,reference_label=record_label(reference_type,obj),relationship=relationship,match_score=1.0 if relationship in ("Direct Support","Contradictory Evidence") else .5,match_explanation="Manually linked by an investigator; not an automated match.",manually_added=True,added_by=normalize_text(added_by));db.session.add(link);db.session.commit();return link

def review_run(run,decision,reviewed_by,note=None,conclusion=None):
    review=InvestigatorVerificationReview(verification_run_id=run.id,investigator_decision=decision,reviewed_by=normalize_text(reviewed_by),review_note=normalize_text(note) or None,final_conclusion=normalize_text(conclusion) or None);db.session.add(review);run.claim.status="Under Investigator Review";db.session.commit();return review
