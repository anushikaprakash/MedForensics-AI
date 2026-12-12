import hashlib,json,re,shutil,uuid
from datetime import datetime,timezone
from pathlib import Path
from flask import current_app
from sqlalchemy import text
from app.extensions import db
from app.models import ReportConfiguration,ReportGenerationRun,ReportReferenceLink,ReportSectionRecord
from .builder import build_report
from .constants import SECTIONS
from .context_builder import build_context
from .exporters import dumps
from .html_renderer import render as render_html
from .manifest import build as build_manifest
from .pdf_renderer import render as render_pdf
from .snapshot import snapshot_hash
class ReportServiceError(RuntimeError):pass
def digest(path):
 h=hashlib.sha256()
 with open(path,"rb") as f:
  for chunk in iter(lambda:f.read(1024*1024),b""):h.update(chunk)
 return h.hexdigest()
def generate_reference():
 year=datetime.now(timezone.utc).year;n=db.session.execute(text("INSERT INTO report_run_sequences(year,last_number) VALUES(:y,1) ON CONFLICT(year) DO UPDATE SET last_number=last_number+1 RETURNING last_number"),{"y":year}).scalar_one();return f"RP-{year}-{n:04d}"
def next_version(case_id):return (db.session.scalar(db.select(db.func.max(ReportGenerationRun.report_version)).where(ReportGenerationRun.case_id==case_id)) or 0)+1
def root():return Path(current_app.config["REPORT_FOLDER"]).resolve()
def run_dir(run):
 path=(root()/"cases"/str(run.case_id)/run.run_reference).resolve()
 if root() not in path.parents:raise ReportServiceError("Invalid report storage path.")
 return path
def create_configuration(case,data):
 cfg=ReportConfiguration(case_id=case.id,**data);db.session.add(cfg);db.session.commit();return cfg
def generate_report(case,configuration):
 case_number=case.case_number
 context=build_context(case,configuration);selected=[k for k,_ in SECTIONS if getattr(configuration,f"include_{k}")]
 if not selected:raise ReportServiceError("Select at least one report section.")
 if configuration.include_ai_assistance and not context["ai"]:raise ReportServiceError("AI assistance was selected but no completed grounded AI analysis is available.")
 if configuration.include_mfai_assistance:
  from app.mfai.services import analyze_case_for_report
  context["mfai"]=analyze_case_for_report(case)
 else:context["mfai"]=[]
 ref=generate_reference();snap=snapshot_hash(context,configuration)
 run=ReportGenerationRun(run_reference=ref,case_id=case.id,configuration_id=configuration.id,report_version=next_version(case.id),report_title=configuration.report_title,report_type=configuration.report_type,source_snapshot_hash=snap,generated_by=configuration.prepared_by or "Local Investigator");db.session.add(run);db.session.commit();final=run_dir(run);temp=final.parent/f".tmp-{uuid.uuid4().hex}";promoted=False
 try:
  temp.mkdir(parents=True,exist_ok=False);report=build_report(context,configuration,ref,run.report_version)
  html=render_html(report);html_path=temp/"report.html";html_path.write_text(html,encoding="utf-8")
  generation_time=datetime.now(timezone.utc);pdf_path=temp/"report.pdf";render_pdf(report,pdf_path,context=context,generated_at=generation_time.isoformat());pdf_hash=digest(pdf_path);html_hash=digest(html_path)
  report["report"]["source_snapshot_hash"]=snap;report["report"]["pdf_sha256_hash"]=pdf_hash;(temp/"report.json").write_text(dumps(report),encoding="utf-8")
  run.completed_at=generation_time;(temp/"evidence_manifest.json").write_text(dumps(build_manifest(context,run,pdf_hash)),encoding="utf-8")
  final.parent.mkdir(parents=True,exist_ok=True);temp.rename(final);promoted=True
  run.html_filename="report.html";run.pdf_filename="report.pdf";run.json_filename="report.json";run.manifest_filename="evidence_manifest.json";run.pdf_sha256_hash=pdf_hash;run.html_sha256_hash=html_hash;run.total_pages=max(1,len(re.findall(rb"/Type\s*/Page(?!s)",(final/"report.pdf").read_bytes())));run.evidence_count=len(context["evidence"]);run.event_count=len(context["events"]);run.timeline_entry_count=len(context["timeline"]);run.finding_count=len(context["findings"]);run.claim_count=len(context["claims"]);run.ai_section_count=(len(context["ai"]) if configuration.include_ai_assistance else 0)+(len(context["mfai"]) if configuration.include_mfai_assistance else 0);run.status="Completed With Warnings" if context["gaps"] else "Completed";run.warning_count=len(context["gaps"]);run.warning_summary="\n".join(context["gaps"]) or None
  for order,(key,title) in enumerate(SECTIONS,1):
   included=key in selected;section=ReportSectionRecord(report_run_id=run.id,section_key=key,section_title=title,section_order=order,status="Included" if included else "Skipped",record_count=len(context.get({"evidence_inventory":"evidence","chain_of_custody":"audit","event_summary":"events","timeline":"timeline","findings":"findings","claim_verification":"claims","investigator_notes":"notes","ai_assistance":"ai","mfai_assistance":"mfai","evidence_gaps":"gaps"}.get(key,"warnings"),[])) if included else 0);db.session.add(section)
  db.session.flush()
  reference_groups=(("Evidence",context["evidence"],"number"),("Event",context["events"],"number"),("Timeline Entry",context["timeline"],"sequence"),("Finding",context["findings"],"number"),("Claim",context["claims"],"number"),("AI Analysis",context["ai"],"run"),("MFAI Analysis",context.get("mfai",[]),"run"),("MFAI Sequence Analysis",context.get("mfai_sequences",[]),"run"),("Forensic Tool Run",context.get("tool_runs",[]),"reference"),("Forensic Acquisition",context.get("acquisitions",[]),"reference"))
  for reference_type,records,label_key in reference_groups:
   for record in records:
    if record.get("id") is not None and record.get(label_key) is not None:
     db.session.add(ReportReferenceLink(report_run_id=run.id,reference_type=reference_type,reference_id=record["id"],reference_label=str(record[label_key]),relationship="Included Source"))
  db.session.commit();return run
 except Exception as error:
  current_app.logger.exception("Report generation failed for case %s: %s",case_number,error)
  db.session.rollback();shutil.rmtree(temp,ignore_errors=True)
  if promoted:shutil.rmtree(final,ignore_errors=True)
  failed=db.session.get(ReportGenerationRun,run.id);failed.status="Failed";failed.error_count=1;failed.error_summary="Report generation could not be completed safely.";failed.completed_at=datetime.now(timezone.utc);db.session.commit();raise ReportServiceError("Report generation failed; previous reports were preserved.") from error
def verify_pdf(run):
 path=run_dir(run)/(run.pdf_filename or "report.pdf");run.pdf_verified_at=datetime.now(timezone.utc)
 if not path.exists():run.pdf_integrity_status="Missing"
 else:run.pdf_integrity_status="Verified" if digest(path)==run.pdf_sha256_hash else "Mismatch"
 db.session.commit();return run.pdf_integrity_status
def delete_report(run):
 path=run_dir(run);db.session.delete(run);db.session.commit();shutil.rmtree(path,ignore_errors=True)
