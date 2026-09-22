"""Web/RBAC tests for the MedForensics-owned Meridian import surface."""
import hashlib
import json
from io import BytesIO
from zipfile import ZIP_DEFLATED, ZipFile

from app.cases.services import create_case
from app.extensions import db
from app.interoperability.meridian_package import MANIFEST_NAME, manifest_digest
from app.models import Case, CaseAssignment, Evidence, MeridianPackageImport, User


def _package(*, truth=False, corrupt_artifact=False):
    content = b"2026-01-01T00:00:00Z user=test action=login\n"
    artifact = {"artifact_id": "ART-WEB-1", "filename": "authentication.log",
                "format": "LOG", "source_category": "authentication", "record_count": 1,
                "sha256": hashlib.sha256(content).hexdigest()}
    manifest = {"package_schema_version": "1.0",
                "package_id": "MERIDIAN-PKG-SIM-2026-0199",
                "source_environment": "Meridian Care Hospital Digital Twin",
                "source_environment_version": "2.0", "source_run_reference": "SIM-2026-0199",
                "synthetic": True, "generator_version": "web-test", "artifacts": [artifact]}
    if truth:
        manifest["ground_truth"] = {"attack_type": "forbidden-secret-scenario"}
    manifest["manifest_sha256"] = manifest_digest(manifest)
    stream = BytesIO()
    with ZipFile(stream, "w", ZIP_DEFLATED) as archive:
        archive.writestr(MANIFEST_NAME, json.dumps(manifest))
        archive.writestr(artifact["filename"], b"tampered" if corrupt_artifact else content)
    return stream.getvalue()


def _case(title):
    row = create_case(title=title, hospital_name="Synthetic Hospital", incident_type="Other",
                      description="Route test", status="Open", priority="Medium",
                      investigator_name="Test Administrator")
    db.session.commit()
    return row


def _post(client, raw, destination="existing", case_id=None, follow=True):
    data = {"destination": destination, "package_file": (BytesIO(raw), "meridian.zip")}
    if case_id is not None:
        data["case_id"] = str(case_id)
    return client.post("/evidence/import-meridian", data=data,
                       content_type="multipart/form-data", follow_redirects=follow)


def test_import_route_requires_authentication(unauthenticated_client):
    response = unauthenticated_client.get("/evidence/import-meridian")
    assert response.status_code == 302 and "/login" in response.headers["Location"]


def test_authorized_page_lists_only_writable_cases_and_blocks_idor(app):
    with app.app_context():
        investigator = User(username="bridge-user", display_name="Bridge User",
                            role="Investigator", is_active=True)
        investigator.set_password("Bridge Harbor 47! Secure")
        db.session.add(investigator); db.session.flush()
        allowed = _case("Writable Meridian destination")
        blocked = _case("Hidden confidential destination")
        db.session.add(CaseAssignment(case_id=allowed.id, user_id=investigator.id,
                                      access_level="Contributor", assigned_by_id=investigator.id))
        db.session.commit()
        client = app.test_client()
        client.post("/auth/login", data={"username": investigator.username,
                                         "password": "Bridge Harbor 47! Secure"})
        page = client.get("/evidence/import-meridian")
        assert page.status_code == 200
        assert b"Writable Meridian destination" in page.data
        assert b"Hidden confidential destination" not in page.data
        response = _post(client, _package(), case_id=blocked.id, follow=False)
        assert response.status_code == 404
        assert db.session.scalar(db.select(db.func.count(MeridianPackageImport.id))) == 0
        assert db.session.scalar(db.select(db.func.count(Evidence.id))) == 0


def test_valid_package_imports_to_existing_case_and_renders_real_result(client, app):
    with app.app_context():
        case = _case("Authorized existing investigation")
        response = _post(client, _package(), case_id=case.id)
        evidence = db.session.scalar(db.select(Evidence))
        package_import = db.session.scalar(db.select(MeridianPackageImport))
        assert response.status_code == 200 and package_import.status == "COMPLETE"
        assert evidence.case_id == case.id
        assert b"Artifacts</span><strong>1" in response.data
        assert b"Imported</span><strong>1" in response.data
        assert evidence.evidence_number.encode() in response.data
        assert b"Open Investigation" in response.data and b"View Evidence" in response.data


def test_valid_package_creates_neutral_new_case(client, app):
    with app.app_context():
        response = _post(client, _package(), destination="new")
        case = db.session.scalar(db.select(Case).where(
            Case.title == "Meridian Synthetic Investigation — SIM-2026-0199"))
        assert response.status_code == 200 and case is not None
        assert db.session.scalar(db.select(Evidence).where(Evidence.case_id == case.id)) is not None
        html = response.data.lower()
        assert b"forbidden-secret-scenario" not in html
        assert case.incident_type == "Other"


def test_duplicate_package_through_http_is_safe_and_idempotent(client, app):
    with app.app_context():
        case = _case("Duplicate target")
        raw = _package()
        first = _post(client, raw, case_id=case.id)
        second = _post(client, raw, case_id=case.id)
        assert first.status_code == second.status_code == 200
        assert b"already been imported into this investigation" in second.data
        assert db.session.scalar(db.select(db.func.count(MeridianPackageImport.id))) == 1
        assert db.session.scalar(db.select(db.func.count(Evidence.id))) == 1


def test_invalid_zip_and_hash_mismatch_show_safe_errors_without_records(client, app):
    with app.app_context():
        case = _case("Invalid target")
        invalid = _post(client, b"not a zip", case_id=case.id)
        mismatch = _post(client, _package(corrupt_artifact=True), case_id=case.id)
        assert b"not a valid ZIP package" in invalid.data
        assert b"Artifact integrity mismatch" in mismatch.data
        assert db.session.scalar(db.select(db.func.count(MeridianPackageImport.id))) == 0
        assert db.session.scalar(db.select(db.func.count(Evidence.id))) == 0


def test_truth_bearing_package_is_rejected_and_not_rendered(client, app):
    with app.app_context():
        case = _case("Truth safety target")
        response = _post(client, _package(truth=True), case_id=case.id)
        html = response.data.lower()
        assert b"protected or answer-bearing metadata" in html
        assert b"forbidden-secret-scenario" not in html
        assert b"ground_truth" not in html and b"attack_type" not in html
        assert b"expected_label" not in html and b"malicious" not in html
        assert db.session.scalar(db.select(db.func.count(MeridianPackageImport.id))) == 0
