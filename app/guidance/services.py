"""Case-scoped navigation and honest database-derived progress."""
from flask import abort, current_app, request, url_for
from flask_login import current_user

from app.extensions import db
from app.models import Case, MFAIAnalysisRun, ForensicToolRun, NormalizedEvent
from app.security.permissions import case_scope_statement
from app.investigation.workflow import case_workflow
from app.forensic_tools.constants import DISPLAY_NAMES, EVIDENCE_COMPATIBILITY
from app.forensic_tools.registry import registry
from app.forensic_tools.compatibility import compatibility


WORKSPACE = (
    ('Overview', 'cases.detail'), ('Evidence', 'evidence.list_evidence'),
    ('Events', 'events.case_events'), ('Timeline', 'timeline.detail'),
    ('Findings', 'detection.findings'), ('AI Insights', 'events.mfai_insights'),
    ('Forensic Tools', 'forensic_tools.case_tools'), ('Claims', 'claims.list_claims'),
    ('Custody / Provenance', 'investigation.lineage'), ('Reports', 'reports.list_reports'),
)


def selected_case():
    rows = db.session.scalars(case_scope_statement(current_user, include_research=True).order_by(Case.updated_at.desc())).all()
    selected = request.args.get('case_id', type=int)
    if selected is not None:
        row = next((c for c in rows if c.id == selected), None)
        if row is None: abort(404)
        return row, rows
    return (rows[0] if rows else None), rows


def progress(case):
    workflow = case_workflow(case)
    runs = db.session.scalars(db.select(MFAIAnalysisRun).where(MFAIAnalysisRun.case_id == case.id, MFAIAnalysisRun.status == 'Completed').order_by(MFAIAnalysisRun.id.desc())).all()
    latest = {}
    for run in runs:
        latest.setdefault(run.normalized_event_id, run)
    tools = db.session.scalars(db.select(ForensicToolRun).where(ForensicToolRun.case_id == case.id)).all()
    count = sum(r.status in ('Completed', 'Completed With Warnings') for r in tools)
    steps = [dict(s) for s in workflow['stages']]
    parsing = next(s for s in steps if s['key'] == 'parsing')
    parsing['label'] = 'Supported log evidence parsed'
    if workflow['non_log_evidence_count'] == workflow['evidence_count'] and workflow['evidence_count']:
        parsing['state'] = 'Not applicable — use compatible forensic tools'
    endpoints = {'case': 'cases.detail', 'evidence': 'evidence.list_evidence', 'integrity': 'evidence.list_evidence', 'parsing': 'evidence.list_evidence', 'events': 'events.case_events', 'timeline': 'timeline.detail', 'detection': 'detection.findings', 'findings': 'detection.findings', 'claims': 'claims.list_claims', 'report': 'reports.list_reports'}
    for s in steps: s['url'] = url_for(endpoints[s['key']], case_id=case.id)
    steps[7:7] = [
        {'key': 'mfai', 'label': 'MFAI analysis', 'state': f'{len(latest)} / {workflow["event_count"]} events with stored results', 'url': url_for('events.mfai_insights', case_id=case.id)},
        {'key': 'tools', 'label': 'Forensic tools', 'state': f'{count} completed / {len(tools)} runs; choose tools for compatible evidence', 'url': url_for('forensic_tools.case_tools', case_id=case.id)},
        {'key': 'review', 'label': 'AI investigator review', 'state': f'{sum(r.review_state != "UNREVIEWED" for r in latest.values())} / {len(latest)} latest results reviewed', 'url': url_for('events.mfai_insights', case_id=case.id)},
    ]
    next_step = next((s for s in steps[:7] if s['state'] != 'Completed' and not s['state'].startswith('Not applicable')), None)
    if next_step is None and not latest and workflow['event_count'] and current_app.config.get('MFAI_ENABLED'):
        next_step = next(s for s in steps if s['key'] == 'mfai')
    if next_step is None and any(r.review_state == 'UNREVIEWED' for r in latest.values()):
        next_step = next(s for s in steps if s['key'] == 'review')
    if next_step is None:
        next_step = next((s for s in steps[10:] if s['state'] != 'Completed'), None)
    return {'steps': steps, 'next': next_step, 'workflow': workflow}


TOOL_HELP = {
    'autopsy': ('Disk and file-system analysis', 'Disk images and logical files', 'Prepare a handoff, analyze in Autopsy, export a genuine report, then import it into the waiting run.'),
    'volatility3': ('Memory analysis', 'Supported memory images; OS symbols may be required', 'Choose a preserved memory image and an allowlisted OS plugin. Review captured output.'),
    'tshark': ('Packet and network analysis', 'PCAP, PCAPNG, CAP', 'Select a capture, start analysis and inspect decoded packets and the output hash.'),
    'wireshark': ('Interactive network analysis', 'PCAP, PCAPNG, CAP', 'Open the preserved capture in the desktop companion. Use TShark for captured reportable output.'),
    'yara': ('Suspicious-file rules', 'Files; managed benign test rules available', 'Run managed rules on a file. A match identifies a pattern; zero matches is a valid result.'),
    'exiftool': ('Metadata extraction', 'Files; useful metadata depends on the format', 'Extract metadata and inspect derived records. Unsupported metadata may produce warnings.'),
}


def tool_cards(evidence=None, availability=None):
    if availability is None: availability = registry().availability()
    cards = []
    mode = current_app.config.get('FORENSIC_EXECUTION_MODE', 'local')
    for key, item in availability.items():
        routing = None if evidence is None else compatibility(evidence, key)
        supported = None if routing is None else routing["compatible"]
        purpose, formats, instructions = TOOL_HELP[key]
        status = 'Available' if item.detected and item.version else 'Probe incomplete' if item.detected else 'Not installed'
        if mode != 'local': status = 'Worker required' if mode == 'worker' else 'Execution disabled'
        cards.append({'id': key, 'name': DISPLAY_NAMES[key], 'purpose': purpose, 'formats': formats,
                      'how': instructions, 'version': item.version, 'status': status,
                      'mode': item.invocation_type, 'compatible': supported,
                      'reason': routing["reason"] if routing else None,
                      'requirement': routing["requirement"] if routing else None,
                      'current_format': routing["current_format"] if routing else None,
                      'extensions': ', '.join(sorted(EVIDENCE_COMPATIBILITY[key] or [])) or 'Any file; format-specific output'})
    return cards
