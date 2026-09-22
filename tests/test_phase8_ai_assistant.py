from app.extensions import db
from app.models import Case,Evidence,NormalizedEvent,AIAnalysisRun,AIInsight,AIReferenceLink
from app.ai_assistant.context_builder import build_context
from app.ai_assistant.provider import FakeAIProvider
from app.ai_assistant.redaction import redact
from app.ai_assistant.services import generate_reference,is_stale,run_ai
from app.ai_assistant.snapshot import snapshot_hash

def seed(app):
 with app.app_context():
  c=Case(case_number="MF-2026-9801",title="AI Synthetic",hospital_name="Meridian Care Hospital",incident_type="Other",status="Open",priority="Low",description="token=secret-value analyst@example.com");db.session.add(c);db.session.flush()
  e=Evidence(evidence_number="EV-2026-9801",case_id=c.id,original_filename="synthetic.txt",stored_filename="private-storage.txt",file_extension=".txt",mime_type="text/plain",file_size=1,sha256_hash="a"*64,evidence_type="Other",integrity_status="Verified");db.session.add(e);db.session.flush()
  n=NormalizedEvent(event_number="EN-2026-980001",case_id=c.id,evidence_id=e.id,event_category="Other",severity="Low",description="Synthetic event",raw_reference="line 1",parser_name="Test",parser_version="1",confidence=.8);db.session.add(n);db.session.commit();return c.id
def test_context_redaction_snapshot_provider_and_models(app):
 cid=seed(app)
 with app.app_context():
  case=db.session.get(Case,cid);ctx,warnings,applied=build_context(case);assert ctx["case"]["case_number"]==case.case_number and "stored_filename" not in str(ctx) and "secret-value" not in str(ctx) and applied
  assert snapshot_hash(ctx)==snapshot_hash(ctx);a,b=generate_reference(),generate_reference();assert a!=b
  run=run_ai(case,"Case Brief",FakeAIProvider());assert run.insights and run.insights[0].references and run.status=="Completed With Warnings" and not is_stale(run)
  case.title="Changed";db.session.commit();assert is_stale(run)
def test_ai_disabled_routes_and_fake_generation(app,client):
 cid=seed(app);app.extensions["ai_provider"]=FakeAIProvider()
 assert client.get("/ai/status").status_code==200 and b"API_KEY" not in client.get("/ai/status").data
 assert client.get(f"/cases/{cid}/ai").status_code==200
 assert client.get(f"/cases/{cid}/ai/case-brief").status_code in (404,405)
 client.post(f"/cases/{cid}/ai/case-brief")
 with app.app_context():rid=db.session.scalar(db.select(AIAnalysisRun.id))
 assert client.get(f"/ai/runs/{rid}").status_code==200 and client.get(f"/cases/{cid}/ai/runs").status_code==200 and client.get("/ai/runs/999999").status_code==404
def test_redaction_and_fake_failure_are_offline():
 text,applied=redact("password=hunter2 user@example.com");assert applied and "hunter2" not in text and "example.com" not in text
