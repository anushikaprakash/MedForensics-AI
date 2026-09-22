import json
from pathlib import Path
import pytest
from app.extensions import db
from app.cases.services import create_case
from app.models import AIAnalysisRun,AIInsight,AIReferenceLink,Case,Evidence,ReportConfiguration,ReportGenerationRun,ReportReferenceLink,ReportSectionRecord
from app.reports.context_builder import build_context
from app.reports.constants import REPORT_TYPES,SECTIONS
from app.reports.services import ReportServiceError,create_configuration,delete_report,generate_reference,generate_report,next_version,run_dir,verify_pdf
from app.reports.snapshot import is_stale,snapshot_hash

def seed(app,suffix="A"):
 with app.app_context():
  case=create_case(title=f"Report Test {suffix}",hospital_name="Synthetic Hospital",incident_type="Ransomware",description="Synthetic report test",status="Open",priority="High",investigator_name="Report Investigator");db.session.flush();e=Evidence(evidence_number=f"EV-2026-{5000+case.id:04d}",case_id=case.id,original_filename=f"synthetic_{suffix}.log",stored_filename=f"safe-{suffix}.log",file_extension=".log",mime_type="text/plain",file_size=42,sha256_hash="b"*64,evidence_type="Authentication Log",source_system="synthetic-source",integrity_status="Verified");db.session.add(e);db.session.commit();return case.id,e.id
def cfg(case,**kw):
 data={"report_title":"Synthetic Full Forensic Report","report_type":"Full Forensic Investigation Report","purpose":"Synthetic test report","prepared_for":"Test Review","prepared_by":"Report Investigator","organization_name":"MedForensics AI"};data.update(kw);return create_configuration(case,data)
def test_models_references_versions_context_and_snapshot(app):
 cid,_=seed(app)
 with app.app_context():
  case=db.session.get(Case,cid);c=cfg(case);assert isinstance(c,ReportConfiguration);a,b=generate_reference(),generate_reference();assert a!=b and next_version(cid)==1
  context=build_context(case,c);assert context["case"]["id"]==cid and len(context["evidence"])==1 and "stored_filename" not in json.dumps(context) and "API_KEY" not in json.dumps(context);assert snapshot_hash(context,c)==snapshot_hash(context,c)
def test_generation_creates_all_files_hashes_sections_and_references(app):
 cid,_=seed(app)
 with app.app_context():
  case=db.session.get(Case,cid);run=generate_report(case,cfg(case));folder=run_dir(run);assert isinstance(run,ReportGenerationRun) and run.report_version==1 and run.status.startswith("Completed")
  for name in ("report.html","report.pdf","report.json","evidence_manifest.json"):assert (folder/name).exists()
  assert (folder/"report.pdf").read_bytes().startswith(b"%PDF") and len(run.pdf_sha256_hash)==64 and len(run.html_sha256_hash)==64 and run.total_pages>0;assert run.sections and isinstance(run.sections[0],ReportSectionRecord) and run.references and isinstance(run.references[0],ReportReferenceLink);assert not is_stale(run)
  exported=json.loads((folder/"report.json").read_text(encoding="utf-8"));manifest=json.loads((folder/"evidence_manifest.json").read_text(encoding="utf-8"));assert exported["case"]["number"]==case.case_number and manifest["evidence"][0]["sha256_hash"]=="b"*64 and "stored_filename" not in json.dumps(manifest)
def test_integrity_verified_mismatch_missing_and_stale(app):
 cid,_=seed(app)
 with app.app_context():
  case=db.session.get(Case,cid);run=generate_report(case,cfg(case));path=run_dir(run)/"report.pdf";assert verify_pdf(run)=="Verified";path.write_bytes(path.read_bytes()+b"changed");assert verify_pdf(run)=="Mismatch";path.unlink();assert verify_pdf(run)=="Missing";case.title="Changed synthetic title";db.session.commit();assert is_stale(run)
def test_regeneration_and_delete_preserve_sources(app):
 cid,eid=seed(app)
 with app.app_context():
  case=db.session.get(Case,cid);one=generate_report(case,cfg(case));two=generate_report(case,cfg(case));assert (one.report_version,two.report_version)==(1,2) and db.session.get(ReportGenerationRun,one.id);folder=run_dir(two);delete_report(two);assert not folder.exists() and db.session.get(Case,cid) and db.session.get(Evidence,eid)
def test_no_sections_and_ai_unavailable_rejected(app):
 cid,_=seed(app)
 with app.app_context():
  case=db.session.get(Case,cid);c=cfg(case)
  for key in [x for x in dir(c) if x.startswith("include_")]:setattr(c,key,False)
  db.session.commit()
  try:generate_report(case,c)
  except ReportServiceError:pass
  else:raise AssertionError("empty report accepted")
  c2=cfg(case,include_ai_assistance=True)
  try:generate_report(case,c2)
  except ReportServiceError:pass
  else:raise AssertionError("unavailable AI accepted")
def test_report_routes_and_post_constraints(client,app):
 cid,_=seed(app)
 with app.app_context():run=generate_report(db.session.get(Case,cid),cfg(db.session.get(Case,cid)));rid=run.id
 assert client.get(f"/cases/{cid}/reports").status_code==200 and client.get(f"/cases/{cid}/reports/new").status_code==200 and client.get(f"/reports/{rid}").status_code==200 and client.get(f"/reports/{rid}/preview").status_code==200
 assert client.get(f"/reports/{rid}/download/pdf").data.startswith(b"%PDF") and client.get(f"/reports/{rid}/download/json").status_code==200 and client.get(f"/reports/{rid}/download/manifest").status_code==200
 assert client.get(f"/reports/{rid}/verify").status_code==405 and client.get(f"/reports/{rid}/delete").status_code==405 and client.get("/reports/99999").status_code==404

@pytest.mark.parametrize("report_type",REPORT_TYPES)
def test_each_supported_report_type_generates(app,report_type):
 cid,_=seed(app,report_type[:3].replace(" ","_"))
 with app.app_context():
  case=db.session.get(Case,cid);run=generate_report(case,cfg(case,report_type=report_type));assert run.report_type==report_type and (run_dir(run)/"report.pdf").exists()

@pytest.mark.parametrize("section_key",[key for key,_ in SECTIONS if key!="ai_assistance"])
def test_each_non_ai_section_can_generate_independently(app,section_key):
 cid,_=seed(app,section_key[:8])
 with app.app_context():
  case=db.session.get(Case,cid);configuration=cfg(case)
  for key,_ in SECTIONS:setattr(configuration,f"include_{key}",key==section_key)
  db.session.commit();run=generate_report(case,configuration);payload=json.loads((run_dir(run)/"report.json").read_text(encoding="utf-8"));assert [section["key"] for section in payload["sections"]]==[section_key]

@pytest.mark.parametrize("values",[
 {"report_title":""},
 {"report_title":"x"*201},
 {"report_type":"Not a supported report"},
])
def test_report_form_rejects_invalid_metadata(client,app,values):
 cid,_=seed(app,"invalid")
 data={"report_title":"Valid Synthetic Report","report_type":REPORT_TYPES[0],"include_executive_summary":"y"};data.update(values)
 response=client.post(f"/cases/{cid}/reports/new",data=data);assert response.status_code==200
 with app.app_context():assert db.session.scalar(db.select(db.func.count(ReportGenerationRun.id)).where(ReportGenerationRun.case_id==cid))==0

def test_html_renderer_escapes_untrusted_report_metadata(app):
 cid,_=seed(app,"escape")
 with app.app_context():
  case=db.session.get(Case,cid);run=generate_report(case,cfg(case,report_title="<script>alert('synthetic')</script>"));html=(run_dir(run)/"report.html").read_text(encoding="utf-8");assert "<script>" not in html and "&lt;script&gt;" in html

def test_valid_grounded_ai_is_opt_in_labelled_and_source_linked(app):
 cid,eid=seed(app,"ai")
 with app.app_context():
  case=db.session.get(Case,cid);evidence=db.session.get(Evidence,eid);ai_run=AIAnalysisRun(run_reference="AI-2026-9001",case_id=cid,task_type="Case Brief",provider_name="Deterministic Fake Provider",model_name="fake-grounded-model",prompt_version="phase8-v1",source_snapshot_hash="a"*64,status="Completed");db.session.add(ai_run);db.session.flush();insight=AIInsight(ai_analysis_run_id=ai_run.id,insight_type="Case Brief",title="Synthetic grounded summary",summary="The selected synthetic record requires investigator review.",detailed_analysis="No independent factual conclusion is made.",limitations="Synthetic test context only.",grounding_status="Fully Grounded");db.session.add(insight);db.session.flush();db.session.add(AIReferenceLink(ai_insight_id=insight.id,reference_type="Evidence",reference_id=evidence.id,reference_label=evidence.evidence_number,support_role="Direct Support"));db.session.commit()
  run=generate_report(case,cfg(case,include_ai_assistance=True));payload=json.loads((run_dir(run)/"report.json").read_text(encoding="utf-8"));section=next(item for item in payload["sections"] if item["key"]=="ai_assistance");assert "Not Original Evidence" in section["title"] and section["data"][0]["provider"]=="Deterministic Fake Provider" and section["data"][0]["references"]==[evidence.evidence_number] and run.ai_section_count==1 and any(link.reference_type=="AI Analysis" for link in run.references)
