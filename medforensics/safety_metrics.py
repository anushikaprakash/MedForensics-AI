def calculate_metrics(verifications):
    total=len(verifications); statuses=[v["verification_status"] for v in verifications]
    pct=lambda n: round((n/total*100),1) if total else 0
    referenced=sum(bool(v["evidence_record_ids"]) for v in verifications)
    return {"total_claims":total,"supported_rate":pct(statuses.count("Supported")),"unsupported_rate":pct(statuses.count("Unsupported")),"contradiction_rate":pct(statuses.count("Contradicted")),"evidence_coverage":pct(referenced),"average_confidence":round(sum(v["verified_confidence"] for v in verifications)/total*100,1) if total else 0,"privacy_warnings":0,"human_review_required":sum(s != "Supported" for s in statuses)}
