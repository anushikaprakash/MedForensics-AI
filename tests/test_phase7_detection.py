from datetime import datetime,timedelta,timezone
import csv,io
import pytest
from app.extensions import db
from app.models import Case,DetectionRun,Evidence,FindingEventLink,ForensicFinding,NormalizedEvent
from app.detection.registry import enabled_rules
from app.detection.rules.authentication import RepeatedFailedLogins,FailedThenSuccess
from app.detection.rules.ransomware import RansomwareActivity
from app.detection.scoring import confidence_for
from app.detection.services import DetectionServiceError,generate_finding_number,generate_run_reference,run_detection

def seed(app):
    with app.app_context():
        c=Case(case_number="MF-2026-9701",title="Detection",hospital_name="Meridian Care Hospital",incident_type="Unauthorized Access",status="Open",priority="High");db.session.add(c);db.session.flush()
        ev=Evidence(evidence_number="EV-2026-9701",case_id=c.id,original_filename="synthetic.csv",stored_filename="phase7-synthetic.csv",file_extension=".csv",mime_type="text/csv",file_size=10,sha256_hash="a"*64,evidence_type="Authentication Log",source_system="Auth",integrity_status="Verified");db.session.add(ev);db.session.flush()
        start=datetime(2026,8,1,2,0,tzinfo=timezone.utc)
        specs=[]
        for i in range(5):specs.append((start+timedelta(minutes=i),"Authentication","failed_login","Failed login","Medium"))
        specs += [(start+timedelta(minutes=6),"Authentication","successful_login","Login success","Low"),(start+timedelta(minutes=8),"EHR Access","unauthorized_access","Abnormal EHR access","High"),(start+timedelta(minutes=10),"Malware","file_encryption_alert","Synthetic ransomware encryption","Critical"),(start+timedelta(minutes=12),"System","service_unavailable","Hospital service unavailable","Critical")]
        for i,(ts,cat,action,desc,sev) in enumerate(specs):db.session.add(NormalizedEvent(event_number=f"EN-2026-97{i:04d}",case_id=c.id,evidence_id=ev.id,event_timestamp=ts,source_type="Synthetic",source_system="Auth",event_category=cat,event_action=action,username="nurse_04",ip_address="10.1.2.3",severity=sev,description=desc,raw_reference=f"row {i}",parser_name="Test",parser_version="1",confidence=.8))
        db.session.commit();return c.id

def test_models_references_registry_rules_and_scoring(app):
    case_id=seed(app)
    with app.app_context():
        refs=(generate_run_reference(),generate_run_reference(),generate_finding_number(),generate_finding_number());assert len(set(refs))==4
        # RANSOM-001 1.1 adds ordered, corroborated aggregate indicators;
        # record the semantic revision without changing other rule contracts.
        rules=enabled_rules();assert [r.rule_id for r in rules]==["AUTH-001","AUTH-002","RANSOM-001","EHR-001","DEVICE-001","NETWORK-001","SYSTEM-001"] and all(r.version==("1.1" if r.rule_id=="RANSOM-001" else "1.0") for r in rules)
        events=db.session.scalars(db.select(NormalizedEvent).where(NormalizedEvent.case_id==case_id)).all();score,basis=confidence_for(events);assert .4<=score<=1 and "rule" in basis
        run=run_detection(db.session.get(Case,case_id));assert run.case_id==case_id and run.findings
        finding=run.findings[0];assert finding.case_id==case_id and finding.event_links and all(l.normalized_event.case_id==case_id for l in finding.event_links)

def test_authentication_and_ransomware_rules_thresholds(app):
    case_id=seed(app)
    with app.app_context():
        events=db.session.scalars(db.select(NormalizedEvent).where(NormalizedEvent.case_id==case_id)).all()
        assert RepeatedFailedLogins().evaluate(events) and not RepeatedFailedLogins().evaluate(events[:4])
        assert FailedThenSuccess().evaluate(events)
        events[5].username="other";assert not FailedThenSuccess().evaluate(events)
        assert RansomwareActivity().evaluate(events)
        assert not RansomwareActivity().evaluate([e for e in events if e.event_category!="Malware"])

def test_detection_routes_review_filters_and_export(app,client):
    case_id=seed(app);assert client.get(f"/cases/{case_id}/detection/run").status_code in (404,405)
    response=client.post(f"/cases/{case_id}/detection/run",follow_redirects=True);assert response.status_code==200 and b"Forensic Findings" in response.data
    with app.app_context():f=db.session.scalar(db.select(ForensicFinding));fid=f.id;rid=f.detection_run_id
    for q in ({"category":"Authentication"},{"severity":"High"},{"status":"New"},{"rule":"AUTH-001"},{"search":"nurse_04"},{"search":"10.1.2.3"},{"search":"failed"}):assert client.get(f"/cases/{case_id}/findings",query_string=q).status_code==200
    assert client.get(f"/findings/{fid}").status_code==200 and client.get("/findings/999999").status_code==404
    assert client.get(f"/cases/{case_id}/detection/runs").status_code==200 and client.get(f"/detection/runs/{rid}").status_code==200 and client.get("/detection/rules").status_code==200
    client.post(f"/findings/{fid}/status",data={"status":"Under Review","reviewed_by":"Investigator Test"});client.post(f"/findings/{fid}/note",data={"note":"Synthetic note"});client.post(f"/findings/{fid}/conclusion",data={"conclusion":"Requires review"});client.post(f"/findings/{fid}/bookmark")
    with app.app_context():f=db.session.get(ForensicFinding,fid);assert f.status=="Under Review" and f.investigator_note and f.investigator_conclusion and f.is_bookmarked
    export=client.get(f"/cases/{case_id}/findings/export.csv");assert export.status_code==200 and b"Finding Number,Case Number,Detection Run" in export.data and b"phase7-synthetic.csv" not in export.data

def test_rerun_history_and_empty_case_failure(app):
    case_id=seed(app)
    with app.app_context():
        case=db.session.get(Case,case_id);first=run_detection(case);second=run_detection(case);assert first.id!=second.id and len(first.findings)==len(second.findings) and second.is_current and not first.is_current
        empty=Case(case_number="MF-2026-9799",title="Empty",hospital_name="Synthetic",incident_type="Other",status="Open",priority="Low");db.session.add(empty);db.session.commit()
        with pytest.raises(DetectionServiceError):run_detection(empty)
