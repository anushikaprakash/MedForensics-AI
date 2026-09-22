from datetime import datetime

def build_report(case, metrics, verifications):
    lines=[f"MEDFORENSICS AI — INVESTIGATION REPORT",f"Case: {case['case_name']} ({case['case_number']})",f"Organization: {case['hospital_name']}",f"Generated: {datetime.now().isoformat(timespec='minutes')}","", "SAFETY METRICS"]
    lines += [f"{k.replace('_',' ').title()}: {v}" for k,v in metrics.items()]
    lines += ["", "VERIFIED FINDINGS"]
    lines += [f"- [{v['verification_status']}] {v['claim_text']} ({v['verified_confidence']:.0%}) — {v['explanation']}" for v in verifications]
    lines += ["", "NOTICE", "MedForensics AI is a research prototype. Output requires qualified professional review and must not be the sole basis for clinical, legal, disciplinary, or incident-response decisions."]
    return "\n".join(lines)
