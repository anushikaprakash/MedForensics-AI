"""Read-only guided investigation routes; all inherit central authentication."""
from flask import abort, current_app, g, render_template, request, url_for
from flask_login import current_user
from app.extensions import db
from app.models import Case, utc_now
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
    # Only operator configuration supplies an external destination; no request URL is accepted.
    from urllib.parse import urlsplit
    destination = current_app.config.get('MERIDIAN_BASE_URL', '')
    if not destination and current_app.config.get('ENVIRONMENT_NAME') != 'production': destination = 'http://127.0.0.1:5088/'
    parsed = urlsplit(destination)
    if parsed.scheme not in ('http', 'https') or not parsed.hostname or parsed.username or parsed.password: destination = None
    return render_template('guidance/meridian.html', meridian_url=destination)


@guidance.get('/demonstration')
def demonstration():
    case, cases = selected_case()
    steps = flow_rows(case)
    steps.insert(1, dict(title='Export evidence from Meridian / review live incidents', what='Use the authenticated collector for continuous telemetry or export a completed evidence package.', why='Both paths keep Meridian separate and preserve a source-controlled boundary.', url=url_for('monitoring.incidents'), status='Live monitoring workflow; no automatic case by default'))
    return render_template('guidance/flow.html', title='Demonstration Mode', case=case, cases=cases, steps=steps, demo=True, progress=progress(case) if case else None)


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
