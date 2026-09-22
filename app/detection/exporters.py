import csv,io
COLS=("Finding Number","Case Number","Detection Run","Rule ID","Rule Name","Rule Version","Title","Category","Severity","Rule Match Confidence","Status","Summary","First Event Time","Last Event Time","Supporting Event Count","Supporting Event Numbers","Evidence Numbers","Recommended Action","Investigator Note","Investigator Conclusion")
def findings_csv(run):
    out=io.StringIO(newline=""); w=csv.writer(out); w.writerow(COLS)
    for f in run.findings:
        events=[l.normalized_event for l in f.event_links]
        w.writerow((f.finding_number,f.case.case_number,run.run_reference,f.rule_id,f.rule_name,f.rule_version,f.title,f.category,f.severity,f.confidence,f.status,f.summary,f.first_event_time.isoformat() if f.first_event_time else "",f.last_event_time.isoformat() if f.last_event_time else "",f.event_count,"; ".join(e.event_number for e in events),"; ".join(sorted({e.evidence.evidence_number for e in events})),f.recommended_action,f.investigator_note or "",f.investigator_conclusion or ""))
    return "\ufeff"+out.getvalue()
