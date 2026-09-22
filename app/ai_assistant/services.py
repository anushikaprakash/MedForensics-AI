import json,time
from datetime import datetime,timezone
from sqlalchemy import text
from flask import current_app
from app.extensions import db
from app.models import AIAnalysisRun,AIInsight,AIReferenceLink
from .context_builder import build_context
from .grounding import validate
from .prompts import PROMPT_VERSIONS
from .snapshot import snapshot_hash
from .schemas import AIResponse
class AIServiceError(RuntimeError):pass
def generate_reference():
 y=datetime.now(timezone.utc).year;n=db.session.execute(text("INSERT INTO ai_analysis_run_sequences(year,last_number) VALUES(:y,1) ON CONFLICT(year) DO UPDATE SET last_number=last_number+1 RETURNING last_number"),{"y":y}).scalar_one();return f"AI-{y}-{n:04d}"
def configured():
 c=current_app.config
 if not c["AI_ENABLED"]:return False,"AI assistance is not configured. All deterministic forensic features remain available."
 if not c["OPENAI_API_KEY"]:return False,"OPENAI_API_KEY is missing."
 if not c["OPENAI_MODEL"]:return False,"OPENAI_MODEL is missing."
 return True,"Configured"
def run_ai(case,task,provider,question=None,finding=None):
 if task not in PROMPT_VERSIONS:raise AIServiceError("Unsupported AI task.")
 context,warnings,redaction_applied=build_context(case)
 if redaction_applied:warnings.append("Privacy redaction was applied before provider transmission.")
 snap=snapshot_hash(context);run=AIAnalysisRun(run_reference=generate_reference(),case_id=case.id,finding_id=finding.id if finding else None,task_type=task,provider_name=provider.get_provider_name(),model_name=provider.get_model_name(),prompt_version=PROMPT_VERSIONS[task],source_snapshot_hash=snap,question=question);db.session.add(run);db.session.commit();start=time.perf_counter()
 try:
  result=None
  for attempt in range(2):
   candidate=provider.generate(task,context,question)
   try:
    validated=AIResponse.model_validate(candidate).model_dump()
   except Exception:
    if attempt==0:continue
    raise AIServiceError("AI response did not match the required structured format.")
   result={**candidate,**validated};break
  refs=result.get("source_references",[]);ok,links=validate(case.id,refs,context)
  if not ok:run.status="Rejected by Grounding Validation";run.error_count=1;run.error_summary="The provider returned invalid or out-of-context source references.";run.completed_at=datetime.now(timezone.utc);db.session.commit();raise AIServiceError("AI response was rejected by grounding validation.")
  grounding="Fully Grounded" if refs else "Insufficient Evidence"
  insight=AIInsight(ai_analysis_run_id=run.id,insight_type=task,title=result.get("title",task),summary=result.get("summary") or result.get("answer") or "Insufficient evidence to determine.",detailed_analysis=result.get("detailed_analysis"),evidence_gaps=json.dumps(result.get("evidence_gaps",[])),recommended_next_steps=json.dumps(result.get("recommended_next_steps",[])),suggested_questions=json.dumps(result.get("suggested_questions",[])),limitations=json.dumps(result.get("limitations",[])),answer_text=result.get("answer"),grounding_status=grounding);db.session.add(insight);db.session.flush()
  for typ,rid,label in links:db.session.add(AIReferenceLink(ai_insight_id=insight.id,reference_type=typ,reference_id=rid,reference_label=label,support_role="Direct Support"))
  usage=result.get("usage",{});run.response_id=result.get("response_id");run.input_tokens=usage.get("input_tokens");run.output_tokens=usage.get("output_tokens");run.total_tokens=usage.get("total_tokens");run.latency_ms=int((time.perf_counter()-start)*1000);run.warning_count=len(warnings);run.warning_summary="\n".join(warnings) or None;run.status="Completed With Warnings" if warnings else "Completed";run.completed_at=datetime.now(timezone.utc);db.session.commit();return run
 except AIServiceError:raise
 except Exception as e:
  db.session.rollback();run=db.session.get(AIAnalysisRun,run.id);run.status="Failed";run.error_count=1;run.error_summary="AI provider request failed safely.";run.completed_at=datetime.now(timezone.utc);db.session.commit();raise AIServiceError("AI assistance is temporarily unavailable.") from e
def is_stale(run):
 context,_,_=build_context(run.case);return snapshot_hash(context)!=run.source_snapshot_hash
