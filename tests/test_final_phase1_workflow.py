"""Actual portable packages, deterministic workflow, reports and rollback."""
from io import BytesIO
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import pytest

from app.extensions import db
from app.models import Case, Evidence, EvidenceAuditLog, ForensicFinding, MeridianPackageImport, NormalizedEvent, ReportGenerationRun, TimelineEntry
from app.reports.services import create_configuration, generate_report, run_dir, verify_pdf, ReportServiceError

ROOT=Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("scenario,incident",[("SCN-NORMAL-001",False),("SCN-RANSOMWARE-001",True)])
def test_real_package_http_import_to_verified_report(client,app,tmp_path,scenario,incident):
    package=tmp_path/"portable.zip"
    subprocess.run([sys.executable,"-B","-m","tools.pass_c_generate_meridian","--scenario",scenario,
                    "--package",str(package),"--evaluation",str(tmp_path/"evaluation-not-consumed.json"),
                    "--database",str(tmp_path/"meridian.db"),"--storage",str(tmp_path/"meridian")],
                   cwd=ROOT,check=True,capture_output=True,text=True,timeout=90)
    raw=package.read_bytes()
    response=client.post("/evidence/import-meridian",data={"destination":"new","package_file":(BytesIO(raw),"portable.zip")},content_type="multipart/form-data")
    assert response.status_code==302,response.get_data(as_text=True)
    imported=db.session.scalar(db.select(MeridianPackageImport))
    assert imported.status=="COMPLETE"
    case=db.session.get(Case,imported.case_id)
    assert client.post(f"/cases/{case.id}/forensic-pipeline").status_code==302
    evidence=db.session.scalars(db.select(Evidence).where(Evidence.case_id==case.id)).all()
    events=db.session.scalars(db.select(NormalizedEvent).where(NormalizedEvent.case_id==case.id)).all()
    timeline=db.session.scalars(db.select(TimelineEntry).join(NormalizedEvent).where(NormalizedEvent.case_id==case.id)).all()
    findings=db.session.scalars(db.select(ForensicFinding).where(ForensicFinding.case_id==case.id)).all()
    assert len(evidence)==6 and len(events)==len(timeline)>0
    assert all(e.integrity_status=="Verified" for e in evidence)
    assert all(e.sha256_hash==hashlib.sha256(client.get(f"/evidence/{e.id}/download").data).hexdigest() for e in evidence)
    ransomware=[f for f in findings if f.rule_id=="RANSOM-001"]
    assert bool(ransomware) is incident
    if not incident: assert not findings
    for finding in findings:
        assert finding.event_links and all(link.normalized_event.case_id==case.id and link.normalized_event.evidence_id in {e.id for e in evidence} for link in finding.event_links)
    custody=db.session.scalars(db.select(EvidenceAuditLog).join(Evidence).where(Evidence.case_id==case.id)).all()
    assert len(custody)>=len(evidence)
    config=create_configuration(case,{"report_title":"Phase 1 synthetic regression","report_type":"Full Forensic Investigation Report","include_ai_assistance":False})
    report=generate_report(case,config)
    assert report.status.startswith("Completed") and verify_pdf(report)=="Verified"
    download=client.get(f"/reports/{report.id}/download/pdf")
    assert download.status_code==200 and download.data.startswith(b"%PDF")
    assert hashlib.sha256(download.data).hexdigest()==report.pdf_sha256_hash
    print("PHASE1_WORKFLOW="+json.dumps({"scenario":scenario,"evidence":len(evidence),"events":len(events),
          "timeline":len(timeline),"findings":len(findings),"rules":sorted({f.rule_id for f in findings}),
          "custody":len(custody),"pdf_verified":True,"source_package_sha256":hashlib.sha256(raw).hexdigest()}))


def test_report_completion_audit_failure_cleans_new_artifacts_only(app,monkeypatch):
    from app.cases.services import create_case
    from app.security import transactions
    case=create_case(title="Receipt failure",hospital_name="Synthetic Hospital",incident_type="Other",description="Synthetic only",status="Open",priority="Medium",investigator_name="Tester")
    db.session.commit()
    config=create_configuration(case,{"report_title":"Audit failure test","report_type":"Full Forensic Investigation Report"})
    original=transactions._stage_receipt
    def fail_completion(session,rows):
        if any(isinstance(row,ReportGenerationRun) and (row.status or "").startswith("Completed") for row in rows):
            raise OSError("synthetic receipt failure")
        return original(session,rows)
    monkeypatch.setattr(transactions,"_stage_receipt",fail_completion)
    with pytest.raises(ReportServiceError): generate_report(case,config)
    runs=db.session.scalars(db.select(ReportGenerationRun)).all()
    assert len(runs)==1 and runs[0].status=="Failed"
    assert not list(Path(app.config["REPORT_FOLDER"]).rglob("report.pdf"))


def test_existing_backup_verifies_and_restores_to_new_temp_database(app,tmp_path):
    from app.backup.services import create_backup,verify_backup
    from tools.separate_meridian_database import copy_database
    manifest=create_backup("Phase 1 synthetic tester")
    assert verify_backup(manifest["backup_reference"])["status"]=="Verified"
    copied=copy_database(Path(app.config["BACKUP_FOLDER"])/manifest["database_filename"],tmp_path/"restore-copy.db")
    assert copied["quick_check"]=="ok" and copied["foreign_key_violations"]==0
