"""Bridge edge records into the existing Phase 14 evidence-batch service."""

from flask import current_app

from app.digital_twin.ingestion import ingest_batch, queue_telemetry_records
from app.digital_twin.models import TelemetryRecord
from app.extensions import db


def process_edge_batches(session, *, force: bool = False) -> list:
    rows = db.session.scalars(
        db.select(TelemetryRecord).where(
            TelemetryRecord.edge_session_id == session.id,
            TelemetryRecord.batch_id.is_(None),
            TelemetryRecord.ingestion_status == "Generated",
        ).order_by(TelemetryRecord.edge_sequence)
    ).all()
    batch_size = max(1, min(int(current_app.config["EDGE_BATCH_SIZE"]), 50))
    if not force and len(rows) < batch_size:
        return []
    batches = queue_telemetry_records(
        rows,
        batch_size=batch_size,
        filename_prefix=session.session_reference,
        edge_session_id=session.id,
    )
    return [ingest_batch(batch) for batch in batches]
