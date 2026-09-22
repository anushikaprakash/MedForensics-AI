"""Actual-record evidence lineage graph construction and server-side filtering."""

from __future__ import annotations

from collections import defaultdict, deque

from flask import has_request_context, url_for

from app.extensions import db
from app.models import (
    AIAnalysisRun,
    AIInsight,
    AIReferenceLink,
    Claim,
    Evidence,
    FindingEventLink,
    ForensicFinding,
    ForensicToolRun,
    NormalizedEvent,
    ReportGenerationRun,
    ReportReferenceLink,
    TimelineEntry,
    TimelineRun,
    VerificationRecordLink,
    VerificationRun,
)


MAX_NODES = 600


def _url(endpoint: str, **values) -> str | None:
    return url_for(endpoint, **values) if has_request_context() else None


def _reference_target(reference_type: str, reference_id: int):
    mapping = {
        "Evidence": (Evidence, "evidence"),
        "Normalized Event": (NormalizedEvent, "event"),
        "Event": (NormalizedEvent, "event"),
        "Timeline Entry": (TimelineEntry, "timeline"),
        "Forensic Finding": (ForensicFinding, "finding"),
        "Finding": (ForensicFinding, "finding"),
        "Claim": (Claim, "claim"),
        "AI Analysis": (AIAnalysisRun, "ai"),
        "Forensic Tool Run": (ForensicToolRun, "tool"),
    }
    item = mapping.get(reference_type)
    if not item:
        return None, None
    model, kind = item
    return db.session.get(model, reference_id), kind


def build_lineage(case, *, focus: str = "", node_type: str = "", source_type: str = "") -> dict:
    nodes: dict[str, dict] = {}
    edges: list[dict] = []
    edge_keys: set[tuple[str, str, str]] = set()
    warnings: list[str] = []

    def add_node(key, kind, label, detail="", url=None, source=""):
        if key not in nodes:
            nodes[key] = {
                "id": key,
                "type": kind,
                "label": str(label),
                "detail": str(detail or ""),
                "url": url,
                "source_type": source or "",
            }
        return key

    def add_edge(source, target, relationship):
        if source not in nodes or target not in nodes:
            return
        key = (source, target, relationship)
        if key not in edge_keys:
            edge_keys.add(key)
            edges.append({"source": source, "target": target, "relationship": relationship})

    case_key = add_node(
        f"case:{case.id}", "Case", case.case_number, case.title,
        _url("cases.detail", case_id=case.id), "Case",
    )

    evidence_items = db.session.scalars(
        db.select(Evidence).where(Evidence.case_id == case.id).order_by(Evidence.id)
    ).all()
    evidence_keys = {}
    for item in evidence_items:
        key = add_node(
            f"evidence:{item.id}", "Evidence", item.evidence_number,
            f"{item.original_filename} · SHA-256 {item.sha256_hash[:12]}… · {item.integrity_status}",
            _url("evidence.detail", evidence_id=item.id), item.evidence_type,
        )
        evidence_keys[item.id] = key
        add_edge(case_key, key, "contains")

    events = db.session.scalars(
        db.select(NormalizedEvent).where(NormalizedEvent.case_id == case.id).order_by(NormalizedEvent.id)
    ).all()
    event_keys = {}
    for event in events:
        key = add_node(
            f"event:{event.id}", "Event", event.event_number,
            f"{event.event_category} · {event.event_action or 'No action'} · {event.severity}",
            _url("events.detail", event_id=event.id), event.source_type or event.source_system or "Parsed Evidence",
        )
        event_keys[event.id] = key
        if event.evidence_id in evidence_keys:
            add_edge(evidence_keys[event.evidence_id], key, "parsed into")
        else:
            warnings.append(f"{event.event_number} has no same-case evidence node.")

    timeline = db.session.scalar(
        db.select(TimelineRun).where(
            TimelineRun.case_id == case.id,
            TimelineRun.status.in_(("Completed", "Completed With Warnings")),
        ).order_by(TimelineRun.completed_at.desc(), TimelineRun.id.desc())
    )
    timeline_keys = {}
    if timeline:
        for entry in timeline.entries:
            key = add_node(
                f"timeline:{entry.id}", "Timeline Entry", f"TE-{entry.id}",
                f"#{entry.sequence_number} · {entry.event_label} · {entry.timestamp_status}",
                _url("timeline.entry_detail", entry_id=entry.id), "Timeline",
            )
            timeline_keys[entry.id] = key
            event_key = event_keys.get(entry.normalized_event_id)
            if event_key:
                add_edge(event_key, key, "positioned as")

    findings = db.session.scalars(
        db.select(ForensicFinding).where(ForensicFinding.case_id == case.id).order_by(ForensicFinding.id)
    ).all()
    finding_keys = {}
    for finding in findings:
        key = add_node(
            f"finding:{finding.id}", "Finding", finding.finding_number,
            f"{finding.rule_id} · {finding.severity} · {finding.status}",
            _url("detection.finding_detail", finding_id=finding.id), "Rule Detection",
        )
        finding_keys[finding.id] = key
        for link in finding.event_links:
            event_key = event_keys.get(link.normalized_event_id)
            if event_key:
                add_edge(event_key, key, link.relationship)

    claims = db.session.scalars(
        db.select(Claim).where(Claim.case_id == case.id).order_by(Claim.id)
    ).all()
    claim_keys = {}
    for claim in claims:
        key = add_node(
            f"claim:{claim.id}", "Claim", claim.claim_number, claim.claim_text,
            _url("claims.detail", claim_id=claim.id), "Investigator Claim",
        )
        claim_keys[claim.id] = key
        add_edge(case_key, key, "records claim")
        runs = db.session.scalars(
            db.select(VerificationRun).where(VerificationRun.claim_id == claim.id).order_by(VerificationRun.id)
        ).all()
        for run in runs:
            run_key = add_node(
                f"verification:{run.id}", "Verification", run.run_reference,
                f"{run.system_result or run.status} · confidence {run.overall_confidence:.2f}",
                _url("claims.verification_detail", run_id=run.id), "Claim Verification",
            )
            add_edge(key, run_key, "verified by")
            for link in run.record_links:
                target, kind = _reference_target(link.reference_type, link.reference_id)
                if target is None:
                    warnings.append(f"{run.run_reference} references missing {link.reference_type} {link.reference_id}.")
                    continue
                target_key = {
                    "evidence": evidence_keys.get(target.id),
                    "event": event_keys.get(target.id),
                    "timeline": timeline_keys.get(target.id),
                    "finding": finding_keys.get(target.id),
                    "claim": claim_keys.get(target.id),
                }.get(kind)
                if target_key:
                    add_edge(target_key, run_key, link.relationship)
                else:
                    warnings.append(
                        f"{run.run_reference} references a {link.reference_type} record outside this case graph."
                    )

    ai_runs = db.session.scalars(
        db.select(AIAnalysisRun).where(AIAnalysisRun.case_id == case.id).order_by(AIAnalysisRun.id)
    ).all()
    for run in ai_runs:
        for insight in run.insights:
            insight_key = add_node(
                f"ai:{insight.id}", "AI Insight", run.run_reference,
                f"{run.task_type} · {insight.grounding_status}",
                _url("ai_assistant.run_detail", run_id=run.id), "Grounded AI",
            )
            for reference in insight.references:
                target, kind = _reference_target(reference.reference_type, reference.reference_id)
                if target is None:
                    warnings.append(f"{run.run_reference} cites missing {reference.reference_type} {reference.reference_id}.")
                    continue
                target_key = {
                    "evidence": evidence_keys.get(target.id),
                    "event": event_keys.get(target.id),
                    "timeline": timeline_keys.get(target.id),
                    "finding": finding_keys.get(target.id),
                    "claim": claim_keys.get(target.id),
                }.get(kind)
                if target_key:
                    add_edge(target_key, insight_key, reference.support_role)
                else:
                    warnings.append(
                        f"{run.run_reference} cites a {reference.reference_type} record outside this case graph."
                    )

    tool_runs = db.session.scalars(
        db.select(ForensicToolRun).where(ForensicToolRun.case_id == case.id).order_by(ForensicToolRun.id)
    ).all()
    tool_keys = {}
    for run in tool_runs:
        key = add_node(
            f"tool:{run.id}", "Forensic Tool Run", run.run_reference,
            f"{run.tool_name} {run.tool_version or ''} · {run.status}",
            _url("forensic_tools.run_detail", run_id=run.id), "External Forensic Tool",
        )
        tool_keys[run.id] = key
        if run.evidence_id in evidence_keys:
            add_edge(evidence_keys[run.evidence_id], key, "analyzed by")
        for artifact in run.artifacts:
            artifact_key = add_node(
                f"tool-artifact:{artifact.id}", "Derived Artifact", artifact.artifact_reference,
                f"{artifact.artifact_type} · SHA-256 {artifact.sha256_hash[:12]}…",
                _url("forensic_tools.artifact_download", artifact_id=artifact.id), run.tool_name,
            )
            add_edge(key, artifact_key, "produced")

    reports = db.session.scalars(
        db.select(ReportGenerationRun).where(
            ReportGenerationRun.case_id == case.id,
            ReportGenerationRun.status.in_(("Completed", "Completed With Warnings")),
        ).order_by(ReportGenerationRun.id)
    ).all()
    for report in reports:
        report_key = add_node(
            f"report:{report.id}", "Report", report.run_reference,
            f"Version {report.report_version} · {report.status}",
            _url("reports.detail", run_id=report.id), "Forensic Report",
        )
        add_edge(case_key, report_key, "reported as")
        for reference in report.references:
            target, kind = _reference_target(reference.reference_type, reference.reference_id)
            target_key = None
            if target is not None:
                if kind == "ai":
                    target_key = next(
                        (
                            key for key, value in nodes.items()
                            if value["type"] == "AI Insight"
                            and value["label"] == target.run_reference
                        ),
                        None,
                    )
                elif kind == "tool":
                    target_key = tool_keys.get(target.id)
                else:
                    target_key = {
                        "evidence": evidence_keys.get(target.id),
                        "event": event_keys.get(target.id),
                        "timeline": timeline_keys.get(target.id),
                        "finding": finding_keys.get(target.id),
                        "claim": claim_keys.get(target.id),
                    }.get(kind)
            if target_key:
                add_edge(target_key, report_key, "included source")
            elif target is not None:
                warnings.append(
                    f"{report.run_reference} includes a {reference.reference_type} record outside this case graph."
                )

    # Synthetic upstream provenance reuses the Phase 14 telemetry and batch records.
    from app.digital_twin.models import IngestionBatch, SimulationSession, TelemetryRecord
    from app.edge.models import EdgeDevice, EdgeSession

    sessions = db.session.scalars(
        db.select(SimulationSession).where(SimulationSession.case_id == case.id).order_by(SimulationSession.id)
    ).all()
    batch_keys = {}
    for session in sessions:
        session_key = add_node(
            f"twin:{session.id}", "Digital Twin Session", session.session_reference,
            f"{session.scenario_code} · {session.status}",
            _url("digital_twin.live", hospital_id=session.hospital_id), "Digital Twin",
        )
        add_edge(case_key, session_key, "synthetic source")
        for batch in session.batches:
            batch_key = add_node(
                f"batch:{batch.id}", "Evidence Batch", batch.filename,
                f"{batch.event_count} event(s) · {batch.status}", None, "Digital Twin",
            )
            batch_keys[batch.id] = batch_key
            add_edge(session_key, batch_key, "assembled")
            if batch.evidence_id in evidence_keys:
                add_edge(batch_key, evidence_keys[batch.evidence_id], "stored as")
        for record in session.telemetry:
            telemetry_key = add_node(
                f"telemetry:{record.id}", "Telemetry", record.event_identifier,
                f"{record.event_category} · {record.severity}", None, "Digital Twin",
            )
            add_edge(session_key, telemetry_key, "generated")
            if record.batch_id in batch_keys:
                add_edge(telemetry_key, batch_keys[record.batch_id], "queued in")
            if record.evidence_id in evidence_keys:
                add_edge(telemetry_key, evidence_keys[record.evidence_id], "batched into")
            if record.normalized_event_id in event_keys:
                add_edge(telemetry_key, event_keys[record.normalized_event_id], "normalized as")

    devices = db.session.scalars(
        db.select(EdgeDevice).where(EdgeDevice.assigned_case_id == case.id).order_by(EdgeDevice.id)
    ).all()
    for device in devices:
        device_key = add_node(
            f"edge-device:{device.id}", "Edge Device", device.edge_reference,
            f"{device.hardware_type} · {device.status} · {device.validation_status}",
            _url("edge.device_detail", device_id=device.id), "Virtual Edge" if device.transport == "Virtual" else "Optional ESP32",
        )
        add_edge(case_key, device_key, "synthetic source")
        for session in device.sessions:
            session_key = add_node(
                f"edge-session:{session.id}", "Edge Session", session.session_reference,
                f"{session.transport} · {session.status}",
                _url("edge.device_detail", device_id=device.id), "Edge Gateway",
            )
            add_edge(device_key, session_key, "opened")
            for batch in session.batches:
                batch_key = add_node(
                    f"batch:{batch.id}", "Evidence Batch", batch.filename,
                    f"{batch.event_count} event(s) · {batch.status}", None, "Edge Gateway",
                )
                batch_keys[batch.id] = batch_key
                add_edge(session_key, batch_key, "assembled")
                if batch.evidence_id in evidence_keys:
                    add_edge(batch_key, evidence_keys[batch.evidence_id], "stored as")
            for record in session.telemetry:
                telemetry_key = add_node(
                    f"telemetry:{record.id}", "Telemetry", record.event_identifier,
                    f"Gateway UTC · {record.event_category} · {record.severity}", None, "Edge Gateway",
                )
                add_edge(session_key, telemetry_key, "received")
                if record.batch_id in batch_keys:
                    add_edge(telemetry_key, batch_keys[record.batch_id], "queued in")
                if record.evidence_id in evidence_keys:
                    add_edge(telemetry_key, evidence_keys[record.evidence_id], "batched into")
                if record.normalized_event_id in event_keys:
                    add_edge(telemetry_key, event_keys[record.normalized_event_id], "normalized as")

    selected = set(nodes)
    normalized_focus = focus.strip().lower()
    normalized_type = node_type.strip().lower()
    normalized_source = source_type.strip().lower()
    if normalized_focus or normalized_type or normalized_source:
        seeds = {
            key for key, value in nodes.items()
            if (not normalized_focus or normalized_focus in (value["label"] + " " + value["detail"]).lower())
            and (not normalized_type or value["type"].lower() == normalized_type)
            and (not normalized_source or normalized_source in value["source_type"].lower())
        }
        adjacency = defaultdict(set)
        for edge in edges:
            adjacency[edge["source"]].add(edge["target"])
            adjacency[edge["target"]].add(edge["source"])
        selected = set(seeds)
        queue = deque((seed, 0) for seed in seeds)
        while queue:
            key, depth = queue.popleft()
            if depth >= 4:
                continue
            for neighbor in adjacency[key]:
                if neighbor not in selected:
                    selected.add(neighbor)
                    queue.append((neighbor, depth + 1))
        selected.add(case_key)

    ordered_nodes = [value for key, value in nodes.items() if key in selected]
    if len(ordered_nodes) > MAX_NODES:
        allowed = {node["id"] for node in ordered_nodes[:MAX_NODES]}
        allowed.add(case_key)
        ordered_nodes = [node for node in ordered_nodes if node["id"] in allowed]
        selected = allowed
        warnings.append(f"Lineage display limited to {MAX_NODES} nodes; use filters to narrow the graph.")
    filtered_edges = [edge for edge in edges if edge["source"] in selected and edge["target"] in selected]
    return {
        "case": {"id": case.id, "number": case.case_number, "title": case.title},
        "nodes": ordered_nodes,
        "edges": filtered_edges,
        "warnings": sorted(set(warnings)),
        "filters": {"focus": focus, "node_type": node_type, "source_type": source_type},
        "node_types": sorted({value["type"] for value in nodes.values()}),
        "source_types": sorted({value["source_type"] for value in nodes.values() if value["source_type"]}),
        "total_nodes": len(nodes),
        "total_edges": len(edges),
    }
