import csv,io
from .snapshot import is_stale

HEADERS=("Claim Number","Case Number","Claim Text","Claim Type","Claim Status","Latest Verification Run","System Result","Verification Confidence","Support Score","Contradiction Score","Completeness Score","Supporting References","Contradictory References","Evidence Gaps","Investigator Decision","Investigator Conclusion","Current or Stale","Created Date","Last Verified Date")
def claims_csv(case,claims):
    stream=io.StringIO(newline="");writer=csv.writer(stream);writer.writerow(HEADERS)
    for claim in claims:
        run=claim.verification_runs[0] if claim.verification_runs else None;review=run.reviews[0] if run and run.reviews else None
        support="; ".join(x.reference_label for x in run.record_links if x.relationship in ("Direct Support","Partial Support")) if run else "";contra="; ".join(x.reference_label for x in run.record_links if x.relationship=="Contradictory Evidence") if run else ""
        writer.writerow([claim.claim_number,case.case_number,claim.claim_text,claim.claim_type,claim.status,run.run_reference if run else "",run.system_result if run else "",run.overall_confidence if run else "",run.support_score if run else "",run.contradiction_score if run else "",run.completeness_score if run else "",support,contra,run.evidence_gaps if run else "",review.investigator_decision if review else "Not Reviewed",review.final_conclusion if review else "","Stale" if run and is_stale(run) else "Current",claim.created_at,run.completed_at if run else ""])
    return "\ufeff"+stream.getvalue()
