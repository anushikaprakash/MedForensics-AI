from datetime import datetime, timezone

from sqlalchemy import delete, text

from app.evidence.services import add_audit_log, evidence_path, sha256_file
from app.extensions import db
from app.models import Evidence, NormalizedEvent, ParsingRun
from app.parsers import parser_for


class ParsingServiceError(RuntimeError):
    pass


def generate_event_number(now=None):
    year = (now or datetime.now(timezone.utc)).year
    number = db.session.execute(text("""
        INSERT INTO event_number_sequences (year, last_number) VALUES (:year, 1)
        ON CONFLICT(year) DO UPDATE SET last_number = last_number + 1
        RETURNING last_number
    """), {"year": year}).scalar_one()
    return f"EN-{year}-{number:06d}"


def _actor_name(actor, evidence):
    return getattr(actor, "display_name", None) or str(actor or evidence.uploaded_by)


def fail_run(run_id, evidence_id, message, actor=None):
    db.session.rollback()
    run = db.session.get(ParsingRun, run_id)
    evidence = db.session.get(Evidence, evidence_id)
    run.status = "Failed"; run.completed_at = datetime.now(timezone.utc)
    run.error_count = 1; run.error_summary = str(message)[:4000]
    add_audit_log(evidence, "Parsing Failed", _actor_name(actor, evidence), f"Parsing failed: {str(message)[:300]}")
    db.session.commit()


def parse_evidence(evidence: Evidence, actor=None) -> ParsingRun:
    parser = parser_for(evidence.file_extension)
    previous_runs = db.session.scalar(db.select(db.func.count(ParsingRun.id)).where(ParsingRun.evidence_id == evidence.id))
    run = ParsingRun(evidence=evidence, parser_name=parser.name, parser_version=parser.version)
    db.session.add(run)
    action = "Parsing Re-run" if previous_runs else "Parsing Started"
    add_audit_log(evidence, action, _actor_name(actor, evidence), f"{parser.name} {parser.version} started.")
    db.session.commit()
    run_id, evidence_id = run.id, evidence.id
    try:
        path = evidence_path(evidence)
        if not path.is_file():
            evidence.integrity_status = "Missing"
            raise ParsingServiceError("Stored evidence file is missing; integrity verification is required.")
        if sha256_file(path) != evidence.sha256_hash:
            evidence.integrity_status = "Mismatch"
            raise ParsingServiceError("Stored evidence hash does not match; integrity verification is required.")
        result = parser.parse(evidence, path)
        if result.errors and not result.events:
            raise ParsingServiceError("; ".join(result.errors))

        db.session.execute(delete(NormalizedEvent).where(NormalizedEvent.evidence_id == evidence.id))
        for event_data in result.events:
            db.session.add(NormalizedEvent(
                event_number=generate_event_number(), case_id=evidence.case_id,
                evidence_id=evidence.id, parser_name=parser.name,
                parser_version=parser.version, **event_data,
            ))
        run = db.session.get(ParsingRun, run_id)
        run.completed_at = datetime.now(timezone.utc)
        run.total_records = result.total_records; run.parsed_records = result.parsed_records
        run.skipped_records = result.skipped_records; run.warning_count = len(result.warnings)
        run.error_count = len(result.errors)
        run.error_summary = "\n".join(result.errors + result.warnings)[:4000] or None
        run.status = "Completed With Warnings" if result.warnings or result.errors else "Completed"
        add_audit_log(evidence, "Parsing Completed", _actor_name(actor, evidence), f"Parsed {result.parsed_records} of {result.total_records} records.")
        db.session.commit()
        return run
    except Exception as error:
        fail_run(run_id, evidence_id, error, actor)
        if isinstance(error, ParsingServiceError): raise
        raise ParsingServiceError("Parsing failed safely; prior events were preserved.") from error
