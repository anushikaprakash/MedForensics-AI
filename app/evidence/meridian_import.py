"""Offline Meridian ZIP validation and ingestion through the evidence service."""
from io import BytesIO
from pathlib import PurePosixPath
from zipfile import BadZipFile, ZipFile
import hashlib
import json
import stat

from sqlalchemy.exc import IntegrityError
from werkzeug.datastructures import FileStorage

from app.evidence.services import evidence_path, store_evidence_file
from app.evidence.validators import validate_upload
from app.extensions import db
from app.interoperability.meridian_package import MANIFEST_NAME, PackageValidationError, validate_manifest
from app.models import Evidence, MeridianPackageArtifactImport, MeridianPackageImport, utc_now
from app.security.audit import record_event

MAX_PACKAGE_BYTES = 25 * 1024 * 1024
MAX_EXPANDED_BYTES = 50 * 1024 * 1024
MAX_MEMBERS = 25


class MeridianImportError(ValueError):
    pass


def validate_package(file):
    raw = file.read(MAX_PACKAGE_BYTES + 1)
    if len(raw) > MAX_PACKAGE_BYTES:
        raise MeridianImportError("Package exceeds the 25 MB limit.")
    try:
        archive = ZipFile(BytesIO(raw))
        members = archive.infolist()
    except BadZipFile as error:
        raise MeridianImportError("The file is not a valid ZIP package.") from error
    names = [row.filename for row in members]
    if not members or len(members) > MAX_MEMBERS or len(names) != len(set(names)):
        raise MeridianImportError("ZIP member list is invalid or duplicated.")
    if names.count(MANIFEST_NAME) != 1:
        raise MeridianImportError("Package must contain exactly one evidence manifest.")
    if sum(row.file_size for row in members) > MAX_EXPANDED_BYTES:
        raise MeridianImportError("Expanded package exceeds the 50 MB limit.")
    for row in members:
        path = PurePosixPath(row.filename)
        if (path.is_absolute() or len(path.parts) != 1 or path.name != row.filename
                or ".." in path.parts or ":" in row.filename or row.is_dir()):
            raise MeridianImportError("ZIP contains an unsafe or nested member name.")
        if stat.S_ISLNK(row.external_attr >> 16):
            raise MeridianImportError("ZIP symbolic links are not allowed.")
    try:
        manifest = validate_manifest(json.loads(archive.read(MANIFEST_NAME)))
    except (KeyError, json.JSONDecodeError, PackageValidationError) as error:
        raise MeridianImportError(str(error)) from error
    declared = {row["filename"] for row in manifest["artifacts"]}
    if set(names) != {MANIFEST_NAME} | declared:
        raise MeridianImportError("ZIP contains missing or undeclared members.")
    contents = {}
    for row in manifest["artifacts"]:
        content = archive.read(row["filename"])
        if hashlib.sha256(content).hexdigest() != row["sha256"]:
            raise MeridianImportError(f"Artifact integrity mismatch: {row['filename']}.")
        contents[row["artifact_id"]] = (row, content)
    return {"valid": True, "manifest": manifest, "contents": contents,
            "package_sha256": hashlib.sha256(raw).hexdigest()}


def _identity_query(manifest, case_id):
    return db.select(MeridianPackageImport).where(
        MeridianPackageImport.case_id == case_id,
        MeridianPackageImport.package_id == manifest["package_id"],
        MeridianPackageImport.manifest_sha256 == manifest["manifest_sha256"],
    )


def _result(package_import, *, duplicate=False, package_sha256=None):
    artifacts = sorted(package_import.artifacts, key=lambda row: row.id)
    return {
        "import_id": package_import.id, "package_id": package_import.package_id,
        "case_id": package_import.case_id, "status": package_import.status,
        "duplicate": duplicate, "artifact_count": package_import.artifact_count,
        "imported_count": package_import.imported_count,
        "skipped_count": package_import.skipped_count,
        "failed_count": package_import.failed_count,
        "evidence_ids": [row.evidence_id for row in artifacts if row.evidence_id],
        "artifacts": [{"artifact_id": row.artifact_id, "status": row.status,
                       "evidence_id": row.evidence_id, "source_category": row.source_category,
                       "source_sha256": row.source_sha256, "error_summary": row.error_summary}
                      for row in artifacts],
        "manifest_sha256": package_import.manifest_sha256,
        "package_sha256": package_sha256,
        "error_summary": package_import.error_summary,
    }


def _audit(action, outcome, package_import, actor, details=None):
    record_event(action, "Evidence", outcome, user=actor, case_id=package_import.case_id,
                 target_type="MeridianPackageImport", target_id=package_import.id,
                 target_reference=package_import.package_id, details=details)


def _set_counts(package_import):
    statuses = [row.status for row in package_import.artifacts]
    package_import.artifact_count = len(statuses)
    package_import.imported_count = statuses.count("IMPORTED")
    package_import.skipped_count = statuses.count("SKIPPED")
    package_import.failed_count = statuses.count("FAILED")


def import_package_to_case(validated, case, actor):
    """Persist a validated package lifecycle and ingest artifacts as Evidence."""
    manifest = validated["manifest"]
    existing = db.session.scalar(_identity_query(manifest, case.id))
    if existing is not None:
        _audit("Meridian duplicate package prevented", "Prevented", existing, actor)
        return _result(existing, duplicate=True, package_sha256=validated.get("package_sha256"))

    package_import = MeridianPackageImport(
        package_id=manifest["package_id"], manifest_sha256=manifest["manifest_sha256"],
        package_schema_version=manifest["package_schema_version"],
        source_environment=manifest["source_environment"],
        source_run_reference=manifest["source_run_reference"], case_id=case.id,
        imported_by_user_id=getattr(actor, "id", None), status="IMPORTING",
        artifact_count=len(manifest["artifacts"]), imported_count=0,
        skipped_count=0, failed_count=0)
    for descriptor in manifest["artifacts"]:
        package_import.artifacts.append(MeridianPackageArtifactImport(
            artifact_id=descriptor["artifact_id"], source_category=descriptor["source_category"],
            source_sha256=descriptor["sha256"], status="PENDING"))
    db.session.add(package_import)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        existing = db.session.scalar(_identity_query(manifest, case.id))
        if existing is None:
            raise MeridianImportError("Package import identity conflict could not be resolved.")
        _audit("Meridian duplicate package prevented", "Prevented", existing, actor)
        return _result(existing, duplicate=True, package_sha256=validated.get("package_sha256"))

    _audit("Meridian package import started", "Success", package_import, actor)
    stored_paths = []
    current_artifact_id = None
    integrity_failure = False
    try:
        associations = {row.artifact_id: row for row in package_import.artifacts}
        for artifact_id, (descriptor, content) in validated["contents"].items():
            current_artifact_id = artifact_id
            association = associations[artifact_id]
            duplicate_evidence = db.session.scalar(db.select(Evidence).where(
                Evidence.case_id == case.id, Evidence.sha256_hash == descriptor["sha256"],
                Evidence.notes.ilike(f"%artifact {artifact_id};%")))
            if duplicate_evidence is not None:
                association.evidence_id = duplicate_evidence.id
                association.status = "SKIPPED"
                continue
            mime_types = {
                "JSON": "application/json", "CSV": "text/csv", "LOG": "text/plain",
                "TXT": "text/plain", "PCAP": "application/vnd.tcpdump.pcap",
                "PNG": "image/png", "ZIP": "application/zip",
            }
            upload = FileStorage(stream=BytesIO(content), filename=descriptor["filename"],
                                 content_type=mime_types[descriptor["format"]])
            metadata = validate_upload(upload, 10 * 1024 * 1024)
            evidence_types = {
                "PCAP": "Network Capture Evidence",
                "PNG": "Metadata-Bearing Evidence",
                "ZIP": "Disk / Logical Forensic Image",
                "JSON": "Structured Log / Audit Evidence",
                "CSV": "Structured Log / Audit Evidence",
                "LOG": "Structured Log / Audit Evidence",
                "TXT": "General File Evidence",
            }
            item = store_evidence_file(
                case.id, upload, metadata,
                {"evidence_type": evidence_types[descriptor["format"]], "source_system": "Meridian Care Hospital Digital Twin",
                 "description": f"Synthetic {descriptor['source_category'].replace('_', ' ')} evidence imported from a verified portable package.",
                 "uploaded_by": actor.display_name,
                 "notes": f"Meridian package {manifest['package_id']}; run {manifest['source_run_reference']}; artifact {artifact_id}; source category {descriptor['source_category']}; synthetic=true."},
                commit=False,
                audit_details=f"Synthetic evidence imported from {manifest['package_id']}; source artifact {artifact_id}.")
            stored_paths.append(evidence_path(item))
            if item.sha256_hash != descriptor["sha256"]:
                integrity_failure = True
                raise MeridianImportError(f"Artifact {artifact_id} failed integrity verification.")
            association.evidence_id = item.id
            association.status = "IMPORTED"

        _set_counts(package_import)
        package_import.status = "COMPLETE" if package_import.failed_count == 0 else "PARTIAL"
        package_import.completed_at = utc_now()
        db.session.commit()
        action = ("Meridian package import completed" if package_import.status == "COMPLETE"
                  else "Meridian package import partial")
        _audit(action, "Success" if package_import.status == "COMPLETE" else "Warning",
               package_import, actor)
    except Exception as error:
        db.session.rollback()
        for path in stored_paths:
            path.unlink(missing_ok=True)
        package_import = db.session.get(MeridianPackageImport, package_import.id)
        safe_summary = (str(error) if isinstance(error, MeridianImportError)
                        else f"Artifact {current_artifact_id or 'unknown'} failed evidence ingestion.")[:300]
        for association in package_import.artifacts:
            association.evidence_id = None
            association.status = "FAILED"
            association.error_summary = (safe_summary if association.artifact_id == current_artifact_id
                                         else "Package ingestion rolled back.")
        _set_counts(package_import)
        package_import.status = "FAILED"
        package_import.completed_at = utc_now()
        package_import.error_summary = safe_summary
        db.session.commit()
        if integrity_failure:
            _audit("Meridian package integrity failure", "Failure", package_import, actor, safe_summary)
        _audit("Meridian package import failed", "Failure", package_import, actor, safe_summary)
    return _result(package_import, package_sha256=validated.get("package_sha256"))
