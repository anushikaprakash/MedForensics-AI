"""Phase 8 bridge from generated artifacts to existing case/evidence services."""

from io import BytesIO
from pathlib import Path
import hashlib

from werkzeug.datastructures import FileStorage

from app.cases.services import create_case, normalized_optional
from app.evidence.services import evidence_path, store_evidence_file
from app.evidence.validators import validate_upload
from app.extensions import db
from app.models import Case, CaseAssignment
from app.security.audit import record_event
from app.security.permissions import can_write_case

from .evidence_generation import (
    EVIDENCE_GENERATOR_VERSION, EvidenceGenerationError, load_artifact_manifest,
    run_artifact_directory,
)
from .models import EvidenceArtifactImport, SimulationSession
from .scenario_library import ScenarioDefinitionError, scenario_definition


class DigitalTwinImportError(RuntimeError):
    """Safe failure for unauthorized, incomplete, duplicate, or altered imports."""


MIME_TYPES = {".json": "application/json", ".csv": "text/csv", ".log": "text/plain", ".txt": "text/plain"}
EVIDENCE_TYPES = {
    "authentication": "Authentication Log", "firewall_network": "Firewall Log",
    "ehr_audit": "EHR Access Log", "file_activity": "Hospital Server Log",
    "system_application": "Hospital Server Log", "device_telemetry": "Medical Device Log",
}


def _authorized_actor(actor):
    if actor is None or not getattr(actor, "is_active", False) or actor.role not in {"Administrator", "Investigator"}:
        raise PermissionError("Only an active Administrator or Investigator can import simulation evidence.")


def _safe_case_text(run, title=None, description=None):
    default_title = f"Meridian Synthetic Cyber Investigation — {run.session_reference}"
    clean_title = " ".join(str(title or default_title).split())
    clean_description = normalized_optional(description) or (
        f"Synthetic cybersecurity investigation sourced from Meridian Care Hospital Digital Twin run {run.session_reference}."
    )
    if not clean_title or len(clean_title) > 150 or len(clean_description) > 4000:
        raise DigitalTwinImportError("Case title or description is invalid.")
    forbidden = {run.scenario_code.lower()}
    try:
        forbidden.add(scenario_definition(run.scenario_code).name.lower())
    except ScenarioDefinitionError:
        # Normal-behaviour baselines are valid Phase 7 sources but are not
        # registered attack scenarios.
        pass
    combined = f"{clean_title} {clean_description}".lower()
    if any(value in combined for value in forbidden):
        raise DigitalTwinImportError("Case text must not reveal the protected scenario identity.")
    return clean_title, clean_description


def _preflight(run, actor=None):
    if run is None or run.status != "Completed" or not run.is_synthetic:
        raise DigitalTwinImportError("Only a completed synthetic Simulation Run can be imported.")
    try:
        manifest = load_artifact_manifest(run.session_reference)
        directory = run_artifact_directory(run.session_reference)
    except EvidenceGenerationError as error:
        raise DigitalTwinImportError(str(error)) from error
    if manifest.get("status") != "COMPLETE" or manifest.get("ingestion_status") != "NOT_INGESTED":
        raise DigitalTwinImportError("The artifact set is not a complete pre-ingestion set.")
    if manifest.get("generation_version") != EVIDENCE_GENERATOR_VERSION or manifest.get("run_reference") != run.session_reference:
        raise DigitalTwinImportError("Artifact manifest provenance does not match the Simulation Run.")
    artifacts = []
    for descriptor in manifest.get("artifacts", []):
        filename = descriptor.get("filename", "")
        if Path(filename).name != filename:
            raise DigitalTwinImportError("Artifact manifest contains an unsafe filename.")
        path = (directory / filename).resolve()
        if not path.is_relative_to(directory) or not path.is_file():
            raise DigitalTwinImportError(f"Generated artifact is missing or unsafe: {filename}.")
        content = path.read_bytes()
        actual = hashlib.sha256(content).hexdigest()
        if actual != descriptor.get("content_sha256"):
            record_event("Digital Twin artifact pre-ingestion hash mismatch", "Digital Twin", "Failed",
                         user=actor,
                         target_type="SimulationSession", target_id=run.id,
                         target_reference=run.session_reference,
                         details={"artifact_id": descriptor.get("artifact_id"), "expected_sha256": descriptor.get("content_sha256"), "actual_sha256": actual})
            raise DigitalTwinImportError(f"Pre-ingestion integrity verification failed for {filename}.")
        if descriptor.get("source_category") not in EVIDENCE_TYPES:
            raise DigitalTwinImportError("Artifact source category is unsupported for evidence ingestion.")
        artifacts.append((descriptor, content))
    if not artifacts or len(artifacts) != manifest.get("artifact_count"):
        raise DigitalTwinImportError("Artifact manifest count does not match the complete artifact set.")
    return manifest, artifacts


def _duplicates(case_id, artifacts):
    existing = db.session.scalars(
        db.select(EvidenceArtifactImport).where(EvidenceArtifactImport.case_id == case_id)
    ).all()
    keys = {(row.artifact_id, row.artifact_sha256) for row in existing}
    return {item[0]["artifact_id"] for item in artifacts if (item[0]["artifact_id"], item[0]["content_sha256"]) in keys}


def _import_to_case(run, case, artifacts, actor, *, case_created=False):
    duplicate_ids = _duplicates(case.id, artifacts)
    imported = []
    stored_paths = []
    requested = len(artifacts)
    try:
        for descriptor, content in artifacts:
            if descriptor["artifact_id"] in duplicate_ids:
                continue
            filename = descriptor["filename"]
            extension = Path(filename).suffix.lower()
            file = FileStorage(stream=BytesIO(content), filename=filename, content_type=MIME_TYPES[extension])
            metadata = validate_upload(file, 10 * 1024 * 1024)
            item = store_evidence_file(
                case.id, file, metadata,
                {"evidence_type": EVIDENCE_TYPES[descriptor["source_category"]],
                 "source_system": f"Meridian Digital Twin / {run.session_reference}",
                 "description": f"Synthetic {descriptor['source_category'].replace('_', ' ')} artifact from Meridian Care Hospital Digital Twin.",
                 "uploaded_by": actor.display_name,
                 "notes": f"Imported from artifact {descriptor['artifact_id']}; pre-ingestion SHA-256 {descriptor['content_sha256']}."},
                commit=False,
                audit_details=f"Synthetic artifact {descriptor['artifact_id']} imported from {run.session_reference}; SHA-256 recorded.",
            )
            stored_paths.append(evidence_path(item))
            if item.sha256_hash != descriptor["content_sha256"]:
                raise DigitalTwinImportError(f"Official evidence hash mismatch for {filename}.")
            link = EvidenceArtifactImport(
                simulation_session_id=run.id, case_id=case.id, evidence_id=item.id,
                artifact_id=descriptor["artifact_id"], artifact_sha256=descriptor["content_sha256"],
                generated_filename=filename, source_category=descriptor["source_category"],
                imported_by_id=actor.id,
            )
            db.session.add(link); db.session.flush()
            imported.append({"artifact_id": descriptor["artifact_id"], "evidence_id": item.id,
                             "evidence_number": item.evidence_number, "sha256": item.sha256_hash,
                             "integrity_status": item.integrity_status})
        db.session.commit()
    except Exception as error:
        db.session.rollback()
        for path in stored_paths:
            path.unlink(missing_ok=True)
        durable_case_id = None if case_created else getattr(case, "id", None)
        record_event("Digital Twin evidence import failed", "Digital Twin", "Failed", user=actor,
                     case_id=durable_case_id, target_type="SimulationSession", target_id=run.id,
                     target_reference=run.session_reference, details={"failure_type": type(error).__name__})
        if isinstance(error, (DigitalTwinImportError, ValueError)):
            raise DigitalTwinImportError(str(error)) from error
        raise DigitalTwinImportError("Digital Twin evidence import failed atomically.") from error
    for artifact_id in sorted(duplicate_ids):
        record_event("Duplicate Digital Twin artifact skipped", "Digital Twin", user=actor,
                     case_id=case.id, target_type="SimulationSession", target_id=run.id,
                     target_reference=run.session_reference, details={"artifact_id": artifact_id})
    record_event("Simulation evidence attached to case", "Digital Twin", user=actor,
                 case_id=case.id, target_type="SimulationSession", target_id=run.id,
                 target_reference=run.session_reference,
                 details={"case_number": case.case_number, "requested": requested,
                          "imported": len(imported), "skipped": len(duplicate_ids), "failed": 0})
    return {"run_reference": run.session_reference, "case_id": case.id,
            "case_number": case.case_number, "case_created": case_created,
            "artifacts_requested": requested, "artifacts_imported": len(imported),
            "artifacts_skipped": len(duplicate_ids), "artifacts_failed": 0,
            "evidence": imported, "status": "IMPORTED" if imported else "ALREADY_IMPORTED"}


def create_case_from_simulation(run, actor, *, title=None, description=None):
    _authorized_actor(actor)
    manifest, artifacts = _preflight(run, actor)
    clean_title, clean_description = _safe_case_text(run, title, description)
    record_event("Digital Twin case creation requested", "Digital Twin", user=actor,
                 target_type="SimulationSession", target_id=run.id, target_reference=run.session_reference)
    case = create_case(title=clean_title, hospital_name="Meridian Care Hospital (Synthetic)",
                       incident_type="Other", description=clean_description, status="Open",
                       priority="Medium", investigator_name=actor.display_name)
    db.session.flush()
    db.session.add(CaseAssignment(case_id=case.id, user_id=actor.id, access_level="Owner", assigned_by_id=actor.id))
    result = _import_to_case(run, case, artifacts, actor, case_created=True)
    record_event("Case created from Digital Twin simulation", "Digital Twin", user=actor,
                 case_id=case.id, target_type="SimulationSession", target_id=run.id,
                 target_reference=run.session_reference, details={"case_number": case.case_number})
    return result


def attach_simulation_to_case(run, case, actor):
    _authorized_actor(actor)
    if case is None:
        raise DigitalTwinImportError("Investigation was not found.")
    if case.is_archived or not can_write_case(actor, case.id):
        raise PermissionError("The user cannot add evidence to this investigation.")
    _manifest, artifacts = _preflight(run, actor)
    return _import_to_case(run, case, artifacts, actor)


def import_status(run, case=None):
    statement = db.select(EvidenceArtifactImport).where(EvidenceArtifactImport.simulation_session_id == run.id)
    if case is not None:
        statement = statement.where(EvidenceArtifactImport.case_id == case.id)
    links = db.session.scalars(statement.order_by(EvidenceArtifactImport.id)).all()
    return {"status": "IMPORTED" if links else "NOT_IMPORTED", "imported_count": len(links),
            "case_numbers": sorted({row.case.case_number for row in links}),
            "evidence_numbers": [row.evidence.evidence_number for row in links]}
