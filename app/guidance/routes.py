"""Read-only guided investigation routes; all inherit central authentication."""
from flask import abort, current_app, g, redirect, render_template, request, url_for
from flask_login import current_user
from app.extensions import db
from app.models import (
    Case, ConnectedInvestigation, DetectionRun, Evidence, ForensicFinding, ForensicToolRun, MFAIAnalysisRun,
    MeridianPackageImport, NormalizedEvent, ReportGenerationRun, TimelineRun, utc_now,
)
from app.security.permissions import can_read_case
from app.mfai.history import training_history
from app.mfai.services import availability
from . import guidance
from .registry import CASE_ENDPOINTS, feature_rows
from .services import WORKSPACE, progress, selected_case, tool_cards


FLOW = (
 ('Hospital / Meridian produces events','Create controlled synthetic source activity and receive it through authenticated monitoring.','Investigations need a known source and explicit synthetic boundary.','monitoring.live'),
 ('Evidence enters MedForensics','Upload files or import a Meridian package.','A case keeps one investigation and its access rules together.','evidence.list_evidence'),
 ('Evidence is preserved and hashed','Open evidence and select Verify Integrity.','SHA-256 detects changes to the preserved bytes.','evidence.list_evidence'),
 ('Parsers create normalized events','Select Parse Evidence on supported CSV, JSON, TXT or LOG files.','Shared fields let events from different sources be compared.','events.case_events'),
 ('Timeline is reconstructed','Build the timeline after parsing.','Chronology exposes relationships and unresolved timestamps.','timeline.detail'),
 ('Deterministic detection runs','Run Detection and inspect each rule finding.','Explicit rules provide traceable reasons and source references.','detection.findings'),
 ('MFAI analyzes events','Select Analyze Event or Analyze Eligible Case Events.','Seven class scores help prioritize investigator review.','events.mfai_insights'),
 ('Forensic tools analyze compatible evidence','Choose preserved evidence and a specialist tool.','Packet, memory, file and metadata tools answer different questions.','forensic_tools.case_tools'),
 ('Investigator reviews everything','Review findings, AI results and claims against evidence.','A suggestion requires an accountable human interpretation.','claims.list_claims'),
 ('Report is generated','Configure a report and include the relevant stored results.','The report carries conclusions, source references and integrity metadata.','reports.list_reports'),
)


def _meridian_destination():
    """Return the operator-controlled Meridian URL without accepting request input."""
    from urllib.parse import urlsplit
    destination = current_app.config.get('MERIDIAN_BASE_URL', '')
    if not destination and current_app.config.get('ENVIRONMENT_NAME') != 'production':
        destination = 'http://127.0.0.1:5088/'
    parsed = urlsplit(destination)
    if parsed.scheme not in ('http', 'https') or not parsed.hostname or parsed.username or parsed.password:
        return None
    return destination


def _meridian_status(destination):
    """Probe only the bounded local demo host; never turn this into a general URL fetcher."""
    if not destination:
        return 'UNAVAILABLE'
    from urllib.parse import urlsplit
    parsed = urlsplit(destination)
    if parsed.hostname not in {'127.0.0.1', 'localhost', '::1'}:
        return 'CONFIGURED'
    try:
        from urllib.request import urlopen
        with urlopen(destination, timeout=0.45) as response:
            return 'AVAILABLE' if response.status < 500 else 'UNAVAILABLE'
    except Exception:
        return 'UNAVAILABLE'


def _focus_records():
    """Resolve one provenance-linked Meridian-to-report demonstration chain."""
    package = db.session.scalar(db.select(MeridianPackageImport).where(
        MeridianPackageImport.source_run_reference == 'SIM-2026-0011',
        MeridianPackageImport.status == 'COMPLETE',
        MeridianPackageImport.imported_count == MeridianPackageImport.artifact_count,
    ).order_by(MeridianPackageImport.id.desc()))
    case = package.case if package else None
    if case is not None and not can_read_case(current_user, case.id):
        abort(404)
    mfai = db.session.scalar(db.select(MFAIAnalysisRun).where(
        MFAIAnalysisRun.case_id == getattr(case, 'id', None),
        MFAIAnalysisRun.status == 'Completed',
    ).order_by(MFAIAnalysisRun.id.desc())) if case else None
    evidence = db.session.get(Evidence, mfai.evidence_id) if mfai else None
    timeline = db.session.scalar(db.select(TimelineRun).where(
        TimelineRun.case_id == getattr(case, 'id', None),
        TimelineRun.status.in_(('Completed', 'Completed With Warnings')),
    ).order_by(TimelineRun.is_current.desc(), TimelineRun.id.desc())) if case else None
    finding = db.session.scalar(db.select(ForensicFinding).join(
        DetectionRun, ForensicFinding.detection_run_id == DetectionRun.id
    ).where(
        ForensicFinding.case_id == getattr(case, 'id', None),
        ForensicFinding.category == 'Authentication',
        DetectionRun.is_current.is_(True),
    ).order_by(ForensicFinding.id.desc())) if case else None
    if finding is None and case:
        finding = db.session.scalar(db.select(ForensicFinding).join(
            DetectionRun, ForensicFinding.detection_run_id == DetectionRun.id
        ).where(
            ForensicFinding.case_id == case.id,
            DetectionRun.is_current.is_(True),
        ).order_by(ForensicFinding.id.desc()))
    tool_run = db.session.scalar(db.select(ForensicToolRun).where(
        ForensicToolRun.case_id == getattr(case, 'id', None),
        ForensicToolRun.status.in_(('Completed', 'Completed With Warnings')),
        ForensicToolRun.actual_execution.is_(True),
    ).order_by(ForensicToolRun.id.desc())) if case else None
    report = db.session.scalar(db.select(ReportGenerationRun).where(
        ReportGenerationRun.case_id == getattr(case, 'id', None),
        ReportGenerationRun.status.in_(('Completed', 'Completed With Warnings')),
        ReportGenerationRun.pdf_integrity_status == 'Verified',
    ).order_by(ReportGenerationRun.id.desc())) if case else None
    event_count = db.session.scalar(db.select(db.func.count(NormalizedEvent.id)).where(
        NormalizedEvent.case_id == getattr(case, 'id', None)
    )) if case else 0
    meridian_url = _meridian_destination()
    model_state = availability()
    from app.reports.snapshot import is_stale
    ready = bool(
        package and case and evidence and evidence.integrity_status == 'Verified'
        and timeline and finding and mfai and tool_run and report and not is_stale(report)
    )
    return dict(
        package=package, case=case, evidence=evidence, timeline=timeline, finding=finding, mfai=mfai,
        tool_run=tool_run, report=report, event_count=event_count or 0,
        meridian_url=meridian_url, meridian_status=_meridian_status(meridian_url),
        model=model_state, ready=ready,
    )


def flow_rows(case):
    rows = []
    states = progress(case) if case else None
    keys = ('case','evidence','integrity','events','timeline','detection','mfai','tools','review','report')
    for i, (title, what, why, endpoint) in enumerate(FLOW):
        case_scoped = endpoint in CASE_ENDPOINTS or endpoint == 'forensic_tools.case_tools'
        url = url_for(endpoint, case_id=case.id) if case and case_scoped else url_for('guidance.choose_case', destination=endpoint) if case_scoped else url_for(endpoint)
        stage = next((s for s in states['steps'] if s['key'] == keys[i]), None) if states else None
        status = stage['state'] if stage else 'Choose a case to see progress'
        if i == 0: status = 'Separate source application; authenticated synthetic collector'
        if i == 6:
            state = availability()
            status = state['status'] + ' · ' + status
        rows.append(dict(title=title, what=what, why=why, url=url, status=status))
    return rows


@guidance.get('/how-it-works')
def how():
    case, cases = selected_case()
    return render_template('guidance/flow.html', title='How MedForensics Works', case=case, cases=cases, steps=flow_rows(case), demo=False)


@guidance.get('/feature-status')
def features():
    case, cases = selected_case()
    return render_template('guidance/features.html', case=case, cases=cases, features=feature_rows(case), tools=tool_cards(), model=availability(), checked=utc_now())


@guidance.get('/model-information')
def model():
    return render_template('guidance/model.html', history=training_history(), state=availability(), training=False)


@guidance.get('/training-history')
def training():
    return render_template('guidance/model.html', history=training_history(), state=availability(), training=True)


@guidance.get('/meridian-workflow')
def meridian():
    return render_template('guidance/meridian.html', meridian_url=_meridian_destination())


@guidance.get('/focus')
def focus():
    if current_user.role != 'Administrator':
        abort(403)
    records = _focus_records()
    records['connected'] = db.session.scalar(db.select(ConnectedInvestigation)
        .order_by(ConnectedInvestigation.updated_at.desc(), ConnectedInvestigation.id.desc()))
    return render_template('guidance/focus.html', **records)


@guidance.get('/focus/investigation')
def focus_investigation():
    if current_user.role != 'Administrator':
        abort(403)
    return render_template('guidance/focus_investigation.html', **_focus_records())


@guidance.get('/focus/hospital')
def focus_hospital():
    if current_user.role != 'Administrator':
        abort(403)
    destination = _meridian_destination()
    if not destination:
        return redirect(url_for('guidance.focus'))
    return redirect(destination)


@guidance.get('/focus/ai')
def focus_ai():
    if current_user.role != 'Administrator':
        abort(403)
    record = _focus_records()['mfai']
    return redirect(url_for('events.mfai_result', mfai_run_id=record.id)) if record else redirect(url_for('guidance.focus'))


@guidance.get('/focus/report')
def focus_report():
    if current_user.role != 'Administrator':
        abort(403)
    record = _focus_records()['report']
    return redirect(url_for('reports.detail', run_id=record.id)) if record else redirect(url_for('guidance.focus'))


@guidance.get('/demonstration')
def demonstration():
    case, cases = selected_case()
    steps = flow_rows(case)
    steps.insert(1, dict(title='Export evidence from Meridian / review live incidents', what='Use the authenticated collector for continuous telemetry or export a completed evidence package.', why='Both paths keep Meridian separate and preserve a source-controlled boundary.', url=url_for('monitoring.incidents'), status='Live monitoring workflow; no automatic case by default'))
    return render_template('guidance/flow.html', title='Demonstration Mode', case=case, cases=cases, steps=steps, demo=True, progress=progress(case) if case else None)


@guidance.get('/professor-demo')
def professor_demo():
    """Read-only shortcuts to verified records prepared for the local viva."""
    if current_user.role != 'Administrator':
        abort(403)
    records = _focus_records()
    case, mfai, evidence = records['case'], records['mfai'], records['evidence']
    finding, tool_run, report = records['finding'], records['tool_run'], records['report']
    meridian_url = records['meridian_url']
    shortcuts = [
        ('OPEN DEMO CASE', url_for('cases.detail', case_id=case.id) if case else None, False),
        ('SHOW EVIDENCE INTEGRITY', url_for('evidence.detail', evidence_id=evidence.id) if evidence else None, False),
        ('SHOW TIMELINE', url_for('timeline.detail', case_id=case.id) if case else None, False),
        ('SHOW THREAT DETECTION', url_for('detection.finding_detail', finding_id=finding.id) if finding else None, False),
        ('SHOW MFAI ANALYSIS', url_for('events.mfai_result', mfai_run_id=mfai.id) if mfai else None, False),
        ('SHOW TRAINING HISTORY', url_for('guidance.training'), False),
        ('SHOW FORENSIC TOOL RESULT', url_for('forensic_tools.run_detail', run_id=tool_run.id) if tool_run else None, False),
        ('SHOW FINAL REPORT', url_for('reports.detail', run_id=report.id) if report else None, False),
        ('OPEN MERIDIAN', meridian_url, True),
    ]
    return render_template('guidance/professor_demo.html', shortcuts=shortcuts)


@guidance.get('/choose-case')
def choose_case():
    destination = request.args.get('destination', 'cases.detail')
    if destination not in CASE_ENDPOINTS | {'forensic_tools.case_tools'}: abort(400)
    _, cases = selected_case()
    from app.forensic_tools.constants import TOOL_IDS
    tool = request.args.get('tool')
    if tool not in TOOL_IDS: tool = None
    return render_template('guidance/choose_case.html', cases=cases, destination=destination, tool=tool)


@guidance.app_context_processor
def case_navigation():
    from app.parsers import PARSERS
    case_id = getattr(g, 'authorized_case_id', None)
    case = db.session.get(Case, case_id) if case_id and current_user.is_authenticated and can_read_case(current_user, case_id) else None
    return {'workspace_case': case, 'workspace_links': WORKSPACE, 'closure_progress': lambda c: progress(c), 'compatible_tools': tool_cards, 'supported_log_formats': tuple(PARSERS)}
