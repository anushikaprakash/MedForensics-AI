from flask import abort,flash,redirect,render_template,request,url_for,current_app
from app.extensions import db
from app.models import AIAnalysisRun,Case,ForensicFinding
from flask_login import current_user
from app.security.permissions import case_scope_statement
from . import ai_assistant
from .openai_provider import OpenAIProvider
from .services import AIServiceError,configured,is_stale,run_ai
from .validators import ActionForm,QuestionForm,safe_question
def get(model,id,label):
 x=db.session.get(model,id)
 if not x:flash(f"The requested {label} could not be found.","error");abort(404)
 return x
def provider():return current_app.extensions.get("ai_provider") or OpenAIProvider()
@ai_assistant.get("/cases/<int:case_id>/ai")
def overview(case_id):
 case=get(Case,case_id,"case");runs=db.session.scalars(db.select(AIAnalysisRun).where(AIAnalysisRun.case_id==case.id).order_by(AIAnalysisRun.created_at.desc())).all();return render_template("ai_assistant/overview.html",case=case,runs=runs,configured=configured(),action_form=ActionForm(),question_form=QuestionForm())
def execute(case_id,task,question=None,finding=None):
 case=get(Case,case_id,"case")
 try:r=run_ai(case,task,provider(),question,finding)
 except AIServiceError as e:flash(str(e),"error");return redirect(url_for("ai_assistant.overview",case_id=case.id))
 return redirect(url_for("ai_assistant.run_detail",run_id=r.id))
for suffix,task in (("case-brief","Case Brief"),("timeline-narrative","Timeline Narrative"),("evidence-gaps","Evidence Gap Review"),("investigation-questions","Investigation Questions")):
 ai_assistant.add_url_rule(f"/cases/<int:case_id>/ai/{suffix}",endpoint=suffix.replace('-','_'),view_func=lambda case_id,t=task:execute(case_id,t),methods=["POST"])
@ai_assistant.post("/cases/<int:case_id>/ai/ask")
def ask(case_id):
 form=QuestionForm()
 if not form.validate_on_submit() or not safe_question(form.question.data):flash("Enter a safe question of 500 characters or fewer.","error");return redirect(url_for("ai_assistant.overview",case_id=case_id))
 return execute(case_id,"Case Question"," ".join(form.question.data.split()))
@ai_assistant.post("/findings/<int:finding_id>/ai/explain")
def explain(finding_id):f=get(ForensicFinding,finding_id,"finding");return execute(f.case_id,"Finding Explanation",finding=f)
@ai_assistant.get("/ai/runs/<int:run_id>")
def run_detail(run_id):
 run=get(AIAnalysisRun,run_id,"AI run");return render_template("ai_assistant/run_detail.html",run=run,stale=is_stale(run))
@ai_assistant.get("/cases/<int:case_id>/ai/runs")
def runs(case_id):
 case=get(Case,case_id,"case");runs=db.session.scalars(db.select(AIAnalysisRun).where(AIAnalysisRun.case_id==case.id).order_by(AIAnalysisRun.created_at.desc())).all();return render_template("ai_assistant/runs.html",case=case,runs=[(r,is_stale(r)) for r in runs])
@ai_assistant.get("/ai/status")
def status():
 scope=case_scope_statement(current_user,include_research=True).with_only_columns(Case.id)
 if current_user.role != "Administrator" and db.session.scalar(scope.limit(1)) is None:
  abort(404)
 statement=db.select(AIAnalysisRun).where(AIAnalysisRun.case_id.in_(scope))
 last_ok=db.session.scalar(statement.where(AIAnalysisRun.status.in_(("Completed","Completed With Warnings"))).order_by(AIAnalysisRun.id.desc()))
 last_fail=db.session.scalar(statement.where(AIAnalysisRun.status=="Failed").order_by(AIAnalysisRun.id.desc()))
 ok,msg=configured()
 return render_template("ai_assistant/status.html",enabled=current_app.config["AI_ENABLED"],configured=ok,message=msg,provider="OpenAI",model=current_app.config["OPENAI_MODEL"] or "Not configured",last_ok=last_ok,last_fail=last_fail)
