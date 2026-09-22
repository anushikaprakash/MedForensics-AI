from datetime import datetime,timezone
from flask import abort,flash,g,make_response,redirect,render_template,request,url_for
from sqlalchemy import or_
from sqlalchemy.orm import joinedload
from flask_login import current_user
from app.security.permissions import case_scope_statement
from app.extensions import db
from app.models import AIAnalysisRun,FINDING_CATEGORIES,FINDING_SEVERITIES,FINDING_STATUSES,Case,DetectionRun,FindingEventLink,ForensicFinding,NormalizedEvent
from app.ai_assistant.services import configured as ai_configured
from . import detection
from .exporters import findings_csv
from .registry import enabled_rules
from .services import DetectionServiceError,latest_successful_run,run_detection
from .validators import ActionForm,ConclusionForm,NoteForm,StatusForm
def get(model,id,label):
    x=db.session.get(model,id)
    if not x: flash(f"The requested {label} could not be found.","error"); abort(404)
    return x
def render_findings(case,run):
    findings=[]
    if run:
        stmt=db.select(ForensicFinding).where(ForensicFinding.detection_run_id==run.id)
        search=request.args.get("search","").strip()[:255]; category=request.args.get("category",""); severity=request.args.get("severity",""); status=request.args.get("status",""); rule=request.args.get("rule",""); bookmarked=request.args.get("bookmarked")=="1"; sort=request.args.get("sort","newest")
        if search:
            escaped=search.replace("\\","\\\\").replace("%","\\%").replace("_","\\_"); p=f"%{escaped}%"; stmt=stmt.outerjoin(FindingEventLink).outerjoin(NormalizedEvent).where(or_(ForensicFinding.finding_number.ilike(p,escape="\\"),ForensicFinding.title.ilike(p,escape="\\"),ForensicFinding.rule_name.ilike(p,escape="\\"),ForensicFinding.summary.ilike(p,escape="\\"),NormalizedEvent.username.ilike(p,escape="\\"),NormalizedEvent.ip_address.ilike(p,escape="\\"),NormalizedEvent.hostname.ilike(p,escape="\\"),NormalizedEvent.device_id.ilike(p,escape="\\"))).distinct()
        if category in FINDING_CATEGORIES: stmt=stmt.where(ForensicFinding.category==category)
        else: category=""
        if severity in FINDING_SEVERITIES: stmt=stmt.where(ForensicFinding.severity==severity)
        else: severity=""
        if status in FINDING_STATUSES: stmt=stmt.where(ForensicFinding.status==status)
        else: status=""
        if rule in {r.rule_id for r in enabled_rules()}: stmt=stmt.where(ForensicFinding.rule_id==rule)
        else: rule=""
        if bookmarked: stmt=stmt.where(ForensicFinding.is_bookmarked.is_(True))
        orders={"severity":ForensicFinding.severity.desc(),"confidence":ForensicFinding.confidence.desc(),"earliest":ForensicFinding.first_event_time.asc(),"latest":ForensicFinding.last_event_time.desc(),"newest":ForensicFinding.created_at.desc()}; stmt=stmt.order_by(orders.get(sort,orders["newest"]),ForensicFinding.id.desc())
        page=db.paginate(stmt,page=request.args.get("page",1,type=int),per_page=25,max_per_page=25,error_out=False); findings=page.items
    else: search=category=severity=status=rule=""; bookmarked=False; sort="newest"; page=None
    def page_url(number):
        values=request.args.to_dict();values["page"]=number;route_values=dict(request.view_args or {});return url_for(request.endpoint,**route_values,**values)
    return render_template("detection/findings.html",case=case,run=run,findings=findings,page=page,page_url=page_url,categories=FINDING_CATEGORIES,severities=FINDING_SEVERITIES,statuses=FINDING_STATUSES,rules=enabled_rules(),search=search,selected_category=category,selected_severity=severity,selected_status=status,selected_rule=rule,bookmarked_only=bookmarked,sort=sort,action_form=ActionForm())
@detection.post("/cases/<int:case_id>/detection/run")
def run(case_id):
    case=get(Case,case_id,"case")
    g.audit_outcome="Rejected"
    if not ActionForm().validate_on_submit(): flash("The detection request was invalid.","error")
    else:
        try:r=run_detection(case)
        except DetectionServiceError as e:
            g.audit_outcome="Rejected" if not case.normalized_events else "Failed"
            flash(str(e),"error")
        else:
            g.audit_outcome="Success"
            flash(f"Detection {r.run_reference} completed with {r.findings_created} finding(s).","success")
    return redirect(url_for("detection.findings",case_id=case.id))
@detection.get("/cases/<int:case_id>/findings")
def findings(case_id):
    case=get(Case,case_id,"case"); return render_findings(case,latest_successful_run(case.id))
@detection.get("/cases/<int:case_id>/detection/runs")
def runs(case_id):
    case=get(Case,case_id,"case"); items=db.session.scalars(db.select(DetectionRun).where(DetectionRun.case_id==case.id).order_by(DetectionRun.started_at.desc(),DetectionRun.id.desc())).all(); return render_template("detection/runs.html",case=case,runs=items)
@detection.get("/detection/runs/<int:run_id>")
def run_detail(run_id):
    r=get(DetectionRun,run_id,"detection run"); return render_findings(r.case,r)
@detection.get("/findings/<int:finding_id>")
def finding_detail(finding_id):
    f=get(ForensicFinding,finding_id,"finding"); ai_runs=db.session.scalars(db.select(AIAnalysisRun).where(AIAnalysisRun.finding_id==f.id).order_by(AIAnalysisRun.created_at.desc())).all(); return render_template("detection/finding_detail.html",finding=f,status_form=StatusForm(status=f.status,reviewed_by=f.reviewed_by or ""),note_form=NoteForm(note=f.investigator_note or ""),conclusion_form=ConclusionForm(conclusion=f.investigator_conclusion or ""),action_form=ActionForm(),ai_runs=ai_runs,ai_configured=ai_configured())
@detection.post("/findings/<int:finding_id>/status")
def status(finding_id):
    f=get(ForensicFinding,finding_id,"finding"); form=StatusForm()
    if form.validate_on_submit(): f.status=form.status.data; f.reviewed_by=" ".join((form.reviewed_by.data or "Local Investigator").split()); f.reviewed_at=datetime.now(timezone.utc); db.session.commit(); flash("Investigator decision updated.","success")
    else:flash("Select a valid finding status.","error")
    return redirect(url_for("detection.finding_detail",finding_id=f.id))
def update_text(finding_id,form,attr,label):
    f=get(ForensicFinding,finding_id,"finding")
    if form.validate_on_submit(): setattr(f,attr," ".join((getattr(form,attr.replace('investigator_','')).data or "").split()) or None); db.session.commit(); flash(f"{label} updated.","success")
    else:flash(f"{label} is too long.","error")
    return redirect(url_for("detection.finding_detail",finding_id=f.id))
@detection.post("/findings/<int:finding_id>/note")
def note(finding_id):return update_text(finding_id,NoteForm(),"investigator_note","Investigator note")
@detection.post("/findings/<int:finding_id>/conclusion")
def conclusion(finding_id):return update_text(finding_id,ConclusionForm(),"investigator_conclusion","Investigator conclusion")
@detection.post("/findings/<int:finding_id>/bookmark")
def bookmark(finding_id):
    f=get(ForensicFinding,finding_id,"finding")
    if ActionForm().validate_on_submit():f.is_bookmarked=not f.is_bookmarked;db.session.commit()
    return redirect(url_for("detection.finding_detail",finding_id=f.id))
@detection.get("/detection/rules")
def rules():
    allowed = case_scope_statement(current_user).with_only_columns(Case.id).order_by(None)
    statement = db.select(ForensicFinding).join(DetectionRun).where(
        ForensicFinding.case_id.in_(allowed), DetectionRun.is_current.is_(True))
    severity = request.args.get('severity', '')
    status_filter = request.args.get('status', '')
    if severity in FINDING_SEVERITIES:
        statement = statement.where(ForensicFinding.severity == severity)
    else:
        severity = ''
    if status_filter in FINDING_STATUSES:
        statement = statement.where(ForensicFinding.status == status_filter)
    else:
        status_filter = ''
    page = db.paginate(statement.options(joinedload(ForensicFinding.case)).order_by(
        ForensicFinding.created_at.desc(), ForensicFinding.id.desc()),
        page=request.args.get('page', 1, type=int), per_page=25, max_per_page=25, error_out=False)
    return render_template('detection/rules.html', rules=enabled_rules(), page=page,
        severity=severity, status_filter=status_filter, severities=FINDING_SEVERITIES, statuses=FINDING_STATUSES)
@detection.get("/cases/<int:case_id>/findings/export.csv")
def export(case_id):
    case=get(Case,case_id,"case"); run=latest_successful_run(case.id)
    if not run:abort(404)
    response=make_response(findings_csv(run));response.headers["Content-Type"]="text/csv; charset=utf-8";response.headers["Content-Disposition"]=f'attachment; filename="{case.case_number}_findings.csv"';return response
