"""Evidence-grounded forensic guidance, interpretation, and correlation projections.

These helpers never run a forensic tool and never create findings. They explain
stored metadata/results and keep MFAI, deterministic rules, and tool output
explicitly separate for human review.
"""

from __future__ import annotations

import json

from app.extensions import db
from app.models import (
    FindingEventLink, ForensicFinding, ForensicToolRun, MFAIAnalysisRun,
    NormalizedEvent,
)

from .compatibility import compatibility_matrix, evidence_category, format_label


QUESTIONS = {
    "NETWORK CAPTURE EVIDENCE": [
        "Which endpoints, protocols, and time ranges are present?",
        "Do decoded flows align with authentication or rule-finding timestamps?",
    ],
    "MEMORY EVIDENCE": [
        "Which supported operating-system profile and symbols are required?",
        "Do process or network-memory records corroborate persisted events?",
    ],
    "DISK / LOGICAL FORENSIC IMAGE": [
        "Which filesystem artifacts and timestamps are relevant to the investigation?",
        "Can deleted, modified, or suspicious files be corroborated independently?",
    ],
    "METADATA-BEARING EVIDENCE": [
        "Which embedded timestamps, creator/software, device, or document fields are actually present?",
        "Do embedded values agree with the evidence timeline and stated source?",
    ],
    "SUSPICIOUS FILE / MALWARE SAMPLE": [
        "Do managed YARA rules match this preserved sample?",
        "Which file metadata and hashes should be independently corroborated?",
    ],
    "STRUCTURED LOG / AUDIT EVIDENCE": [
        "Which normalized events and deterministic rules originate from this log?",
        "Are timestamps, identities, and source-system fields complete enough for correlation?",
    ],
    "GENERAL FILE EVIDENCE": [
        "Which supported tool can answer a specific investigative question about this file?",
        "What provenance or external corroboration is still required?",
    ],
}


IMPORTANT_METADATA_TERMS = (
    "filetype", "mimetype", "filesize", "createdate", "modifydate", "datetime",
    "author", "creator", "software", "make", "model", "device", "camera", "gps",
    "encoding", "title", "subject", "description", "producer", "company",
)


def _json_records(run: ForensicToolRun) -> list[dict]:
    try:
        value = json.loads(run.structured_result_json or "[]")
    except (TypeError, json.JSONDecodeError):
        return []
    if isinstance(value, dict):
        return [value]
    return [row for row in value if isinstance(row, dict)] if isinstance(value, list) else []


def evidence_guidance(evidence) -> dict:
    routes = compatibility_matrix(evidence)
    recommended = [item for item in routes if item["compatible"]]
    case_predictions = db.session.scalars(
        db.select(MFAIAnalysisRun).where(
            MFAIAnalysisRun.case_id == evidence.case_id,
            MFAIAnalysisRun.status == "Completed",
        ).order_by(MFAIAnalysisRun.completed_at.desc(), MFAIAnalysisRun.id.desc()).limit(20)
    ).all()
    related = [run for run in case_predictions if run.evidence_id == evidence.id]
    predictions = related or case_predictions[:5]
    mfai_context = [
        {"run": row.run_reference, "class": row.predicted_class,
         "confidence": row.calibrated_confidence, "same_evidence": row.evidence_id == evidence.id}
        for row in predictions
    ]
    category = evidence_category(evidence)
    return {
        "evidence_type": category,
        "format": format_label(evidence),
        "recommended_tools": [item["name"] for item in recommended],
        "reasons": [item["reason"] for item in recommended],
        "questions": QUESTIONS.get(category, QUESTIONS["GENERAL FILE EVIDENCE"]),
        "mfai_context": mfai_context,
        "disclaimer": (
            "This guidance is derived from stored evidence metadata and investigation context. "
            "MFAI-Core classifies normalized events; it does not operate forensic tools or confirm incidents."
        ),
    }


def metadata_view(run: ForensicToolRun) -> dict | None:
    if run.tool_id != "exiftool" or not run.actual_execution:
        return None
    records = _json_records(run)
    raw = records[0] if records else {}
    important = {
        key: value for key, value in raw.items()
        if any(term in key.lower().replace(" ", "") for term in IMPORTANT_METADATA_TERMS)
    }
    observations = []
    if important:
        observations.append(f"ExifTool returned {len(raw)} field(s); {len(important)} were selected as investigation-relevant metadata.")
    else:
        observations.append("ExifTool returned no fields matching the bounded important-metadata selection.")
    gps_present = any("gps" in key.lower() for key in raw)
    observations.append("GPS metadata is present." if gps_present else "No GPS field is present in the stored ExifTool result.")
    return {
        "raw_metadata": raw,
        "important_metadata": important,
        "interpretation": observations,
        "limitations": "Metadata can be absent, edited, stripped, or inconsistent and requires source/timeline corroboration.",
        "human_review_required": True,
    }


def result_interpretation(run: ForensicToolRun) -> dict:
    records = _json_records(run)
    event_count = db.session.scalar(
        db.select(db.func.count(NormalizedEvent.id)).where(NormalizedEvent.evidence_id == run.evidence_id)
    ) or 0
    predictions = db.session.scalars(
        db.select(MFAIAnalysisRun).where(
            MFAIAnalysisRun.evidence_id == run.evidence_id,
            MFAIAnalysisRun.status == "Completed",
        ).order_by(MFAIAnalysisRun.completed_at.desc(), MFAIAnalysisRun.id.desc()).limit(10)
    ).all()
    findings = db.session.scalars(
        db.select(ForensicFinding).join(FindingEventLink).join(NormalizedEvent).where(
            NormalizedEvent.evidence_id == run.evidence_id,
            ForensicFinding.case_id == run.case_id,
        ).distinct().order_by(ForensicFinding.id.desc()).limit(10)
    ).all()
    if run.result_count:
        observation = f"The persisted {run.tool_name} result contains {run.result_count} normalized record(s)."
    elif run.actual_execution:
        observation = f"The persisted {run.tool_name} execution completed with zero captured matches/records."
    else:
        observation = "No accepted external-tool result exists yet."
    limitations = {
        "wireshark": "Interactive Wireshark observations are not captured automatically; use TShark for persisted packet results.",
        "autopsy": "Autopsy remains a human-operated desktop bridge and only imported exports are represented.",
        "volatility3": "Memory results depend on correct symbols, operating-system support, and image completeness.",
        "yara": "A managed-rule match is a pattern match, not a malware verdict; zero matches do not prove safety.",
        "exiftool": "Metadata may be absent, stripped, edited, or inconsistent with external records.",
        "tshark": "Captured packets may be incomplete or encrypted and do not by themselves establish intent.",
    }.get(run.tool_id, "Forensic output requires corroboration and qualified human review.")
    return {
        "relevant_observations": [observation, run.summary] if run.summary else [observation],
        "relationship_to_timeline": f"This evidence contributes {event_count} normalized timeline event(s).",
        "relationship_to_mfai": [
            {"run": item.run_reference, "class": item.predicted_class,
             "confidence": item.calibrated_confidence}
            for item in predictions
        ],
        "relationship_to_deterministic_findings": [item.finding_number for item in findings],
        "potential_evidentiary_significance": (
            "The stored output may corroborate investigation context; it is not an autonomous conclusion."
            if run.actual_execution else "No evidentiary significance is claimed without an accepted result."
        ),
        "limitations": limitations,
        "human_review_required": True,
        "raw_record_count": len(records),
    }


def correlation_summary(case_id: int) -> dict:
    runs = db.session.scalars(
        db.select(ForensicToolRun).where(ForensicToolRun.case_id == case_id)
        .order_by(ForensicToolRun.started_at, ForensicToolRun.id)
    ).all()
    accepted = []
    excluded = []
    for run in runs:
        if run.actual_execution and run.status in {"Completed", "Completed With Warnings"}:
            accepted.append({
                "run": run.run_reference, "tool": run.tool_name, "version": run.tool_version,
                "status": run.status, "evidence": run.evidence.evidence_number,
                "captured_records": run.result_count,
                "captured_result": bool(run.result_count or run.artifacts),
                "summary": run.summary,
            })
        else:
            excluded.append({"run": run.run_reference, "tool": run.tool_name, "status": run.status,
                             "reason": "No accepted completed result; excluded from affirmative correlation."})
    return {
        "accepted_results": accepted,
        "excluded_or_incomplete": excluded,
        "statement": (
            f"Correlation includes {len(accepted)} accepted execution(s) and keeps {len(excluded)} incomplete/non-result workflow(s) separate."
        ),
        "human_review_required": True,
    }
