"""Secure storage, hashing, numbering, and audit services for evidence."""

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from flask import current_app, has_request_context
from flask_login import current_user
from sqlalchemy import text
from werkzeug.datastructures import FileStorage

from app.extensions import db
from app.models import Evidence, EvidenceAuditLog


HASH_CHUNK_SIZE = 1024 * 1024


def generate_evidence_number(now: datetime | None = None) -> str:
    """Atomically reserve the next non-reusable yearly evidence number."""
    year = (now or datetime.now(timezone.utc)).year
    statement = text(
        """
        INSERT INTO evidence_number_sequences (year, last_number)
        VALUES (:year, 1)
        ON CONFLICT(year)
        DO UPDATE SET last_number = last_number + 1
        RETURNING last_number
        """
    )
    number = db.session.execute(statement, {"year": year}).scalar_one()
    return f"EV-{year}-{number:04d}"


def upload_root() -> Path:
    """Return the configured upload root as a resolved path."""
    # MedForensics registers the durable-storage abstraction. Meridian remains a
    # separate application and supplies its own private upload root.
    storage = current_app.extensions.get("private_storage")
    root = storage.directory("UPLOAD_FOLDER") if storage else Path(current_app.config["UPLOAD_FOLDER"]).resolve()
    root.mkdir(parents=True, exist_ok=True)
    return root


def case_storage_directory(case_id: int) -> Path:
    """Return and safely create a case-scoped evidence directory."""
    root = upload_root()
    directory = (root / "cases" / str(case_id)).resolve()
    if not directory.is_relative_to(root):
        raise ValueError("Unsafe case storage path.")
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def evidence_path(evidence: Evidence) -> Path:
    """Resolve a stored evidence path and reject traversal or path substitution."""
    if Path(evidence.stored_filename).name != evidence.stored_filename:
        raise ValueError("Unsafe stored evidence filename.")
    directory = case_storage_directory(evidence.case_id)
    path = (directory / evidence.stored_filename).resolve()
    if not path.is_relative_to(directory):
        raise ValueError("Unsafe stored evidence path.")
    return path


def sha256_file(path: Path) -> str:
    """Calculate a SHA-256 digest from file bytes without modifying the file."""
    digest = hashlib.sha256()
    with path.open("rb") as evidence_file:
        for chunk in iter(lambda: evidence_file.read(HASH_CHUNK_SIZE), b""):
            digest.update(chunk)
    return digest.hexdigest()


def add_audit_log(
    evidence: Evidence,
    action: str,
    actor: str | None,
    details: str | None = None,
) -> EvidenceAuditLog:
    """Stage an append-only audit entry for an evidence action."""
    if has_request_context() and current_user.is_authenticated:
        actor = current_user.username
    log = EvidenceAuditLog(
        evidence=evidence,
        action=action,
        actor=(actor or "Local Investigator")[:120],
        details=details,
    )
    db.session.add(log)
    return log


def store_evidence_file(
    case_id: int,
    file: FileStorage,
    metadata: dict,
    evidence_data: dict,
    *,
    commit: bool = True,
    audit_details: str | None = None,
) -> Evidence:
    """Save original bytes, hash them, and stage metadata plus upload audit."""
    stored_filename = f"{uuid4().hex}{metadata['file_extension']}"
    directory = case_storage_directory(case_id)
    destination = (directory / stored_filename).resolve()
    if not destination.is_relative_to(directory):
        raise ValueError("Unsafe evidence destination.")

    try:
        file.save(destination)
        evidence = Evidence(
            evidence_number=generate_evidence_number(),
            case_id=case_id,
            stored_filename=stored_filename,
            sha256_hash=sha256_file(destination),
            integrity_status="Verified",
            is_original=True,
            **metadata,
            **evidence_data,
        )
        evidence.collection_method = evidence.collection_method or "Authorized evidence upload"
        evidence.provenance = evidence.provenance or "Submitted through the authenticated case evidence intake."
        # Lazy import avoids initializing forensic-tool routes while the evidence
        # blueprint and storage service are themselves being imported.
        from app.forensic_tools.compatibility import compatible_tool_ids
        evidence.compatible_tools_json = json.dumps(compatible_tool_ids(evidence))
        db.session.add(evidence)
        add_audit_log(
            evidence,
            "Uploaded",
            evidence.uploaded_by,
            audit_details or f"{evidence.evidence_number} uploaded; SHA-256 recorded.",
        )
        if commit:
            db.session.commit()
        else:
            db.session.flush()
        return evidence
    except Exception:
        db.session.rollback()
        destination.unlink(missing_ok=True)
        raise


def verify_evidence_integrity(evidence: Evidence, actor: str | None) -> str:
    """Compare current bytes with the original hash without replacing it."""
    path = evidence_path(evidence)
    if not path.is_file():
        result = "Missing"
    else:
        result = "Verified" if sha256_file(path) == evidence.sha256_hash else "Mismatch"
    evidence.integrity_status = result
    add_audit_log(
        evidence,
        "Integrity Verified",
        actor,
        f"Integrity result for {evidence.evidence_number}: {result}.",
    )
    db.session.commit()
    return result


def delete_evidence_record(evidence: Evidence, actor: str | None) -> None:
    """Delete database metadata and the stored file with rollback restoration."""
    path = evidence_path(evidence)
    quarantined_path = None
    if path.is_file():
        quarantined_path = path.with_name(f".deleting-{uuid4().hex}")
        path.replace(quarantined_path)

    evidence_number = evidence.evidence_number
    try:
        add_audit_log(
            evidence,
            "Deleted",
            actor,
            f"Evidence {evidence_number} metadata and stored file deleted.",
        )
        db.session.flush()
        db.session.delete(evidence)
        db.session.commit()
    except Exception:
        db.session.rollback()
        if quarantined_path and quarantined_path.exists():
            quarantined_path.replace(path)
        raise

    if quarantined_path:
        quarantined_path.unlink(missing_ok=True)
