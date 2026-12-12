"""Disposable loopback-only visual QA instance; never opens the user's DB.

Run explicitly with python -B -m tools.phase1_ui_smoke. Stop with Ctrl+C.
The displayed credentials belong ONLY to its new synthetic temporary database.
"""
from pathlib import Path
from datetime import datetime, timezone
import json
import secrets
import tempfile


def build():
    from app import create_app
    from app.extensions import db
    from app.models import ConnectedInvestigation, ReportGenerationRun, User
    from app.demo import setup_demo
    directory=Path(tempfile.mkdtemp(prefix="medforensics-phase1-ui-"))
    application=create_app({"TESTING":True,"SECRET_KEY":secrets.token_hex(32),"WTF_CSRF_ENABLED":True,
        "SQLALCHEMY_DATABASE_URI":f"sqlite:///{(directory/'visual.db').as_posix()}",
        "UPLOAD_FOLDER":str(directory/"uploads"),"RATELIMIT_ENABLED":False})
    password=secrets.token_urlsafe(24)
    with application.app_context():
        db.create_all()
        user=User(username="visual-tester",display_name="Synthetic UI Tester",role="Administrator",is_active=True)
        user.set_password(password); db.session.add(user); db.session.commit()
        result=setup_demo(user,complete=True,with_fake_ai=True)
        case=result["case"]
        case.title="Meridian Authentication Incident — Connected Workflow Demo"
        case.incident_type="Authentication Anomaly"
        report=db.session.scalar(db.select(ReportGenerationRun).where(
            ReportGenerationRun.case_id == case.id
        ).order_by(ReportGenerationRun.id.desc()))
        now=datetime.now(timezone.utc)
        connected=ConnectedInvestigation(
            investigation_reference="INV-2026-0001",
            case_id=case.id,
            application_name="Meridian Digital Hospital",
            application_url="http://127.0.0.1:5088",
            connection_type="CONNECTED_APPLICATION",
            connection_status="CONNECTED",
            connector_provider="meridian",
            connector_checked_at=now,
            authorization_confirmed=True,
            authorization_confirmed_by=user.username,
            authorization_confirmed_at=now,
            analysis_status="COMPLETED_WITH_WARNINGS",
            analysis_started_at=now,
            analysis_completed_at=now,
            source_run_reference="SIM-2026-0001",
            tool_status_json=json.dumps({
                "autopsy":{"status":"DESKTOP REVIEW REQUIRED","detail":"Authorized handoff prepared."},
                "volatility3":{"status":"NEEDS EVIDENCE","detail":"No memory image supplied."},
                "tshark":{"status":"COMPLETED","detail":"Captured network analysis retained."},
                "wireshark":{"status":"READY","detail":"Desktop companion available."},
                "yara":{"status":"COMPLETED","detail":"Pattern scan result retained."},
                "exiftool":{"status":"COMPLETED","detail":"Metadata result retained."},
            }),
            assessment_text="Persisted synthetic evidence supports the bounded authentication assessment and requires human review.",
            human_review_state="SUPPORTED",
            human_review_note="Synthetic QA review supports the bounded assessment.",
            reviewed_by_user_id=user.id,
            reviewer_snapshot=user.display_name,
            reviewed_at=now,
            report_run_id=report.id if report else None,
        )
        db.session.add(connected)
        db.session.commit()
        print(f"Synthetic QA database: {directory}; case: {result['case'].id}",flush=True)
    print(f"Temporary QA sign-in: visual-tester / {password}",flush=True)
    return application


if __name__=="__main__":
    build().run(host="127.0.0.1",port=5099,debug=False,use_reloader=False)
