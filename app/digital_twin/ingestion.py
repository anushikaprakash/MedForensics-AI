"""Internal-only bridge from synthetic telemetry to immutable evidence files."""

import io
import json
import re
from datetime import timezone

from flask import current_app
from werkzeug.datastructures import FileStorage

from app.evidence.services import store_evidence_file
from app.evidence.validators import validate_upload
from app.extensions import db
from app.models import NormalizedEvent
from app.services.parsing_service import parse_evidence

from .models import IngestionBatch, TelemetryRecord


EVIDENCE_TYPE_BY_CATEGORY = {
    "Authentication": "Authentication Log",
    "Network": "Firewall Log",
    "EHR Access": "EHR Access Log",
    "Medical Device": "Medical Device Log",
    "Configuration Change": "Medical Device Log",
    "File Activity": "Hospital Server Log",
    "Availability": "Hospital Server Log",
    "System": "Hospital Server Log",
    "Security": "Other",
}


def _slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")[:32]


def _timestamp(value):
    if value is None:
        return None
    aware = value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    return aware.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _event_payload(record: TelemetryRecord) -> dict:
    payload = {
        "timestamp": _timestamp(record.simulated_timestamp),
        "username": record.username,
        "ip_address": record.ip_address,
        "hostname": record.hostname,
        "device_id": record.device_id,
        "event_action": record.event_action,
        "description": record.message,
        "severity": record.severity,
        "event_category": record.event_category,
        "source_system": record.source_reference,
        "synthetic": True,
    }
    if record.edge_session_id is not None:
        payload.update({
            "edge_event_identifier": record.event_identifier,
            "edge_device_reference": record.edge_device.edge_reference,
            "edge_session_reference": record.edge_session.session_reference,
            "edge_sequence": record.edge_sequence,
            "gateway_received_at": _timestamp(record.gateway_received_at),
            "device_uptime_ms": record.device_uptime_ms,
            "time_source": record.time_source,
            "protocol_version": record.protocol_version,
            "metadata": json.loads(record.payload_json or "{}"),
        })
    else:
        payload["simulation_event_identifier"] = record.event_identifier
    return payload


def queue_telemetry_records(
    records: list[TelemetryRecord], *, batch_size: int, filename_prefix: str,
    session_id: int | None = None, edge_session_id: int | None = None,
) -> list[IngestionBatch]:
    """Place Phase 14 or edge telemetry in the shared deterministic batch table."""

    if (session_id is None) == (edge_session_id is None):
        raise ValueError("Exactly one telemetry origin is required.")
    grouped = {}
    for row in records:
        grouped.setdefault(row.event_category, []).append(row)
    owner_filter = (
        IngestionBatch.session_id == session_id if session_id is not None
        else IngestionBatch.edge_session_id == edge_session_id
    )
    batch_number = db.session.scalar(
        db.select(db.func.max(IngestionBatch.batch_number)).where(owner_filter)
    ) or 0
    batches = []
    for category in sorted(grouped):
        category_rows = grouped[category]
        for start in range(0, len(category_rows), batch_size):
            selected = category_rows[start:start + batch_size]
            batch_number += 1
            batch = IngestionBatch(
                session_id=session_id,
                edge_session_id=edge_session_id,
                batch_number=batch_number,
                category_slug=_slug(category),
                filename=f"{filename_prefix}_{_slug(category)}_batch_{batch_number:03d}.json",
                event_count=len(selected),
                status="Queued",
            )
            db.session.add(batch)
            db.session.flush()
            for row in selected:
                row.batch_id = batch.id
                row.ingestion_status = "Queued"
            batches.append(batch)
    db.session.commit()
    return batches


def queue_generated_telemetry(session) -> list[IngestionBatch]:
    """Create deterministic bounded batches without exposing an HTTP ingestion API."""

    rows = db.session.scalars(
        db.select(TelemetryRecord).where(
            TelemetryRecord.session_id == session.id,
            TelemetryRecord.batch_id.is_(None),
            TelemetryRecord.ingestion_status == "Generated",
        ).order_by(TelemetryRecord.sequence_number)
    ).all()
    return queue_telemetry_records(
        rows, batch_size=session.batch_size, filename_prefix=session.session_reference,
        session_id=session.id,
    )


def ingest_batch(batch: IngestionBatch):
    """Upload one queued batch through the existing evidence and parser services."""

    if batch.status == "Ingested":
        return batch.evidence
    records = db.session.scalars(
        db.select(TelemetryRecord).where(TelemetryRecord.batch_id == batch.id).order_by(TelemetryRecord.sequence_number)
    ).all()
    if not records:
        raise ValueError("The ingestion batch contains no telemetry records.")
    if batch.session is not None:
        owner = batch.session
        case_id = owner.case_id
        uploaded_by = owner.created_by
        auto_parse = owner.auto_parse
        envelope = {
            "synthetic_environment": "Meridian Care Hospital Digital Twin",
            "simulation_session": owner.session_reference,
            "scenario_code": owner.scenario_code,
        }
        description = (
            f"Synthetic digital-twin telemetry from {owner.session_reference}, "
            f"scenario {owner.scenario_code}, batch {batch.batch_number}."
        )
        notes = "Generated locally by the Phase 14 cybersecurity-only digital twin; no real patient or hospital data."
    else:
        owner = batch.edge_session
        device = owner.edge_device
        case_id = device.assigned_case_id
        uploaded_by = device.created_by
        auto_parse = True
        envelope = {
            "synthetic_environment": "MedForensics AI Optional Edge Device Lab",
            "edge_device": device.edge_reference,
            "edge_session": owner.session_reference,
            "edge_protocol": owner.protocol_version,
            "physical_hardware_validation": "PENDING" if device.hardware_type == "ESP32 Synthetic IoMT Device" else "NOT APPLICABLE",
        }
        description = (
            f"Synthetic edge telemetry from {device.edge_reference}, session "
            f"{owner.session_reference}, batch {batch.batch_number}."
        )
        notes = (
            "Generated by the Phase 15 cybersecurity-only edge lab; no patient, clinical, "
            "hospital-control, or real medical-device data. Physical Hardware Validation: PENDING."
            if device.hardware_type == "ESP32 Synthetic IoMT Device" else
            "Generated by the Phase 15 virtual edge lab; no patient, clinical, hospital-control, or real medical-device data."
        )
    envelope["events"] = [_event_payload(row) for row in records]
    content = json.dumps(envelope, sort_keys=True, indent=2).encode("utf-8")
    upload = FileStorage(stream=io.BytesIO(content), filename=batch.filename, content_type="application/json")
    metadata = validate_upload(upload, int(current_app.config["MAX_CONTENT_LENGTH"]))
    evidence = store_evidence_file(
        case_id,
        upload,
        metadata,
        {
            "evidence_type": EVIDENCE_TYPE_BY_CATEGORY.get(records[0].event_category, "Other"),
            "source_system": records[0].source_reference,
            "description": description,
            "uploaded_by": uploaded_by,
            "notes": notes,
        },
    )
    batch.evidence_id = evidence.id
    batch.sha256_hash = evidence.sha256_hash
    if auto_parse:
        parse_evidence(evidence)
        normalized = {
            event.raw_reference: event
            for event in db.session.scalars(
                db.select(NormalizedEvent).where(NormalizedEvent.evidence_id == evidence.id)
            ).all()
        }
        for index, row in enumerate(records, 1):
            event = normalized.get(f"JSON record {index}")
            row.evidence_id = evidence.id
            row.normalized_event_id = event.id if event else None
            row.ingestion_status = "Ingested" if event else "Failed"
    else:
        for row in records:
            row.evidence_id = evidence.id
            row.ingestion_status = "Ingested"
    batch.status = "Ingested"
    db.session.commit()
    return evidence


def process_pending_batches(session) -> list:
    batches = queue_generated_telemetry(session)
    batches.extend(db.session.scalars(
        db.select(IngestionBatch).where(
            IngestionBatch.session_id == session.id,
            IngestionBatch.status == "Queued",
        ).order_by(IngestionBatch.batch_number)
    ).all())
    seen, evidence = set(), []
    for batch in batches:
        if batch.id in seen:
            continue
        seen.add(batch.id)
        evidence.append(ingest_batch(batch))
    session.ingested_event_count = db.session.scalar(
        db.select(db.func.count(TelemetryRecord.id)).where(
            TelemetryRecord.session_id == session.id,
            TelemetryRecord.ingestion_status == "Ingested",
        )
    ) or 0
    db.session.commit()
    return evidence
