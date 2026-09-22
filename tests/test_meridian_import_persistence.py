"""Focused persistence lifecycle tests for offline Meridian package imports."""
import hashlib
import json
from io import BytesIO
from zipfile import ZIP_DEFLATED, ZipFile

from app.cases.services import create_case
from app.evidence import meridian_import
from app.evidence.meridian_import import import_package_to_case, validate_package
from app.extensions import db
from app.interoperability.meridian_package import MANIFEST_NAME, manifest_digest
from app.models import Evidence, MeridianPackageArtifactImport, MeridianPackageImport, User


def _case_and_actor():
    actor = db.session.scalar(db.select(User).where(User.username == "test-admin"))
    case = create_case(title="Meridian bridge", hospital_name="Synthetic Hospital",
                       incident_type="Other", description="Portable evidence import",
                       status="Open", priority="Medium", investigator_name=actor.display_name)
    db.session.commit()
    return case, actor


def _package():
    payloads = {"auth.log": b"2026-01-01 login ok\n", "network.csv": b"time,src,dst\n1,a,b\n"}
    artifacts = []
    categories = ("authentication", "firewall_network")
    formats = ("LOG", "CSV")
    for index, (filename, content) in enumerate(payloads.items()):
        artifacts.append({"artifact_id": f"ART-{index + 1}", "filename": filename,
                          "format": formats[index], "source_category": categories[index],
                          "record_count": 1, "sha256": hashlib.sha256(content).hexdigest()})
    manifest = {"package_schema_version": "1.0",
                "package_id": "MERIDIAN-PKG-SIM-2026-0099",
                "source_environment": "Meridian Care Hospital Digital Twin",
                "source_environment_version": "2.0",
                "source_run_reference": "SIM-2026-0099", "synthetic": True,
                "generator_version": "test", "artifacts": artifacts}
    manifest["manifest_sha256"] = manifest_digest(manifest)
    stream = BytesIO()
    with ZipFile(stream, "w", ZIP_DEFLATED) as archive:
        archive.writestr(MANIFEST_NAME, json.dumps(manifest, sort_keys=True))
        for filename, content in payloads.items():
            archive.writestr(filename, content)
    return stream.getvalue(), manifest


def test_successful_import_persists_package_counts_links_and_hash_chain(app):
    with app.app_context():
        case, actor = _case_and_actor()
        raw, manifest = _package()
        validated = validate_package(BytesIO(raw))
        result = import_package_to_case(validated, case, actor)

        package_row = db.session.get(MeridianPackageImport, result["import_id"])
        links = db.session.scalars(db.select(MeridianPackageArtifactImport)).all()
        assert result["status"] == "COMPLETE" and result["duplicate"] is False, result["error_summary"]
        assert (package_row.artifact_count, package_row.imported_count,
                package_row.skipped_count, package_row.failed_count) == (2, 2, 0, 0)
        assert package_row.completed_at is not None and len(links) == 2
        assert all(link.status == "IMPORTED" and link.evidence_id for link in links)
        assert {link.artifact_id: link.evidence_id for link in links} == {
            row["artifact_id"]: row["evidence_id"] for row in result["artifacts"]}
        assert result["manifest_sha256"] == manifest["manifest_sha256"]
        assert result["package_sha256"] == hashlib.sha256(raw).hexdigest()
        assert all(db.session.get(Evidence, link.evidence_id).sha256_hash == link.source_sha256
                   for link in links)


def test_persistent_duplicate_does_not_create_rows_or_evidence(app):
    with app.app_context():
        case, actor = _case_and_actor()
        raw, _ = _package()
        validated = validate_package(BytesIO(raw))
        first = import_package_to_case(validated, case, actor)
        second = import_package_to_case(validated, case, actor)
        assert second["duplicate"] is True and second["import_id"] == first["import_id"]
        assert db.session.scalar(db.select(db.func.count(MeridianPackageImport.id))) == 1
        assert db.session.scalar(db.select(db.func.count(Evidence.id))) == 2


def test_artifact_association_links_external_id_to_evidence_id(app):
    with app.app_context():
        case, actor = _case_and_actor()
        raw, _ = _package()
        result = import_package_to_case(validate_package(BytesIO(raw)), case, actor)
        link = db.session.scalar(db.select(MeridianPackageArtifactImport).where(
            MeridianPackageArtifactImport.artifact_id == "ART-1"))
        assert link.package_import_id == result["import_id"]
        assert link.evidence_id in result["evidence_ids"]
        assert db.session.get(Evidence, link.evidence_id) is not None


def test_manifest_zip_and_stored_evidence_hash_chain(app):
    with app.app_context():
        case, actor = _case_and_actor()
        raw, manifest = _package()
        validated = validate_package(BytesIO(raw))
        result = import_package_to_case(validated, case, actor)
        assert result["manifest_sha256"] == manifest_digest(manifest)
        assert result["package_sha256"] == hashlib.sha256(raw).hexdigest()
        for link in db.session.scalars(db.select(MeridianPackageArtifactImport)):
            assert link.source_sha256 == db.session.get(Evidence, link.evidence_id).sha256_hash


def test_controlled_ingestion_failure_is_durable_and_rolls_back_evidence(app, monkeypatch):
    with app.app_context():
        case, actor = _case_and_actor()
        raw, _ = _package()
        validated = validate_package(BytesIO(raw))
        real_store = meridian_import.store_evidence_file
        calls = {"count": 0}

        def fail_second(*args, **kwargs):
            calls["count"] += 1
            if calls["count"] == 2:
                raise RuntimeError("private internal failure detail")
            return real_store(*args, **kwargs)

        monkeypatch.setattr(meridian_import, "store_evidence_file", fail_second)
        result = import_package_to_case(validated, case, actor)
        package_row = db.session.get(MeridianPackageImport, result["import_id"])
        assert result["status"] == "FAILED" and result["failed_count"] == 2
        assert result["imported_count"] == 0 and package_row.completed_at is not None
        assert db.session.scalar(db.select(db.func.count(Evidence.id))) == 0
        assert all(row.status == "FAILED" and row.evidence_id is None
                   for row in package_row.artifacts)
        assert "private internal failure detail" not in result["error_summary"]
