"""Safe metadata/results-only investigation package generation and verification."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import os
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

from flask import current_app
from sqlalchemy import text

from app.claims.exporters import claims_csv
from app.detection.exporters import findings_csv
from app.extensions import db
from app.models import (
    Claim,
    DetectionRun,
    Evidence,
    InvestigationPackage,
    ReportGenerationRun,
    SecurityAuditLog,
    TimelineRun,
)
from app.reports.services import run_dir
from app.timeline.exporters import timeline_csv
from app.version import APP_VERSION

from .lineage import build_lineage


ARTIFACTS = {
    "case_summary": "case_summary.json",
    "evidence_manifest": "evidence_manifest.json",
    "timeline": "timeline.csv",
    "findings": "findings.csv",
    "claims": "claims.csv",
    "report_pdf": "report.pdf",
    "report_json": "report.json",
    "audit_summary": "audit_summary.csv",
    "lineage": "lineage.json",
}
DEFAULT_ARTIFACTS = tuple(ARTIFACTS)


class PackageServiceError(RuntimeError):
    pass


def digest_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def digest_file(path: Path) -> str:
    hasher = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def package_root() -> Path:
    root = Path(current_app.config["PACKAGE_FOLDER"]).resolve()
    root.mkdir(parents=True, exist_ok=True)
    return root


def package_path(package: InvestigationPackage) -> Path:
    root = package_root()
    path = (root / "cases" / str(package.case_id) / package.storage_filename).resolve()
    if root not in path.parents:
        raise PackageServiceError("Invalid investigation package storage path.")
    return path


def generate_reference(now=None) -> str:
    year = (now or datetime.now(timezone.utc)).year
    number = db.session.execute(
        text(
            "INSERT INTO investigation_package_sequences(year,last_number) VALUES(:year,1) "
            "ON CONFLICT(year) DO UPDATE SET last_number=last_number+1 RETURNING last_number"
        ),
        {"year": year},
    ).scalar_one()
    return f"PKG-{year}-{number:04d}"


def _json_bytes(value) -> bytes:
    return (json.dumps(value, sort_keys=True, indent=2, default=str) + "\n").encode("utf-8")


def _safe_csv(value) -> str:
    rendered = "" if value is None else str(value)
    return "'" + rendered if rendered.startswith(("=", "+", "-", "@", "\t", "\r")) else rendered


def _audit_csv(case_id: int) -> bytes:
    rows = db.session.scalars(
        db.select(SecurityAuditLog)
        .where(SecurityAuditLog.case_id == case_id)
        .order_by(SecurityAuditLog.created_at, SecurityAuditLog.id)
        .limit(10000)
    ).all()
    output = io.StringIO(newline="")
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(("Event Reference", "UTC Time", "Actor", "Action", "Category", "Outcome", "Target"))
    for row in rows:
        writer.writerow(tuple(_safe_csv(value) for value in (
            row.event_reference,
            row.created_at.isoformat(),
            row.username_snapshot,
            row.action,
            row.category,
            row.outcome,
            row.target_reference,
        )))
    return output.getvalue().encode("utf-8-sig")


def _latest(model, case_id: int):
    return db.session.scalar(
        db.select(model).where(
            model.case_id == case_id,
            model.status.in_(("Completed", "Completed With Warnings")),
        ).order_by(model.completed_at.desc(), model.id.desc())
    )


def build_artifacts(case, selected: tuple[str, ...]) -> tuple[dict[str, bytes], list[str], str]:
    invalid = set(selected) - set(ARTIFACTS)
    if invalid:
        raise PackageServiceError("One or more requested package artifacts are not supported.")
    evidence = db.session.scalars(
        db.select(Evidence).where(Evidence.case_id == case.id).order_by(Evidence.id)
    ).all()
    lineage = build_lineage(case)
    snapshot_source = {
        "case": {
            "number": case.case_number,
            "status": case.status,
            "priority": case.priority,
            "updated_at": case.updated_at,
            "archived": case.is_archived,
        },
        "evidence": [(item.evidence_number, item.sha256_hash, item.integrity_status) for item in evidence],
        "lineage_nodes": [(node["id"], node["type"], node["label"]) for node in lineage["nodes"]],
        "lineage_edges": [(edge["source"], edge["target"], edge["relationship"]) for edge in lineage["edges"]],
    }
    source_snapshot_hash = digest_bytes(
        json.dumps(snapshot_source, sort_keys=True, separators=(",", ":"), default=str).encode("utf-8")
    )
    artifacts: dict[str, bytes] = {}
    warnings: list[str] = []

    if "case_summary" in selected:
        artifacts[ARTIFACTS["case_summary"]] = _json_bytes({
            "case_number": case.case_number,
            "title": case.title,
            "hospital": case.hospital_name,
            "incident_type": case.incident_type,
            "status": case.status,
            "priority": case.priority,
            "description": case.description,
            "is_archived": case.is_archived,
            "synthetic_status": "SYNTHETIC ACADEMIC DEMONSTRATION" if "synthetic" in (case.hospital_name + " " + (case.description or "")).lower() else "Synthetic status not explicitly recorded",
            "application_version": APP_VERSION,
        })
    if "evidence_manifest" in selected:
        artifacts[ARTIFACTS["evidence_manifest"]] = _json_bytes({
            "case_number": case.case_number,
            "original_evidence_included": False,
            "evidence": [{
                "evidence_number": item.evidence_number,
                "original_filename": item.original_filename,
                "evidence_type": item.evidence_type,
                "source_system": item.source_system,
                "file_size": item.file_size,
                "sha256": item.sha256_hash,
                "integrity_status": item.integrity_status,
            } for item in evidence],
        })
    timeline = _latest(TimelineRun, case.id)
    if "timeline" in selected:
        if timeline:
            artifacts[ARTIFACTS["timeline"]] = timeline_csv(timeline).encode("utf-8")
        else:
            warnings.append("timeline.csv omitted because no completed timeline exists.")
    detection = _latest(DetectionRun, case.id)
    if "findings" in selected:
        if detection:
            artifacts[ARTIFACTS["findings"]] = findings_csv(detection).encode("utf-8")
        else:
            warnings.append("findings.csv omitted because no completed detection run exists.")
    if "claims" in selected:
        claims = db.session.scalars(db.select(Claim).where(Claim.case_id == case.id).order_by(Claim.id)).all()
        artifacts[ARTIFACTS["claims"]] = claims_csv(case, claims).encode("utf-8")
    report = _latest(ReportGenerationRun, case.id)
    if "report_pdf" in selected or "report_json" in selected:
        if report:
            directory = run_dir(report)
            candidates = {
                "report_pdf": directory / (report.pdf_filename or "report.pdf"),
                "report_json": directory / (report.json_filename or "report.json"),
            }
            for key in ("report_pdf", "report_json"):
                if key not in selected:
                    continue
                candidate = candidates[key].resolve()
                if directory.resolve() not in candidate.parents or not candidate.is_file():
                    warnings.append(f"{ARTIFACTS[key]} omitted because the generated report artifact is missing.")
                else:
                    artifacts[ARTIFACTS[key]] = candidate.read_bytes()
        else:
            warnings.append("Report artifacts omitted because no completed report exists.")
    if "audit_summary" in selected:
        artifacts[ARTIFACTS["audit_summary"]] = _audit_csv(case.id)
    if "lineage" in selected:
        safe_lineage = {
            "case": lineage["case"],
            "nodes": [{key: value for key, value in node.items() if key != "url"} for node in lineage["nodes"]],
            "edges": lineage["edges"],
            "warnings": lineage["warnings"],
        }
        artifacts[ARTIFACTS["lineage"]] = _json_bytes(safe_lineage)
    return artifacts, warnings, source_snapshot_hash


def create_package(case, user, selected: tuple[str, ...] = DEFAULT_ARTIFACTS) -> InvestigationPackage:
    artifacts, warnings, snapshot_hash = build_artifacts(case, tuple(selected))
    if not artifacts:
        raise PackageServiceError("No available artifacts were selected for the package.")
    reference = generate_reference()
    generated_at = datetime.now(timezone.utc)
    artifact_manifest = [
        {"filename": name, "sha256": digest_bytes(content), "size_bytes": len(content)}
        for name, content in sorted(artifacts.items())
    ]
    manifest_core = {
        "package_reference": reference,
        "case_number": case.case_number,
        "generated_at": generated_at.isoformat(),
        "application_version": APP_VERSION,
        "generated_by": user.username,
        "included_artifacts": artifact_manifest,
        "source_snapshot_hash": snapshot_hash,
        "synthetic_status": "Synthetic data only",
        "original_evidence_included": False,
        "disclaimer": "Derived investigation metadata/results for authorized review; not original evidence, legal proof, or clinical validation.",
        "warnings": warnings,
    }
    manifest_core["manifest_core_sha256"] = digest_bytes(
        json.dumps(manifest_core, sort_keys=True, separators=(",", ":")).encode("utf-8")
    )
    artifacts["package_manifest.json"] = _json_bytes(manifest_core)

    root = package_root()
    destination_dir = (root / "cases" / str(case.id)).resolve()
    if root not in destination_dir.parents:
        raise PackageServiceError("Invalid package destination.")
    destination_dir.mkdir(parents=True, exist_ok=True)
    destination = (destination_dir / f"{reference}.zip").resolve()
    descriptor, temporary_name = tempfile.mkstemp(prefix=f".{reference}-", suffix=".tmp", dir=destination_dir)
    os.close(descriptor)
    temporary = Path(temporary_name)
    try:
        with zipfile.ZipFile(temporary, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for name, content in sorted(artifacts.items()):
                safe_name = PurePosixPath(name)
                if safe_name.is_absolute() or len(safe_name.parts) != 1 or safe_name.name != name:
                    raise PackageServiceError("Unsafe package entry name rejected.")
                archive.writestr(name, content)
        with zipfile.ZipFile(temporary, "r") as archive:
            names = archive.namelist()
            if set(names) != set(artifacts) or any(PurePosixPath(name).is_absolute() or ".." in PurePosixPath(name).parts for name in names):
                raise PackageServiceError("Package ZIP content validation failed.")
        package_hash = digest_file(temporary)
        os.replace(temporary, destination)
        package = InvestigationPackage(
            package_reference=reference,
            case_id=case.id,
            storage_filename=destination.name,
            status="Completed With Warnings" if warnings else "Completed",
            sha256_hash=package_hash,
            source_snapshot_hash=snapshot_hash,
            included_artifacts_json=json.dumps(sorted(artifacts)),
            warning_summary="\n".join(warnings) or None,
            generated_by_id=user.id,
            generated_by=user.username,
            is_synthetic=True,
            generated_at=generated_at,
        )
        db.session.add(package)
        db.session.commit()
        return package
    except Exception:
        db.session.rollback()
        if destination.exists():
            destination.unlink()
        raise
    finally:
        if temporary.exists():
            temporary.unlink()


def verify_package(package: InvestigationPackage) -> str:
    path = package_path(package)
    package.verified_at = datetime.now(timezone.utc)
    package.integrity_status = (
        "Missing" if not path.is_file()
        else "Verified" if digest_file(path) == package.sha256_hash
        else "Mismatch"
    )
    db.session.commit()
    return package.integrity_status
