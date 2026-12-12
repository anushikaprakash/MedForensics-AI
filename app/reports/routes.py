from flask import abort,current_app,flash,redirect,render_template,request,send_file,url_for
from app.extensions import db
from app.models import Case,ReportConfiguration,ReportGenerationRun
from app.monitoring.models import IncidentCandidate
from . import reports
from .constants import DISCLAIMER,REPORT_TYPES
from .services import ReportServiceError,create_configuration,delete_report,generate_report,run_dir,verify_pdf
from .snapshot import is_stale
from .validators import ActionForm,ReportForm,selected
def get(model,id,label):
 obj=db.session.get(model,id)
 if not obj:flash(f"The requested {label} could not be found.","error");abort(404)
 return obj
@reports.get("/cases/<int:case_id>/reports")
def list_reports(case_id):
 case=get(Case,case_id,"case");page=db.paginate(db.select(ReportGenerationRun).where(ReportGenerationRun.case_id==case.id).order_by(ReportGenerationRun.created_at.desc()),page=request.args.get("page",1,type=int),per_page=25,max_per_page=25,error_out=False)
 def page_url(number):return url_for("reports.list_reports",case_id=case.id,page=number)
 incident=db.session.scalar(db.select(IncidentCandidate).where(IncidentCandidate.case_id==case.id).order_by(IncidentCandidate.updated_at.desc(),IncidentCandidate.id.desc()))
 rows=[]
 for run in page.items:
  pdf_path=run_dir(run)/(run.pdf_filename or "report.pdf")
  rows.append({"run":run,"stale":is_stale(run),"size":pdf_path.stat().st_size if pdf_path.is_file() else None})
 return render_template("reports/list.html",case=case,rows=rows,investigation=case.connected_investigation,incident=incident,action_form=ActionForm(),page=page,page_url=page_url,disclaimer=DISCLAIMER)
@reports.route("/cases/<int:case_id>/reports/new",methods=["GET","POST"])
def create(case_id):
 case=get(Case,case_id,"case");form=ReportForm(report_title=f"{case.title} - Forensic Investigation Report",report_type="Full Forensic Investigation Report",prepared_by=case.investigator_name or "Local Investigator",organization_name="MedForensics AI")
 mfai_enabled=current_app.config.get("MFAI_ENABLED") is True
 if not mfai_enabled:form.include_mfai_assistance.data=False
 if form.validate_on_submit():
  if not selected(form):flash("Select at least one report section.","error")
  else:
   data={k:" ".join((getattr(form,k).data or "").split()) or None for k in ("report_title","report_type","purpose","prepared_for","prepared_by","organization_name")};data.update({f"include_{k}":getattr(form,f"include_{k}").data for k,_ in __import__('app.reports.constants',fromlist=['SECTIONS']).SECTIONS})
   try:cfg=create_configuration(case,data);run=generate_report(case,cfg)
   except ReportServiceError as e:flash(str(e),"error")
   else:flash(f"Report {run.run_reference} generated.","success");return redirect(url_for("reports.detail",run_id=run.id))
 return render_template("reports/create.html",case=case,form=form,disclaimer=DISCLAIMER,mfai_enabled=mfai_enabled)
@reports.get("/reports/<int:run_id>")
def detail(run_id):
 run=get(ReportGenerationRun,run_id,"report");path=run_dir(run)/(run.pdf_filename or "report.pdf")
 incident=db.session.scalar(db.select(IncidentCandidate).where(IncidentCandidate.case_id==run.case_id).order_by(IncidentCandidate.updated_at.desc(),IncidentCandidate.id.desc()))
 return render_template("reports/detail.html",run=run,incident=incident,pdf_size=path.stat().st_size if path.is_file() else None,stale=is_stale(run),action_form=ActionForm(),disclaimer=DISCLAIMER)
def artifact_path(run, kind):
 name=getattr(run,f"{kind}_filename")
 try:
  directory=run_dir(run)
  path=(directory/name).resolve() if name else None
  if path is None or path.parent != directory or not path.is_file():abort(404)
 except (OSError,ValueError,ReportServiceError):abort(404)
 return path
@reports.get("/reports/<int:run_id>/preview")
def preview(run_id):run=get(ReportGenerationRun,run_id,"report");return send_file(artifact_path(run,"html"),mimetype="text/html")
def download_file(run_id,kind,mimetype):
 run=get(ReportGenerationRun,run_id,"report");name=getattr(run,f"{kind}_filename");return send_file(artifact_path(run,kind),as_attachment=True,download_name=f"{run.case.case_number}_{run.run_reference}_{name}",mimetype=mimetype)
@reports.get("/reports/<int:run_id>/download/pdf")
def pdf(run_id):return download_file(run_id,"pdf","application/pdf")
@reports.get("/reports/<int:run_id>/download/html")
def html(run_id):return download_file(run_id,"html","text/html")
@reports.get("/reports/<int:run_id>/download/json")
def json_download(run_id):return download_file(run_id,"json","application/json")
@reports.get("/reports/<int:run_id>/download/manifest")
def manifest(run_id):return download_file(run_id,"manifest","application/json")
@reports.post("/reports/<int:run_id>/verify")
def verify(run_id):run=get(ReportGenerationRun,run_id,"report");verify_pdf(run);flash(f"PDF integrity: {run.pdf_integrity_status}.","success" if run.pdf_integrity_status == 'Verified' else 'error');return redirect(url_for("reports.detail",run_id=run.id))
@reports.post("/reports/<int:run_id>/delete")
def delete(run_id):run=get(ReportGenerationRun,run_id,"report");case_id=run.case_id;delete_report(run);flash("Generated report files and metadata deleted; forensic source records were unchanged.","success");return redirect(url_for("reports.list_reports",case_id=case_id))
