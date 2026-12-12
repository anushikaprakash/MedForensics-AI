"""Authorized, non-destructive file/logical acquisition into a verified RAW/DD image."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from uuid import uuid4

from flask import current_app
from sqlalchemy import text
from werkzeug.datastructures import FileStorage
from werkzeug.utils import secure_filename

from app.evidence.services import add_audit_log, case_storage_directory, generate_evidence_number, sha256_file
from app.extensions import db
from app.models import Evidence, ForensicAcquisition, ForensicAcquisitionEvent, utc_now
from app.security.audit import record_event

from .adapters.base import ToolValidationError
from .compatibility import DISK_EXTENSIONS, MEMORY_EXTENSIONS, compatible_tool_ids


COPY_CHUNK_SIZE = 1024 * 1024


def acquisition_root() -> Path:
    root = Path(current_app.config["FORENSIC_ACQUISITION_ROOT"]).resolve()
    root.mkdir(parents=True, exist_ok=True)
    return root


def next_acquisition_reference() -> str:
    year = utc_now().year
    number = db.session.execute(text(
        "INSERT INTO forensic_acquisition_sequences(year,last_number) VALUES(:year,1) "
        "ON CONFLICT(year) DO UPDATE SET last_number=last_number+1 RETURNING last_number"
    ), {"year": year}).scalar_one()
    return f"ACQ-{year}-{number:06d}"


def capability_status() -> dict:
    e01_tool = shutil.which("ewfacquire.exe") or shutil.which("ewfacquire")
    return {
        "raw_dd": "AVAILABLE — read-only source stream and byte-for-byte verification",
        "e01": "E01 ACQUISITION TOOL NOT INSTALLED" if not e01_tool else "E01 TOOL DETECTED — CREATION NOT ENABLED IN THIS BUILD",
        "physical": "PHYSICAL DEVICE / VOLUME ACQUISITION NOT ENABLED — no verified raw-device workflow",
    }


def _event(acquisition: ForensicAcquisition, stage: str, detail: str) -> None:
    acquisition.status = stage
    db.session.add(ForensicAcquisitionEvent(
        acquisition=acquisition, stage=stage, detail=detail[:2000]
    ))
    db.session.commit()


def _validate_source(upload: FileStorage, evidence_type: str) -> tuple[str, str]:
    raw_name = (upload.filename or "").strip()
    if not raw_name or Path(raw_name).is_absolute() or Path(raw_name).name != raw_name:
        raise ToolValidationError("Select an authorized source with a safe filename.")
    filename = secure_filename(raw_name)
    if not filename:
        raise ToolValidationError("The source filename is invalid.")
    extension = Path(filename).suffix.lower()
    if evidence_type == "Memory Evidence" and extension not in MEMORY_EXTENSIONS - {".dd"}:
        raise ToolValidationError("Memory acquisition requires a genuine RAW, MEM, VMEM, DMP, or LiME source image.")
    if evidence_type == "Disk / Logical Forensic Image" and extension not in DISK_EXTENSIONS:
        raise ToolValidationError("Disk/logical acquisition requires an existing disk image or supported logical image/file-set source.")
    return filename, extension


def create_raw_acquisition(*, case, upload: FileStorage, source_description: str,
                           source_type: str, evidence_type: str, notes: str | None,
                           user, authorization_confirmed: bool) -> ForensicAcquisition:
    if not authorization_confirmed:
        raise ToolValidationError("Authorization confirmation is required before acquisition.")
    if source_type not in {"AUTHORIZED_SOURCE_FILE", "LOGICAL_EVIDENCE"}:
        raise ToolValidationError("This source type is not enabled for safe local acquisition.")
    filename, _extension = _validate_source(upload, evidence_type)
    reference = next_acquisition_reference()
    acquisition = ForensicAcquisition(
        acquisition_reference=reference, case_id=case.id,
        source_description=source_description.strip()[:300], source_type=source_type,
        source_original_filename=filename, image_format="RAW/DD", status="PREPARED",
        integrity_status="Not Checked", acquisition_method="Read-only logical byte-stream acquisition",
        acquisition_tool="MedForensics RAW/DD Acquirer v1", operator_user_id=user.id,
        operator_snapshot=user.username, authorization_confirmed=True,
        notes=(notes or "").strip()[:4000] or None,
        provenance="Authorized source supplied through authenticated local acquisition intake; source opened read-only.",
    )
    db.session.add(acquisition)
    db.session.commit()

    staging_dir = (acquisition_root() / "staging").resolve()
    staging_dir.mkdir(parents=True, exist_ok=True)
    staging = (staging_dir / f"{uuid4().hex}.source").resolve()
    if not staging.is_relative_to(acquisition_root()):
        raise ToolValidationError("Unsafe acquisition staging path.")
    stored_name = f"{uuid4().hex}.dd"
    destination = (case_storage_directory(case.id) / stored_name).resolve()
    if not destination.is_relative_to(case_storage_directory(case.id)):
        raise ToolValidationError("Unsafe forensic image destination.")

    try:
        _event(acquisition, "READING SOURCE", "The authorized source was opened for read-only hashing.")
        upload.save(staging)
        source_size = staging.stat().st_size
        if source_size <= 0:
            raise ToolValidationError("Empty sources cannot be acquired.")
        if source_size > int(current_app.config["MAX_CONTENT_LENGTH"]):
            raise ToolValidationError("The source exceeds the configured local acquisition limit.")
        source_hash = sha256_file(staging)
        acquisition.source_size = source_size
        acquisition.source_sha256 = source_hash
        db.session.commit()

        _event(acquisition, "WRITING IMAGE", "A new destination was created and the source bytes were copied sequentially.")
        with staging.open("rb") as source_stream, destination.open("xb") as image_stream:
            shutil.copyfileobj(source_stream, image_stream, length=COPY_CHUNK_SIZE)

        _event(acquisition, "HASHING", "The completed RAW/DD image was hashed independently.")
        image_size = destination.stat().st_size
        image_hash = sha256_file(destination)
        acquisition.image_size = image_size
        acquisition.image_sha256 = image_hash
        db.session.commit()

        _event(acquisition, "VERIFYING", "Source and image sizes and SHA-256 values were compared; the source was re-hashed.")
        source_after_hash = sha256_file(staging)
        verified = (
            source_size == image_size
            and source_hash == image_hash
            and source_hash == source_after_hash
        )
        if not verified:
            raise ToolValidationError("Image verification failed; no evidence record was created.")

        display_name = f"{Path(filename).stem}-forensic.dd"
        evidence = Evidence(
            evidence_number=generate_evidence_number(), case_id=case.id,
            original_filename=display_name, stored_filename=stored_name,
            file_extension=".dd", mime_type="application/x-raw-disk-image",
            file_size=image_size, sha256_hash=image_hash, evidence_type=evidence_type,
            source_system=source_description.strip()[:150],
            description=f"Verified RAW/DD forensic acquisition from authorized source {filename}.",
            uploaded_by=user.username, uploaded_at=utc_now(), integrity_status="Verified",
            is_original=True, notes=(notes or "").strip()[:4000] or None,
            detected_format="RAW/DD IMAGE", collection_method=acquisition.acquisition_method,
            collected_at=acquisition.started_at,
            acquisition_information=f"{reference}; source {filename}; source/image SHA-256 verified equal.",
            provenance=f"{reference} → read-only source hash → RAW/DD copy → image hash → byte-for-byte verification.",
        )
        evidence.compatible_tools_json = json.dumps(compatible_tool_ids(evidence))
        db.session.add(evidence)
        db.session.flush()
        add_audit_log(
            evidence, "Uploaded", user.username,
            f"Created by verified forensic acquisition {reference}; original authorized source was not modified.",
        )
        acquisition.evidence_id = evidence.id
        acquisition.image_filename = display_name
        acquisition.integrity_status = "Verified"
        acquisition.status = "COMPLETE"
        acquisition.completed_at = utc_now()
        db.session.add(ForensicAcquisitionEvent(
            acquisition=acquisition, stage="COMPLETE",
            detail=f"Evidence {evidence.evidence_number} created; source and image integrity verified.",
        ))
        record_event(
            "Forensic acquisition completed", "Forensic Acquisition", "Success",
            case_id=case.id, target_type="ForensicAcquisition", target_id=acquisition.id,
            target_reference=reference,
            details={"evidence": evidence.evidence_number, "format": "RAW/DD", "integrity": "Verified"},
            commit=False,
        )
        db.session.commit()
        return acquisition
    except Exception as exc:
        db.session.rollback()
        destination.unlink(missing_ok=True)
        failed = db.session.get(ForensicAcquisition, acquisition.id)
        if failed is not None:
            failed.status = "FAILED"
            failed.integrity_status = "Mismatch" if failed.image_sha256 else "Not Checked"
            failed.error_summary = str(exc)[:1500]
            failed.completed_at = utc_now()
            db.session.add(ForensicAcquisitionEvent(
                acquisition=failed, stage="FAILED", detail=failed.error_summary,
            ))
            record_event(
                "Forensic acquisition failed", "Forensic Acquisition", "Failed",
                case_id=case.id, target_type="ForensicAcquisition", target_id=failed.id,
                target_reference=failed.acquisition_reference,
                details={"error_type": type(exc).__name__}, commit=False,
            )
            db.session.commit()
        raise
    finally:
        staging.unlink(missing_ok=True)
