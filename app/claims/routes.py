from flask import abort,flash,make_response,redirect,render_template,request,url_for,current_app
from sqlalchemy import or_
from app.extensions import db
from app.models import AIAnalysisRun,Claim,Case,VerificationRecordLink,VerificationRun
from app.ai_assistant.openai_provider import OpenAIProvider
from app.ai_assistant.services import AIServiceError,configured,run_ai
from . import claims
from .constants import CLAIM_STATUSES,CLAIM_TYPES,INVESTIGATOR_DECISIONS,SYSTEM_RESULTS,DISCLAIMER
from .exporters import claims_csv
from .services import ClaimServiceError,add_manual_link,create_claim,latest_run,review_run,run_verification,update_claim
from .snapshot import is_stale
from .validators import ActionForm,ClaimForm,ManualLinkForm,ReviewForm

def get(model,id,label):
    obj=db.session.get(model,id)
    if not obj:flash(f"The requested {label} could not be found.","error");abort(404)
    return obj
def errors(form):
    for messages in form.errors.values():
        for message in messages:flash(message,"error")

@claims.get("/cases/<int:case_id>/claims")
def list_claims(case_id):
    case=get(Case,case_id,"case");search=request.args.get("search","").strip()[:150];claim_type=request.args.get("claim_type","");status=request.args.get("status","");result=request.args.get("result","");decision=request.args.get("decision","");snapshot=request.args.get("snapshot","");sort=request.args.get("sort","newest");stmt=db.select(Claim).where(Claim.case_id==case.id)
    if search:stmt=stmt.where(or_(Claim.claim_number.ilike(f"%{search}%"),Claim.claim_text.ilike(f"%{search}%"),Claim.submitted_by.ilike(f"%{search}%"),Claim.claim_source.ilike(f"%{search}%")))
    if claim_type in CLAIM_TYPES:stmt=stmt.where(Claim.claim_type==claim_type)
    if status in CLAIM_STATUSES:stmt=stmt.where(Claim.status==status)
    items=db.session.scalars(stmt.order_by(Claim.created_at.desc())).all()
    rows=[(c,latest_run(c)) for c in items];rows=[(c,r) for c,r in rows if not result or (r and r.system_result==result)]
    if decision:rows=[(c,r) for c,r in rows if r and r.reviews and r.reviews[0].investigator_decision==decision]
    decorated=[(c,r,is_stale(r) if r else False) for c,r in rows]
    if snapshot in ("current","stale"):decorated=[row for row in decorated if row[2]==(snapshot=="stale")]
    if sort in ("highest","lowest"):decorated.sort(key=lambda row:row[1].overall_confidence if row[1] else -1,reverse=sort=="highest")
    elif sort=="oldest":decorated.reverse()
    elif sort=="latest_verification":decorated.sort(key=lambda row:row[1].completed_at if row[1] and row[1].completed_at else row[0].created_at,reverse=True)
    return render_template("claims/list.html",case=case,rows=decorated,types=CLAIM_TYPES,statuses=CLAIM_STATUSES,results=SYSTEM_RESULTS,decisions=INVESTIGATOR_DECISIONS,search=search,selected_type=claim_type,selected_status=status,selected_result=result,selected_decision=decision,selected_snapshot=snapshot,selected_sort=sort,disclaimer=DISCLAIMER)

@claims.route("/cases/<int:case_id>/claims/new",methods=["GET","POST"])
def create(case_id):
    case=get(Case,case_id,"case");form=ClaimForm(submitted_by=case.investigator_name or "Local Investigator",status="Ready for Verification")
    if form.validate_on_submit():
        try:claim=create_claim(case,form.claim_text.data,form.claim_type.data,form.submitted_by.data,form.claim_source.data,form.status.data)
        except ClaimServiceError as e:flash(str(e),"error")
        else:flash(f"Claim {claim.claim_number} created.","success");return redirect(url_for("claims.detail",claim_id=claim.id))
    elif request.method=="POST":errors(form)
    return render_template("claims/create.html",case=case,form=form,disclaimer=DISCLAIMER)

@claims.get("/claims/<int:claim_id>")
def detail(claim_id):
    claim=get(Claim,claim_id,"claim");run=latest_run(claim);return render_template("claims/detail.html",claim=claim,run=run,stale=is_stale(run) if run else False,action_form=ActionForm(),link_form=ManualLinkForm(added_by=claim.submitted_by),disclaimer=DISCLAIMER)

@claims.route("/claims/<int:claim_id>/edit",methods=["GET","POST"])
def edit(claim_id):
    claim=get(Claim,claim_id,"claim");form=ClaimForm(obj=claim)
    if form.validate_on_submit():
        try:update_claim(claim,claim_text=form.claim_text.data,claim_type=form.claim_type.data,submitted_by=form.submitted_by.data,claim_source=form.claim_source.data,status=form.status.data)
        except ClaimServiceError as e:flash(str(e),"error")
        else:flash("Claim updated; earlier verifications may now be stale.","success");return redirect(url_for("claims.detail",claim_id=claim.id))
    return render_template("claims/create.html",case=claim.case,claim=claim,form=form,disclaimer=DISCLAIMER)

@claims.post("/claims/<int:claim_id>/verify")
def verify_claim_route(claim_id):
    claim=get(Claim,claim_id,"claim")
    if not ActionForm().validate_on_submit():flash("Invalid verification request.","error")
    else:
        try:run=run_verification(claim)
        except ClaimServiceError as e:flash(str(e),"error")
        else:return redirect(url_for("claims.verification_detail",run_id=run.id))
    return redirect(url_for("claims.detail",claim_id=claim.id))

@claims.get("/claims/<int:claim_id>/verification-runs")
def runs(claim_id):
    claim=get(Claim,claim_id,"claim");return render_template("claims/verification_runs.html",claim=claim,runs=[(r,is_stale(r)) for r in claim.verification_runs],disclaimer=DISCLAIMER)
@claims.get("/verification-runs/<int:run_id>")
def verification_detail(run_id):
    run=get(VerificationRun,run_id,"verification run");ai_runs=db.session.scalars(db.select(AIAnalysisRun).where(AIAnalysisRun.case_id==run.case_id,AIAnalysisRun.question.contains(run.run_reference)).order_by(AIAnalysisRun.created_at.desc())).all();return render_template("claims/verification_detail.html",run=run,stale=is_stale(run),review_form=ReviewForm(reviewed_by=run.claim.submitted_by),action_form=ActionForm(),ai_configured=configured(),ai_runs=ai_runs,disclaimer=DISCLAIMER)

@claims.post("/claims/<int:claim_id>/links")
def add_link(claim_id):
    claim=get(Claim,claim_id,"claim");form=ManualLinkForm()
    if form.validate_on_submit():
        try:add_manual_link(claim,form.reference_type.data,form.reference_id.data,form.relationship.data,form.added_by.data)
        except ClaimServiceError as e:flash(str(e),"error")
        else:flash("Manual record link added; re-run verification to include it in a new result.","success")
    else:errors(form)
    return redirect(url_for("claims.detail",claim_id=claim.id))
@claims.post("/claims/<int:claim_id>/links/<int:link_id>/delete")
def delete_link(claim_id,link_id):
    claim=get(Claim,claim_id,"claim");link=get(VerificationRecordLink,link_id,"record link")
    if link.verification_run.claim_id!=claim.id or not link.manually_added:abort(404)
    if ActionForm().validate_on_submit():db.session.delete(link);db.session.commit();flash("Manual link removed.","success")
    return redirect(url_for("claims.detail",claim_id=claim.id))
@claims.post("/verification-runs/<int:run_id>/review")
def review(run_id):
    run=get(VerificationRun,run_id,"verification run");form=ReviewForm()
    if form.validate_on_submit():review_run(run,form.investigator_decision.data,form.reviewed_by.data,form.review_note.data,form.final_conclusion.data);flash("Investigator review recorded separately from the system result.","success")
    else:errors(form)
    return redirect(url_for("claims.verification_detail",run_id=run.id))
@claims.post("/verification-runs/<int:run_id>/ai/explain")
def ai_explain(run_id):
    run=get(VerificationRun,run_id,"verification run")
    if not ActionForm().validate_on_submit():abort(400)
    provider=current_app.extensions.get("ai_provider") or OpenAIProvider();question=f"Explain deterministic verification {run.run_reference}: {run.system_result}. Do not change scores or result. {run.result_explanation}"
    try:ai_run=run_ai(run.case,"Case Question",provider,question)
    except AIServiceError as e:flash(str(e),"error")
    else:flash("Grounded AI explanation created without changing the verification result.","success");return redirect(url_for("ai_assistant.run_detail",run_id=ai_run.id))
    return redirect(url_for("claims.verification_detail",run_id=run.id))
@claims.get("/cases/<int:case_id>/claims/export.csv")
def export(case_id):
    case=get(Case,case_id,"case");items=db.session.scalars(db.select(Claim).where(Claim.case_id==case.id).order_by(Claim.id)).all()
    if not items:flash("No claims are available to export.","error");return redirect(url_for("claims.list_claims",case_id=case.id))
    response=make_response(claims_csv(case,items));response.headers["Content-Type"]="text/csv; charset=utf-8";response.headers["Content-Disposition"]=f'attachment; filename="{case.case_number}_claim_verification.csv"';return response
@claims.post("/claims/<int:claim_id>/delete")
def delete(claim_id):
    claim=get(Claim,claim_id,"claim");case_id=claim.case_id
    if ActionForm().validate_on_submit():db.session.delete(claim);db.session.commit();flash("Claim and its derived verification history were deleted; forensic source records were unchanged.","success")
    return redirect(url_for("claims.list_claims",case_id=case_id))
