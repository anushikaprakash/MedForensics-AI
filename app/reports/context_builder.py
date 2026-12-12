from app.extensions import db
from app.models import AIAnalysisRun,Claim,DetectionRun,EvidenceAuditLog,ForensicAcquisition,ForensicFinding,ForensicToolRun,MFAISequenceRun,NormalizedEvent,TimelineRun,VerificationRun
from app.ai_assistant.services import is_stale as ai_stale
from app.claims.snapshot import is_stale as claim_stale
from app.forensic_tools.compatibility import REQUIREMENTS, compatibility_matrix
from app.forensic_tools.constants import DISPLAY_NAMES
from app.forensic_tools.intelligence import correlation_summary,metadata_view,result_interpretation
from app.forensic_tools.registry import registry
from .formatting import date,text

def build_context(case,configuration):
    import json
    from app.edge.models import EdgeDevice
    from app.monitoring.models import IncidentCandidate
    edge_devices=db.session.scalars(db.select(EdgeDevice).where(EdgeDevice.assigned_case_id==case.id).order_by(EdgeDevice.edge_reference)).all()
    edge_sources=[{"id":d.id,"reference":d.edge_reference,"name":d.display_name,"hardware_type":d.hardware_type,"transport":d.transport,"protocol":d.protocol_version,"status":d.status,"validation_status":d.validation_status,"twin_device":d.digital_twin_device.device_reference if d.digital_twin_device else None,"sessions":[{"reference":s.session_reference,"status":s.status,"received":s.events_received,"accepted":s.events_accepted,"rejected":s.events_rejected,"duplicates":s.duplicate_events,"sequence_gaps":s.sequence_gap_count} for s in d.sessions]} for d in edge_devices]
    acquisitions_by_evidence={item.evidence_id:item for item in db.session.scalars(db.select(ForensicAcquisition).where(ForensicAcquisition.case_id==case.id)).all() if item.evidence_id}
    evidence=[];audit=[]
    for e in case.evidence_items:
        acquisition=acquisitions_by_evidence.get(e.id)
        metadata_done=db.session.scalar(db.select(db.func.count(ForensicToolRun.id)).where(ForensicToolRun.evidence_id==e.id,ForensicToolRun.tool_id=="exiftool",ForensicToolRun.status.in_(("Completed","Completed With Warnings")))) or 0
        evidence.append({"id":e.id,"number":e.evidence_number,"filename":e.original_filename,"type":e.evidence_type,"source":e.source_system,"mime":e.mime_type,"format":e.detected_format or e.file_extension,"size":e.file_size,"sha256":e.sha256_hash,"integrity":e.integrity_status,"uploaded":date(e.uploaded_at),"uploaded_by":e.uploaded_by,"collected_by":e.uploaded_by,"collected":date(e.collected_at) if e.collected_at else date(e.uploaded_at),"collection_method":e.collection_method,"acquisition_id":acquisition.acquisition_reference if acquisition else None,"acquisition_information":e.acquisition_information,"provenance":e.provenance,"compatible_tools":[route["name"] for route in compatibility_matrix(e) if route["compatible"]],"metadata_status":"Analyzed" if metadata_done else "Not analyzed","description":e.description})
        for a in e.audit_logs:audit.append({"evidence":e.evidence_number,"action":a.action,"actor":a.actor,"timestamp":date(a.timestamp),"details":a.details})
    events=db.session.scalars(db.select(NormalizedEvent).where(NormalizedEvent.case_id==case.id).order_by(NormalizedEvent.event_timestamp,NormalizedEvent.id)).all()
    event_rows=[{"id":e.id,"number":e.event_number,"timestamp":date(e.event_timestamp),"category":e.event_category,"action":e.event_action,"username":e.username,"ip":e.ip_address,"device":e.device_id,"hostname":e.hostname,"source":e.source_system,"severity":e.severity,"description":e.description,"evidence":e.evidence.evidence_number,"confidence":e.confidence} for e in events]
    tr=db.session.scalar(db.select(TimelineRun).where(TimelineRun.case_id==case.id,TimelineRun.status.in_(("Completed","Completed With Warnings"))).order_by(TimelineRun.completed_at.desc(),TimelineRun.id.desc()));timeline=[]
    if tr:
        timeline=[{"id":x.id,"sequence":x.sequence_number,"timestamp":date(x.displayed_timestamp),"timestamp_status":x.timestamp_status,"label":x.event_label,"category":x.normalized_event.event_category,"severity":x.normalized_event.severity,"source":x.normalized_event.source_system,"actor":x.normalized_event.username or x.normalized_event.actor,"ip":x.normalized_event.ip_address,"evidence":x.normalized_event.evidence.evidence_number,"importance":x.importance,"bookmark":x.is_bookmarked,"note":x.investigator_note} for x in tr.entries]
    dr=db.session.scalar(db.select(DetectionRun).where(DetectionRun.case_id==case.id,DetectionRun.status.in_(("Completed","Completed With Warnings"))).order_by(DetectionRun.completed_at.desc(),DetectionRun.id.desc()));findings=[]
    if dr:
        findings=[{"id":f.id,"number":f.finding_number,"rule":f.rule_id,"rule_name":f.rule_name,"version":f.rule_version,"title":f.title,"category":f.category,"severity":f.severity,"confidence":f.confidence,"summary":f.summary,"explanation":f.explanation,"triggers":f.trigger_conditions,"observed":f.observed_values,"events":[l.normalized_event.event_number for l in f.event_links],"evidence":sorted({l.normalized_event.evidence.evidence_number for l in f.event_links}),"status":f.status,"note":f.investigator_note,"conclusion":f.investigator_conclusion} for f in dr.findings]
    claims=[]
    for c in db.session.scalars(db.select(Claim).where(Claim.case_id==case.id).order_by(Claim.id)).all():
        vr=db.session.scalar(db.select(VerificationRun).where(VerificationRun.claim_id==c.id,VerificationRun.status.in_(("Completed","Completed With Warnings"))).order_by(VerificationRun.completed_at.desc(),VerificationRun.id.desc()))
        if vr:
            review=vr.reviews[0] if vr.reviews else None;claims.append({"id":c.id,"number":c.claim_number,"text":c.claim_text,"type":c.claim_type,"run":vr.run_reference,"result":vr.system_result,"confidence":vr.overall_confidence,"support":vr.support_score,"contradiction":vr.contradiction_score,"completeness":vr.completeness_score,"supporting":[x.reference_label for x in vr.record_links if x.relationship in ("Direct Support","Partial Support")],"contradictory":[x.reference_label for x in vr.record_links if x.relationship=="Contradictory Evidence"],"gaps":vr.evidence_gaps,"explanation":vr.result_explanation,"decision":review.investigator_decision if review else "Not Reviewed","conclusion":review.final_conclusion if review else None,"stale":claim_stale(vr)})
    ai=[]
    for run in db.session.scalars(db.select(AIAnalysisRun).where(AIAnalysisRun.case_id==case.id,AIAnalysisRun.status.in_(("Completed","Completed With Warnings"))).order_by(AIAnalysisRun.created_at.desc())).all():
        for insight in run.insights:
            if insight.grounding_status in ("Fully Grounded","Partially Grounded","Insufficient Evidence"):
                ai.append({"id":run.id,"run":run.run_reference,"task":run.task_type,"provider":run.provider_name,"model":run.model_name,"prompt":run.prompt_version,"grounding":insight.grounding_status,"summary":insight.summary,"analysis":insight.detailed_analysis,"limitations":insight.limitations,"references":[x.reference_label for x in insight.references],"stale":ai_stale(run)})
    connected=case.connected_investigation
    incident=db.session.scalar(db.select(IncidentCandidate).where(IncidentCandidate.case_id==case.id).order_by(IncidentCandidate.updated_at.desc(),IncidentCandidate.id.desc()))
    connected_summary=json.loads(connected.combined_summary_json or "{}") if connected else {}
    notes=[{"type":"Timeline Note","record":f"TE-{x['id']}","author":"Investigator","date":"Not recorded","text":x["note"]} for x in timeline if x["note"]]+[{"type":"Finding Note","record":f["number"],"author":"Investigator","date":"Not recorded","text":f["note"] or f["conclusion"]} for f in findings if f["note"] or f["conclusion"]]
    if connected and connected.reviewed_at:
        notes.append({"type":"Connected Investigation Human Review","record":connected.investigation_reference,
                      "author":connected.reviewer_snapshot or "Investigator","date":date(connected.reviewed_at),
                      "text":f"{connected.human_review_state}: {connected.human_review_note or 'No additional note.'}"})
    def serialize_tool_run(run):
        try:
            structured_results=json.loads(run.structured_result_json or "[]")
        except (TypeError,json.JSONDecodeError):
            structured_results=[]
        if isinstance(structured_results,dict):structured_results=[structured_results]
        if not isinstance(structured_results,list):structured_results=[]
        return {"id":run.id,"reference":run.run_reference,"tool_id":run.tool_id,"tool":run.tool_name,
                "version":run.tool_version,"status":run.status,"operation":run.selected_operation,
                "operator":run.operator_snapshot,"started":date(run.started_at),"completed":date(run.completed_at),
                "evidence":run.evidence.evidence_number,"evidence_filename":run.evidence.original_filename,
                "evidence_type":run.evidence.evidence_type,"input_sha256":run.input_sha256,
                "post_run_sha256":run.post_run_sha256,"integrity":run.input_integrity_status,
                "summary":run.summary,"error":run.error_summary,"result_count":run.result_count,
                "actual_execution":run.actual_execution,"structured_results":structured_results,
                "interpretation":result_interpretation(run),
                "artifacts":[{"reference":a.artifact_reference,"type":a.artifact_type,"media_type":a.media_type,
                              "sha256":a.sha256_hash,"size":a.file_size,"derived":a.is_derived} for a in run.artifacts],
                "custody":[{"action":item.action,"actor":item.actor,"timestamp":date(item.created_at),
                            "detail":item.detail} for item in run.custody_events]}
    all_case_runs=db.session.scalars(db.select(ForensicToolRun).where(
        ForensicToolRun.case_id==case.id).order_by(ForensicToolRun.started_at,ForensicToolRun.id)).all()
    tool_runs=[serialize_tool_run(run) for run in all_case_runs]
    metadata_evidence=[]
    for run in all_case_runs:
        view=metadata_view(run)
        if view:metadata_evidence.append({"run":run.run_reference,"evidence":run.evidence.evidence_number,**view})
    availability=registry().availability()
    tool_analysis=[]
    for tool_id,name in DISPLAY_NAMES.items():
        ready=availability[tool_id]
        compatible=[e for e in case.evidence_items if any(route["id"]==tool_id and route["compatible"] for route in compatibility_matrix(e))]
        runs=[r for r in all_case_runs if r.tool_id==tool_id]
        accepted=[r for r in runs if r.actual_execution and r.status in ("Completed","Completed With Warnings")]
        latest=(accepted or runs)[-1] if (accepted or runs) else None
        if accepted:
            status="Completed"
        elif latest and latest.status in ("Awaiting External Analysis","Awaiting Import"):
            status="Desktop Review"
        elif not compatible:
            status="No Compatible Evidence"
        elif compatible and ready.detected and ready.version:
            status="Ready"
        else:
            status="Failed"
        tool_analysis.append({"id":tool_id,"tool":name,"status":status,"available":bool(ready.detected and ready.version),"version":ready.version or "Not verified","execution_method":ready.invocation_type,"requirement":REQUIREMENTS[tool_id],"compatible_evidence":[e.evidence_number for e in compatible],"evidence":latest.evidence.evidence_number if latest else (compatible[0].evidence_number if compatible else None),"evidence_hash":latest.input_sha256 if latest else (compatible[0].sha256_hash if compatible else None),"run":latest.run_reference if latest else None,"summary":latest.summary if latest else ("Tool is ready for compatible evidence." if compatible else "NO COMPATIBLE EVIDENCE PROVIDED"),"result_count":latest.result_count if latest else 0,"actual_execution":latest.actual_execution if latest else False,"operator":latest.operator_snapshot if latest else None,"timestamp":date(latest.completed_at or latest.started_at) if latest else None,"limitations":{"autopsy":"Human-operated desktop bridge; only imported results are persisted.","volatility3":"Requires a supported memory image and correct symbols.","tshark":"Encrypted or incomplete captures may limit interpretation.","wireshark":"Interactive desktop review is not automatically captured; use TShark for persisted packet results.","yara":"Pattern matches are indicators, not a malware verdict.","exiftool":"Metadata may be absent, stripped, or modified."}[tool_id],"artifacts":[{"reference":a.artifact_reference,"type":a.artifact_type,"sha256":a.sha256_hash,"size":a.file_size} for a in latest.artifacts] if latest else [],"runs":[item for item in tool_runs if item["tool_id"]==tool_id]})
    acquisitions=[]
    for acq in db.session.scalars(db.select(ForensicAcquisition).where(ForensicAcquisition.case_id==case.id).order_by(ForensicAcquisition.started_at,ForensicAcquisition.id)).all():
        acquisitions.append({"id":acq.id,"reference":acq.acquisition_reference,"status":acq.status,"source":acq.source_description,"source_type":acq.source_type,"source_filename":acq.source_original_filename,"source_size":acq.source_size,"source_sha256":acq.source_sha256,"image_filename":acq.image_filename,"image_format":acq.image_format,"image_size":acq.image_size,"image_sha256":acq.image_sha256,"integrity":acq.integrity_status,"method":acq.acquisition_method,"tool":acq.acquisition_tool,"operator":acq.operator_snapshot,"authorization_confirmed":acq.authorization_confirmed,"started":date(acq.started_at),"completed":date(acq.completed_at) if acq.completed_at else "Not completed","provenance":acq.provenance,"evidence":acq.evidence.evidence_number if acq.evidence else None,"events":[{"stage":event.stage,"detail":event.detail,"timestamp":date(event.created_at)} for event in acq.events]})
    mfai_sequences=[]
    sequence_runs=db.session.scalars(db.select(MFAISequenceRun).where(MFAISequenceRun.case_id==case.id,MFAISequenceRun.status=="Completed").order_by(MFAISequenceRun.sequence_start,MFAISequenceRun.id)).all()
    for run in sequence_runs:
        entities=json.loads(run.entities_json or "{}")
        mfai_sequences.append({
            "id":run.id,"run":run.run_reference,"model_name":run.model_name,"model_version":run.model_version,
            "model_hash":run.model_hash,"sequence_start":date(run.sequence_start),"sequence_end":date(run.sequence_end),
            "event_count":run.event_count,"event_ids":json.loads(run.event_ids_json or "[]"),
            "event_numbers":[link.normalized_event.event_number for link in run.event_links],
            "evidence_ids":json.loads(run.evidence_ids_json or "[]"),
            "evidence_numbers":sorted({link.evidence.evidence_number for link in run.event_links}),
            "entities":entities,"predicted_class":run.predicted_class,
            "class_scores":json.loads(run.class_scores_json or "{}"),
            "attack_chain_probability":run.attack_chain_probability,"correlation_state":run.correlation_state,
            "important_transitions":json.loads(run.important_transitions_json or "[]"),
            "confidence":run.confidence,"review_required":run.review_required,"review_state":run.review_state,
            "reviewer":run.reviewer_snapshot,"reviewed_at":date(run.reviewed_at) if run.reviewed_at else "Not reviewed",
            "review_note":run.review_note,
            "members":[{"event":link.normalized_event.event_number,"evidence":link.evidence.evidence_number,
                        "position":link.sequence_position,"probability":link.membership_probability,
                        "state":link.membership_state} for link in run.event_links],
        })
    gaps=[]
    if any(e["timestamp"]=="Not recorded" for e in event_rows):gaps.append("The current case records contain events without timestamps.")
    if any(e["integrity"]!="Verified" for e in evidence):gaps.append("One or more evidence items are not in Verified integrity state.")
    if any(c["stale"] for c in claims):gaps.append("One or more claim verifications may be stale.")
    if edge_sources:gaps.append("This case includes optional synthetic edge-lab telemetry. Physical ESP32 sources are marked Not Physically Tested unless separately validated.")
    if connected and connected.connection_type == "URL_ONLY_LIMITED":gaps.append("LIMITED EVIDENCE — CONNECTOR OR FORENSIC ARTIFACT REQUIRED.")
    case_context={"id":case.id,"number":case.case_number,"title":case.title,"hospital":case.hospital_name,"incident_type":case.incident_type,"status":case.status,"priority":case.priority,"investigator":case.investigator_name,"description":case.description,"created":date(case.created_at),"updated":date(case.updated_at)}
    if connected:
        case_context.update({"investigation_id":connected.investigation_reference,"target_application":connected.application_name,
            "target_url":connected.application_url,"authorization_confirmed":connected.authorization_confirmed,
            "authorization_confirmed_by":connected.authorization_confirmed_by,
            "authorization_confirmed_at":date(connected.authorization_confirmed_at),
            "connection_method":connected.connection_type,"connection_status":connected.connection_status,
            "source_run":connected.source_run_reference,"human_review":connected.human_review_state,
            "combined_assessment":connected.assessment_text})
    incident_context={"id":incident.id,"number":incident.incident_number,"title":incident.title,"severity":incident.severity,"status":incident.status,"first_seen":date(incident.first_seen),"last_seen":date(incident.last_seen),"systems":json.loads(incident.systems_json or "[]"),"event_count":incident.event_count,"finding_count":incident.finding_count} if incident else None
    return {"metadata":{"title":configuration.report_title,"type":configuration.report_type,"purpose":configuration.purpose,"prepared_for":configuration.prepared_for,"prepared_by":configuration.prepared_by,"organization":configuration.organization_name},"case":case_context,"incident":incident_context,"connected_investigation":connected_summary,"connected_assessment":connected.assessment_text if connected else None,"evidence":evidence,"audit":audit,"events":event_rows,"timeline_run":tr.run_reference if tr else None,"timeline":timeline,"findings":findings,"claims":claims,"ai":ai,"notes":notes,"tool_runs":tool_runs,"tool_analysis":tool_analysis,"acquisitions":acquisitions,"metadata_evidence":metadata_evidence,"mfai_sequences":mfai_sequences,"forensic_correlation":correlation_summary(case.id),"edge_sources":edge_sources,"gaps":gaps,"recommendations":["Review evidence integrity states and re-verify where required.","Obtain independent corroborating records for unresolved claims.","Confirm timezone configuration for records with uncertain time context."],"warnings":[]}
