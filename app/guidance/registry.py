"""Authoritative capability inventory; verification receipts are separate from availability."""
import json
from pathlib import Path
from flask import current_app, url_for
from flask_login import current_user
from .verification import source_fingerprint

ROOT = Path(__file__).resolve().parents[2]
# name, entry endpoint, backend, model, action/output, action-level tests
FEATURES = [
 ('Command Center','main.index','investigation/workflow.py','Case / Evidence / ForensicFinding','Inspect authorized counts and stored activity.','test_phase16_integration.py'),
 ('Cases','cases.list_cases','cases/services.py','Case / CaseAssignment','Create, search, filter, edit and archive investigations.','test_cases.py'),
 ('Case Detail','cases.detail','cases/routes.py','Case','Open a case and follow its workspace and progress.','test_phase12_release.py'),
 ('Evidence','evidence.list_evidence','evidence/services.py','Evidence','Upload synthetic evidence; preserve bytes and record SHA-256.','test_evidence_management.py'),
 ('Evidence Detail','evidence.list_evidence','evidence/routes.py','Evidence','Open an evidence reference for metadata, source hash and actions.','test_evidence_management.py'),
 ('Evidence Integrity','evidence.list_evidence','evidence/services.py','Evidence / EvidenceAuditLog','Open evidence → Verify Integrity; returns Verified, Missing or Mismatch.','test_evidence_management.py'),
 ('Parsing','evidence.list_evidence','services/parsing_service.py','ParsingRun / NormalizedEvent','Open compatible evidence → Parse Evidence; inspect warnings and parsing history.','test_parsing.py'),
 ('Normalized Events','events.case_events','events/routes.py','NormalizedEvent','Filter events and open a source-linked event.','test_parsing.py'),
 ('Timelines','timeline.detail','timeline/services.py','TimelineRun / TimelineEntry','Build chronology; inspect source timestamps, notes and bookmarks.','test_phase6_timeline.py'),
 ('Detection','detection.findings','detection/services.py','DetectionRun / ForensicFinding','Run explicit rules; inspect reasons and supporting events.','test_phase7_detection.py'),
 ('Findings','detection.findings','detection/routes.py','ForensicFinding','Open a finding; review status, notes and conclusion.','test_phase7_detection.py'),
 ('Threat Detection','detection.rules','detection/routes.py','DetectionRun / ForensicFinding','Inspect stored rule findings; this page is not live hospital monitoring.','test_final_phase2_web.py'),
 ('Live Monitoring','monitoring.live','monitoring/services.py','MonitoringEvent / CollectorState','Inspect actual authenticated synthetic Meridian events and processing states.','test_final_closure_b.py'),
 ('Incident Inbox','monitoring.incidents','monitoring/services.py','IncidentCandidate / links','Review transparent rule/context/AI correlation and apply a human disposition.','test_final_closure_b.py'),
 ('Incident Case Creation','monitoring.incidents','monitoring/services.py','Case / Evidence / Timeline / Finding','Confirm an incident and preserve its event window as a complete case.','test_final_closure_b.py'),
 ('AI Insights','events.mfai_insights','mfai/services.py','MFAIAnalysisRun','Analyze a timestamped event and inspect seven scores.','test_phase5_mfai_v3.py'),
 ('MFAI Analysis','events.mfai_insights','mfai/services.py','MFAIAnalysisRun','Run single or bounded case inference; identical results are reused.','test_phase5_mfai_v3.py'),
 ('MFAI Status','events.mfai_status','mfai/services.py','Verified release files','Check enabled state, version and bundle verification.','test_phase5_mfai_v3.py'),
 ('MFAI Review','events.mfai_insights','events/routes.py','MFAIAnalysisRun','Review a persisted result with a note; retain reanalysis lineage.','test_phase5_mfai_v3.py'),
 ('Model Information','guidance.model','mfai/history.py','Frozen model card / manifests','Read measured metrics, training inputs and limitations.','test_closure_a.py'),
 ('Training History','guidance.training','mfai/history.py','Freeze / ledger / evaluation report','Verify hashes linking dataset, candidate, weights and current application release.','test_closure_a.py'),
 ('Forensic Tools','forensic_tools.hub','forensic_tools/services.py','ForensicToolRun / ForensicToolArtifact','Select a tool and authorized case; inspect captured results.','test_phase3_forensic_tools.py'),
 ('Autopsy','forensic_tools.hub','forensic_tools/adapters/autopsy.py','ForensicToolRun / ForensicToolArtifact','Prepare handoff → desktop analysis → import genuine export.','test_phase3_forensic_tools.py'),
 ('Volatility','forensic_tools.hub','forensic_tools/adapters/volatility.py','ForensicToolRun','Select a memory image and plugin; capture process/network output.','test_phase3_forensic_tools.py'),
 ('TShark','forensic_tools.hub','forensic_tools/adapters/tshark.py','ForensicToolRun','Analyze preserved PCAP and capture decoded records.','test_phase3_forensic_tools.py'),
 ('Wireshark','forensic_tools.hub','forensic_tools/adapters/tshark.py','ForensicToolRun','Launch desktop capture inspection; use TShark for persisted output.','test_phase3_forensic_tools.py'),
 ('YARA','forensic_tools.hub','forensic_tools/adapters/yara.py','ForensicToolRun','Scan with managed rules; matches and clean controls are valid results.','test_phase3_forensic_tools.py'),
 ('ExifTool','forensic_tools.hub','forensic_tools/adapters/exiftool.py','ForensicToolRun','Extract metadata into hashed derived output.','test_phase3_forensic_tools.py'),
 ('Claims','claims.list_claims','claims/services.py','Claim / VerificationRun','Create a claim; verify against sources; record investigator review.','test_phase9_claims.py'),
 ('Chain of Custody','evidence.list_evidence','evidence/services.py','EvidenceAuditLog','Open evidence → Evidence audit trail; inspect actor, action and timestamp.','test_evidence_management.py'),
 ('Provenance / Lineage','investigation.lineage','investigation/lineage.py','Evidence / NormalizedEvent / FindingEventLink','Trace source-to-result links and filters.','test_phase16_integration.py'),
 ('Reports','reports.list_reports','reports/services.py','ReportGenerationRun','Configure report; download PDF, HTML, JSON and manifest; verify PDF.','test_phase10_reports.py'),
 ('Investigation Packages','investigation.packages','investigation/packages.py','InvestigationPackage','Package derived results and verify the archive hash.','test_phase16_integration.py'),
 ('Audit','security.audit_list','security/routes.py','SecurityAuditLog','Inspect authorized operations and outcomes.','test_phase11_security.py'),
 ('Search','investigation.search','investigation/routes.py','Authorized case record models','Search references, titles and selected metadata.','test_final_phase2_web.py'),
 ('Readiness','admin.readiness','security/readiness.py','Configuration / storage / bundle checks','Inspect current checks and unresolved deployment requirements.','test_final_phase1_configuration.py'),
 ('System Health','investigation.system_health','security/readiness.py','Read-only component checks','Check internal components; no hospital telemetry is inferred.','test_final_phase2_web.py'),
 ('Research & Evaluation','research.dashboard','research/benchmark_engine.py','Experiment / ExperimentRun','Inspect synthetic experiments and measured results.','test_phase13_research.py'),
 ('Users','admin.users','admin/routes.py','User','Manage roles, accounts and case assignments.','test_phase11_security.py'),
 ('Project Administrator','admin.user_detail','admin/routes.py','User','Open the signed-in administrator profile and permitted account actions.','test_admin_case_demo.py'),
 ('Settings','auth.account','auth/routes.py','User','Inspect account and change password.','test_phase11_security.py'),
 ('About','main.about','routes.py','None (information)','Read project purpose and research limitations.','test_closure_a.py'),
 ('Meridian workflow','guidance.meridian','evidence/meridian_import.py','MeridianPackageImport / Evidence','Generate and export in Meridian; import the package here.','test_final_phase2_workflow.py'),
 ('Edge Lab','edge.devices','edge/services.py','EdgeDevice / EdgeSession','Use optional synthetic devices to produce evidence.','test_phase15_edge_lab.py'),
 ('How MedForensics Works','guidance.how','guidance/services.py','Authorized Case','Follow the ten-step investigation guide.','test_closure_a.py'),
 ('System Map','investigation.system_architecture','guidance/services.py','Authorized Case','Open each layer through its real entry point.','test_closure_a.py'),
 ('Demonstration Mode','guidance.demonstration','guidance/services.py','Persisted workflow records','Select a case and follow the next unfinished step.','test_closure_a.py'),
 ('Meridian Collector','monitoring.live','monitoring/providers.py','CollectorState / MonitoringEvent','Use authenticated polling and a bounded worker; real-hospital connectors remain not configured.','test_final_closure_b.py'),
 ('Real Hospital Connectors',None,'Not implemented','None','EHR, SIEM, Active Directory and medical-device gateway connectors are NOT CONFIGURED.','Not implemented'),
]

CASE_ENDPOINTS = {'cases.detail','evidence.list_evidence','events.case_events','timeline.detail','detection.findings','events.mfai_insights','events.mfai_status','claims.list_claims','investigation.lineage','reports.list_reports','investigation.packages'}


def feature_rows(case=None):
    try: receipt = json.loads((ROOT/'docs/final_acceptance_receipt.json').read_text())
    except (OSError, ValueError):
        try: receipt = json.loads((ROOT/'docs/closure_a_verification.json').read_text())
        except (OSError, ValueError): receipt = {}
    valid_receipt = receipt.get('passed') is True and receipt.get('source_sha256') == source_fingerprint()
    rows = []
    for name, endpoint, backend, model, action, test in FEATURES:
        allowed = not ((endpoint or '').startswith('admin.') and current_user.role != 'Administrator')
        allowed &= not ((endpoint or '').startswith('security.') and current_user.role not in ('Administrator','Auditor'))
        allowed &= not ((endpoint or '').startswith('research.') and (current_user.role not in ('Administrator','Reviewer','Auditor') or not current_app.config.get('RESEARCH_ENABLED')))
        allowed &= not (endpoint == 'edge.devices' and not current_app.config.get('EDGE_ENABLED'))
        route = next((str(rule) for rule in current_app.url_map.iter_rules(endpoint)), '') if endpoint else ''
        if endpoint in CASE_ENDPOINTS:
            url = url_for(endpoint, case_id=case.id) if case else url_for('guidance.choose_case', destination=endpoint)
        elif endpoint == 'admin.user_detail':
            url = url_for(endpoint, user_id=current_user.id)
        else:
            url = url_for(endpoint) if endpoint else None
        verified = valid_receipt and name in receipt.get('features', [])
        rows.append(dict(name=name, endpoint=endpoint, backend=backend, model=model, action=action, test=test,
                         route=route, url=url if allowed else None,
                         status='NOT IMPLEMENTED' if endpoint is None else 'WORKING AND VISIBLE' if verified else 'PARTIAL',
                         last_verified=receipt.get('verified_at') if verified else 'Not yet verified in closure audit',
                         access='Choose a case' if endpoint in CASE_ENDPOINTS and not case else 'Open feature' if allowed else 'Restricted by role or feature setting'))
    return rows
