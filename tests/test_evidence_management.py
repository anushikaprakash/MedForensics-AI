import hashlib
import io
from datetime import datetime, timezone
from pathlib import Path

from app import create_app
from app.cases.services import create_case
from app.evidence.services import (
    evidence_path,
    generate_evidence_number,
    sha256_file,
    store_evidence_file,
)
from app.extensions import db
from app.models import Case, Evidence, EvidenceAuditLog


def case_data(**overrides):
    data = {
        "title": "Synthetic Evidence Investigation",
        "hospital_name": "Meridian Care Hospital (Synthetic)",
        "incident_type": "Ransomware",
        "description": "Synthetic Phase 4 case.",
        "status": "Open",
        "priority": "High",
        "investigator_name": "Test Investigator",
    }
    data.update(overrides)
    return data


def create_test_case(app, **overrides):
    with app.app_context():
        case = create_case(**case_data(**overrides))
        db.session.commit()
        return case.id


def upload_data(filename="firewall.csv", content=b"timestamp,event\n2026-01-01T00:00:00Z,blocked\n", mime="text/csv", **overrides):
    data = {
        "evidence_file": (io.BytesIO(content), filename, mime),
        "evidence_type": "Firewall Log",
        "source_system": "Firewall",
        "description": "Synthetic evidence for automated testing.",
        "uploaded_by": "Test Investigator",
        "notes": "No patient information.",
    }
    data.update(overrides)
    return data


def upload_evidence(client, case_id, **kwargs):
    return client.post(
        f"/cases/{case_id}/evidence/upload",
        data=upload_data(**kwargs),
        content_type="multipart/form-data",
        follow_redirects=True,
    )


def one_evidence(app):
    with app.app_context():
        item = db.session.scalar(db.select(Evidence))
        assert item is not None
        return item.id


def test_evidence_model_creation_and_case_relationship(app):
    case_id = create_test_case(app)
    with app.app_context():
        item = Evidence(
            evidence_number="EV-2026-9001",
            case_id=case_id,
            original_filename="synthetic.log",
            stored_filename="a" * 32 + ".log",
            file_extension=".log",
            mime_type="text/plain",
            file_size=12,
            sha256_hash="0" * 64,
            evidence_type="Hospital Server Log",
        )
        db.session.add(item)
        db.session.commit()
        assert item.case.id == case_id
        assert item.integrity_status == "Verified"
        assert item.is_original is True
        assert item in item.case.evidence_items


def test_evidence_number_generation_and_non_reuse_after_delete(app, client):
    with app.app_context():
        assert generate_evidence_number(datetime(2032, 1, 1, tzinfo=timezone.utc)) == "EV-2032-0001"
        assert generate_evidence_number(datetime(2032, 2, 1, tzinfo=timezone.utc)) == "EV-2032-0002"
        db.session.commit()

    case_id = create_test_case(app)
    upload_evidence(client, case_id)
    with app.app_context():
        first = db.session.scalar(db.select(Evidence))
        first_number = first.evidence_number
        db.session.delete(first)
        db.session.commit()
    upload_evidence(client, case_id, filename="second.txt", content=b"synthetic second", mime="text/plain", evidence_type="Incident Note")
    with app.app_context():
        second = db.session.scalar(db.select(Evidence))
        assert second.evidence_number != first_number


def test_all_allowed_file_types_upload_successfully(app, client):
    case_id = create_test_case(app)
    files = (
        ("firewall.csv", b"timestamp,event\n2026-01-01Z,blocked\n", "text/csv", "Firewall Log"),
        ("ehr.json", b'{"event":"synthetic"}', "application/json", "EHR Access Log"),
        ("notes.txt", b"Synthetic incident notes", "text/plain", "Incident Note"),
        ("server.log", b"2026-01-01 synthetic event", "text/plain", "Hospital Server Log"),
    )
    for filename, content, mime, evidence_type in files:
        response = upload_evidence(
            client,
            case_id,
            filename=filename,
            content=content,
            mime=mime,
            evidence_type=evidence_type,
        )
        assert response.status_code == 200
        assert b"uploaded and verified" in response.data
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count(Evidence.id))) == 4


def test_provided_synthetic_sample_files_upload_to_temporary_storage(app, client):
    case_id = create_test_case(app)
    samples = (
        ("firewall_log.csv", "text/csv", "Firewall Log"),
        ("ehr_access_log.json", "application/json", "EHR Access Log"),
        ("patient_monitor.log", "text/plain", "Medical Device Log"),
        ("incident_notes.txt", "text/plain", "Incident Note"),
    )
    for filename, mime, evidence_type in samples:
        content = (Path("sample_data") / filename).read_bytes()
        response = upload_evidence(
            client,
            case_id,
            filename=filename,
            content=content,
            mime=mime,
            evidence_type=evidence_type,
        )
        assert response.status_code == 200
        assert b"uploaded and verified" in response.data

    with app.app_context():
        items = db.session.scalars(db.select(Evidence)).all()
        assert len(items) == 4
        assert all(evidence_path(item).is_file() for item in items)
        assert all(item.integrity_status == "Verified" for item in items)


def test_unsupported_extension_and_mime_are_rejected(app, client):
    case_id = create_test_case(app)
    response = upload_evidence(client, case_id, filename="malware.exe", content=b"MZsynthetic", mime="application/x-msdownload")
    assert b"Only CSV, JSON, TXT, and LOG files are allowed." in response.data
    response = upload_evidence(client, case_id, filename="fake.csv", content=b"synthetic", mime="image/png")
    assert b"not valid for .csv evidence" in response.data
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count(Evidence.id))) == 0


def test_empty_binary_and_non_utf8_files_are_rejected(app, client):
    case_id = create_test_case(app)
    assert b"Empty evidence files are not allowed." in upload_evidence(client, case_id, content=b"").data
    assert b"Binary content is not allowed" in upload_evidence(client, case_id, content=b"abc\x00def").data
    assert b"UTF-8" in upload_evidence(client, case_id, content=b"\xff\xfe").data


def test_oversized_request_is_rejected_with_413(tmp_path, request):
    database_path = tmp_path / "oversize.db"
    application = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "test-secret",
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{database_path.as_posix()}",
            "UPLOAD_FOLDER": str(tmp_path / "uploads"),
            "WTF_CSRF_ENABLED": False,
            "MAX_CONTENT_LENGTH": 512,
        }
    )

    def close_oversize_database():
        with application.app_context():
            db.session.remove()
            db.drop_all()
            db.engine.dispose()

    request.addfinalizer(close_oversize_database)
    with application.app_context():
        db.create_all()
        from app.models import User
        user = User(username="size-admin", display_name="Size Administrator", role="Administrator", is_active=True)
        user.set_password("Granite Harbor 74! Lantern")
        db.session.add(user)
        case = create_case(**case_data())
        db.session.commit()
        case_id = case.id
        user_id = user.id
    oversized_client = application.test_client()
    with oversized_client.session_transaction() as session:
        session["_user_id"] = str(user_id)
        session["_fresh"] = True
        session["session_version"] = 1
        session["last_activity"] = __import__("time").time()
    response = oversized_client.post(
        f"/cases/{case_id}/evidence/upload",
        data=upload_data(content=b"x" * 2048),
        content_type="multipart/form-data",
    )
    assert response.status_code == 413


def test_hash_filename_original_name_and_original_bytes(app, client):
    case_id = create_test_case(app)
    original = b"timestamp,event\n2026-08-01T00:00:00Z,synthetic\n"
    upload_evidence(client, case_id, filename="Synthetic Firewall.csv", content=original)
    with app.app_context():
        item = db.session.scalar(db.select(Evidence))
        path = evidence_path(item)
        assert item.sha256_hash == hashlib.sha256(original).hexdigest()
        assert sha256_file(path) == item.sha256_hash
        assert item.original_filename == "Synthetic_Firewall.csv"
        assert item.stored_filename != item.original_filename
        assert item.stored_filename.endswith(".csv")
        assert len(Path(item.stored_filename).stem) == 32
        assert path.read_bytes() == original
        assert path.is_relative_to(Path(app.config["UPLOAD_FOLDER"]).resolve())


def test_duplicate_original_names_receive_unique_storage_names(app, client):
    case_id = create_test_case(app)
    upload_evidence(client, case_id)
    upload_evidence(client, case_id)
    with app.app_context():
        items = db.session.scalars(db.select(Evidence)).all()
        assert items[0].original_filename == items[1].original_filename
        assert items[0].stored_filename != items[1].stored_filename


def test_evidence_pages_and_missing_record(app, client):
    case_id = create_test_case(app)
    assert client.get(f"/cases/{case_id}/evidence").status_code == 200
    assert client.get(f"/cases/{case_id}/evidence/upload").status_code == 200
    upload_evidence(client, case_id)
    evidence_id = one_evidence(app)
    assert client.get(f"/evidence/{evidence_id}").status_code == 200
    assert client.get("/evidence/999999").status_code == 404


def test_search_type_and_integrity_filters(app, client):
    case_id = create_test_case(app)
    upload_evidence(client, case_id, filename="firewall.csv", evidence_type="Firewall Log", source_system="Firewall")
    upload_evidence(client, case_id, filename="incident.txt", content=b"synthetic note", mime="text/plain", evidence_type="Incident Note", source_system="Incident Desk")
    with app.app_context():
        note = db.session.scalar(db.select(Evidence).where(Evidence.original_filename == "incident.txt"))
        note.integrity_status = "Mismatch"
        db.session.commit()
    response = client.get(f"/cases/{case_id}/evidence", query_string={"search": "firewall"})
    assert b"firewall.csv" in response.data and b"incident.txt" not in response.data
    response = client.get(f"/cases/{case_id}/evidence", query_string={"type": "Incident Note"})
    assert b"incident.txt" in response.data and b"firewall.csv" not in response.data
    response = client.get(f"/cases/{case_id}/evidence", query_string={"integrity": "Mismatch"})
    assert b"incident.txt" in response.data and b"firewall.csv" not in response.data


def test_download_returns_attachment_and_creates_audit(app, client):
    case_id = create_test_case(app)
    original = b"synthetic download evidence"
    upload_evidence(client, case_id, filename="download.txt", content=original, mime="text/plain", evidence_type="Incident Note")
    evidence_id = one_evidence(app)
    response = client.get(f"/evidence/{evidence_id}/download")
    assert response.status_code == 200
    assert response.data == original
    assert "attachment" in response.headers["Content-Disposition"]
    assert "download.txt" in response.headers["Content-Disposition"]
    with app.app_context():
        actions = db.session.scalars(db.select(EvidenceAuditLog.action).where(EvidenceAuditLog.evidence_id == evidence_id)).all()
        assert "Downloaded" in actions


def test_integrity_verification_handles_verified_mismatch_and_missing(app, client):
    case_id = create_test_case(app)
    upload_evidence(client, case_id)
    evidence_id = one_evidence(app)

    response = client.post(f"/evidence/{evidence_id}/verify", follow_redirects=True)
    assert b"Integrity verification result: Verified" in response.data
    with app.app_context():
        item = db.session.get(Evidence, evidence_id)
        original_hash = item.sha256_hash
        evidence_path(item).write_bytes(b"modified synthetic copy")
    response = client.post(f"/evidence/{evidence_id}/verify", follow_redirects=True)
    assert b"Integrity verification result: Mismatch" in response.data
    with app.app_context():
        item = db.session.get(Evidence, evidence_id)
        assert item.sha256_hash == original_hash
        evidence_path(item).unlink()
    response = client.post(f"/evidence/{evidence_id}/verify", follow_redirects=True)
    assert b"Integrity verification result: Missing" in response.data
    with app.app_context():
        item = db.session.get(Evidence, evidence_id)
        assert item.integrity_status == "Missing"
        actions = db.session.scalars(db.select(EvidenceAuditLog.action).where(EvidenceAuditLog.evidence_id == evidence_id)).all()
        assert actions.count("Integrity Verified") == 3


def test_missing_download_returns_404(app, client):
    case_id = create_test_case(app)
    upload_evidence(client, case_id)
    evidence_id = one_evidence(app)
    with app.app_context():
        evidence_path(db.session.get(Evidence, evidence_id)).unlink()
    assert client.get(f"/evidence/{evidence_id}/download").status_code == 404
    with app.app_context():
        assert db.session.get(Evidence, evidence_id).integrity_status == "Missing"


def test_metadata_edit_changes_only_allowed_fields(app, client):
    case_id = create_test_case(app)
    upload_evidence(client, case_id)
    evidence_id = one_evidence(app)
    with app.app_context():
        item = db.session.get(Evidence, evidence_id)
        locked = (item.evidence_number, item.original_filename, item.stored_filename, item.sha256_hash, item.case_id, item.file_size)
    response = client.post(
        f"/evidence/{evidence_id}/edit",
        data={
            "evidence_type": "Network Log",
            "source_system": "Updated Synthetic Firewall",
            "description": "Updated safe description",
            "uploaded_by": "Updated Investigator",
            "notes": "Updated notes",
            "evidence_number": "EV-1999-0001",
            "original_filename": "changed.exe",
            "stored_filename": "outside.txt",
            "sha256_hash": "f" * 64,
            "case_id": 999,
            "file_size": 1,
        },
        follow_redirects=True,
    )
    assert b"metadata updated" in response.data
    with app.app_context():
        item = db.session.get(Evidence, evidence_id)
        assert item.evidence_type == "Network Log"
        assert item.source_system == "Updated Synthetic Firewall"
        assert (item.evidence_number, item.original_filename, item.stored_filename, item.sha256_hash, item.case_id, item.file_size) == locked
        actions = db.session.scalars(db.select(EvidenceAuditLog.action).where(EvidenceAuditLog.evidence_id == evidence_id)).all()
        assert "Metadata Updated" in actions


def test_delete_post_removes_file_and_record_but_retains_audit(app, client):
    case_id = create_test_case(app)
    upload_evidence(client, case_id)
    evidence_id = one_evidence(app)
    with app.app_context():
        item = db.session.get(Evidence, evidence_id)
        path = evidence_path(item)
        number = item.evidence_number
        assert path.exists()
    assert client.get(f"/evidence/{evidence_id}/delete").status_code in (404, 405)
    response = client.post(f"/evidence/{evidence_id}/delete", follow_redirects=True)
    assert b"was deleted safely" in response.data
    assert not path.exists()
    with app.app_context():
        assert db.session.get(Evidence, evidence_id) is None
        deletion_log = db.session.scalar(
            db.select(EvidenceAuditLog).where(EvidenceAuditLog.action == "Deleted")
        )
        assert deletion_log is not None
        assert deletion_log.evidence_id is None
        assert number in deletion_log.details


def test_delete_handles_missing_physical_file(app, client):
    case_id = create_test_case(app)
    upload_evidence(client, case_id)
    evidence_id = one_evidence(app)
    with app.app_context():
        evidence_path(db.session.get(Evidence, evidence_id)).unlink()
    assert client.post(f"/evidence/{evidence_id}/delete", follow_redirects=True).status_code == 200
    with app.app_context():
        assert db.session.get(Evidence, evidence_id) is None


def test_path_traversal_and_absolute_filenames_are_rejected(app, client):
    case_id = create_test_case(app)
    for filename in ("../escape.txt", "/tmp/escape.txt", "C:\\escape.txt"):
        response = upload_evidence(client, case_id, filename=filename, content=b"synthetic", mime="text/plain", evidence_type="Incident Note")
        assert b"unsafe path" in response.data
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count(Evidence.id))) == 0


def test_upload_and_view_audit_actions_are_recorded(app, client):
    case_id = create_test_case(app)
    upload_evidence(client, case_id)
    evidence_id = one_evidence(app)
    client.get(f"/evidence/{evidence_id}")
    with app.app_context():
        actions = db.session.scalars(
            db.select(EvidenceAuditLog.action)
            .where(EvidenceAuditLog.evidence_id == evidence_id)
            .order_by(EvidenceAuditLog.id)
        ).all()
        assert actions[0] == "Uploaded"
        assert "Viewed" in actions


def test_case_deletion_is_blocked_while_evidence_exists(app, client):
    case_id = create_test_case(app)
    upload_evidence(client, case_id)
    response = client.post(f"/cases/{case_id}/delete", follow_redirects=True)
    assert b"Delete the case&#39;s evidence items" in response.data
    with app.app_context():
        assert db.session.get(Case, case_id) is not None
        assert db.session.scalar(db.select(db.func.count(Evidence.id))) == 1


def test_uploads_are_confined_to_temporary_test_directory(app, client):
    case_id = create_test_case(app)
    upload_evidence(client, case_id)
    with app.app_context():
        path = evidence_path(db.session.scalar(db.select(Evidence)))
        assert path.is_relative_to(Path(app.config["UPLOAD_FOLDER"]).resolve())
        assert "phase4-test" not in str(path)
        assert app.config["UPLOAD_FOLDER"] != str(Path.cwd() / "uploads")
