"""Focused acceptance coverage for evidence routing, acquisition, metadata and reports."""

import io
import json
from pathlib import Path
from types import SimpleNamespace

from werkzeug.datastructures import FileStorage

from app.evidence.services import evidence_path, store_evidence_file
from app.extensions import db
from app.forensic_tools.acquisition import create_raw_acquisition
from app.forensic_tools.compatibility import compatibility, compatible_tool_ids
from app.forensic_tools.intelligence import correlation_summary, evidence_guidance, metadata_view
from app.forensic_tools.services import execute_cli
from app.models import Case, ForensicAcquisition, User
from app.reports.services import create_configuration, generate_report, run_dir


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "sample_data" / "phase3_forensic_tools"


def route(category, filename):
    return SimpleNamespace(
        evidence_type=category, file_extension=Path(filename).suffix,
        original_filename=filename, detected_format=None, mime_type="application/octet-stream",
    )


def make_case_and_acquisition(app, tmp_path, *, evidence_type="General File Evidence", filename="authorized-source.bin"):
    source = b"AUTHORIZED SOURCE BYTES\x00\x01\x02\nMEDFORENSICS"
    app.config["FORENSIC_ACQUISITION_ROOT"] = str(tmp_path / "acquisitions")
    with app.app_context():
        user = db.session.scalar(db.select(User).where(User.username == "test-admin"))
        case = Case(
            case_number="MF-2026-ACQ1", title="Authorized acquisition acceptance",
            hospital_name="Synthetic Hospital", incident_type="Other", status="Open",
            priority="Medium", investigator_name=user.display_name,
        )
        db.session.add(case)
        db.session.commit()
        upload = FileStorage(stream=io.BytesIO(source), filename=filename, content_type="application/octet-stream")
        acquisition = create_raw_acquisition(
            case=case, upload=upload, source_description="Authorized test source",
            source_type="AUTHORIZED_SOURCE_FILE", evidence_type=evidence_type,
            notes="Synthetic acceptance test", user=user, authorization_confirmed=True,
        )
        return case.id, acquisition.id, source


def test_seven_evidence_categories_have_truthful_tool_routes():
    fixtures = {
        "Structured Log / Audit Evidence": "audit.log",
        "Network Capture Evidence": "traffic.pcap",
        "Memory Evidence": "host.mem",
        "Disk / Logical Forensic Image": "disk.img",
        "Suspicious File / Malware Sample": "sample.exe",
        "Metadata-Bearing Evidence": "photo.png",
        "General File Evidence": "attachment.bin",
    }
    routes = {category: compatible_tool_ids(route(category, filename)) for category, filename in fixtures.items()}
    assert routes["Network Capture Evidence"] == ["tshark", "wireshark"]
    assert "volatility3" in routes["Memory Evidence"] and "autopsy" not in routes["Memory Evidence"]
    assert "autopsy" in routes["Disk / Logical Forensic Image"]
    assert "yara" in routes["Suspicious File / Malware Sample"]
    assert "exiftool" in routes["Metadata-Bearing Evidence"]
    assert "volatility3" not in routes["Structured Log / Audit Evidence"]


def test_incompatible_tool_message_names_current_evidence_and_requirement():
    result = compatibility(route("Structured Log / Audit Evidence", "audit.log"), "volatility3")
    assert not result["compatible"]
    assert "MEM" in result["requirement"] and "LOG" in result["reason"]


def test_raw_dd_acquisition_is_real_verified_and_non_destructive(app, tmp_path):
    case_id, acquisition_id, source = make_case_and_acquisition(app, tmp_path)
    with app.app_context():
        acquisition = db.session.get(ForensicAcquisition, acquisition_id)
        assert acquisition.case_id == case_id and acquisition.status == "COMPLETE"
        assert acquisition.authorization_confirmed and acquisition.integrity_status == "Verified"
        assert acquisition.source_size == acquisition.image_size == len(source)
        assert acquisition.source_sha256 == acquisition.image_sha256
        assert evidence_path(acquisition.evidence).read_bytes() == source
        assert acquisition.evidence.sha256_hash == acquisition.image_sha256
        assert [event.stage for event in acquisition.events] == [
            "READING SOURCE", "WRITING IMAGE", "HASHING", "VERIFYING", "COMPLETE",
        ]


def test_acquisition_pages_show_result_and_analyze_action(client, app, tmp_path):
    _, acquisition_id, _ = make_case_and_acquisition(app, tmp_path)
    hub = client.get("/forensic-tools")
    detail = client.get(f"/forensic-acquisitions/{acquisition_id}")
    form = client.get("/forensic-tools/acquisition")
    assert hub.status_code == detail.status_code == form.status_code == 200
    assert b"Forensic Acquisition" in hub.data
    assert b"READING SOURCE" in detail.data and b"Analyze Forensic Image" in detail.data
    assert b"authorization" in form.data.lower() and b"RAW/DD" in form.data


def test_metadata_is_raw_important_and_interpreted_without_source_path(app):
    with app.app_context():
        from app.models import Evidence
        user = db.session.scalar(db.select(User).where(User.username == "test-admin"))
        case = Case(case_number="MF-2026-META", title="Metadata acceptance", hospital_name="Synthetic Hospital",
                    incident_type="Other", status="Open", priority="Medium", investigator_name=user.display_name)
        db.session.add(case); db.session.flush()
        source = FIXTURES / "synthetic_metadata.png"
        evidence = store_evidence_file(case.id, FileStorage(stream=io.BytesIO(source.read_bytes()), filename=source.name,
            content_type="image/png"), {"original_filename":source.name,"file_extension":".png","mime_type":"image/png",
            "file_size":source.stat().st_size,"detected_format":"PNG"}, {"evidence_type":"Metadata-Bearing Evidence",
            "source_system":"Synthetic metadata fixture","description":"Synthetic only","uploaded_by":user.username,"notes":None})
        evidence_id, user_id = evidence.id, user.id
        evidence = db.session.get(Evidence, evidence_id)
        run = execute_cli(evidence, "exiftool", db.session.get(User, user_id))
        view = metadata_view(run)
        assert view and view["raw_metadata"]["SourceFile"] == "metadata-input.png"
        assert view["important_metadata"]["File:MIMEType"] == "image/png"
        assert view["human_review_required"]
        assert str(evidence_path(evidence)) not in run.structured_result_json


def test_guidance_is_evidence_grounded_and_never_claims_tool_execution(app, tmp_path):
    _, acquisition_id, _ = make_case_and_acquisition(app, tmp_path)
    with app.app_context():
        acquisition = db.session.get(ForensicAcquisition, acquisition_id)
        guidance = evidence_guidance(acquisition.evidence)
        assert guidance["evidence_type"] == "GENERAL FILE EVIDENCE"
        assert "MFAI-Core classifies normalized events" in guidance["disclaimer"]
        assert "confirm incidents" in guidance["disclaimer"]


def test_correlation_excludes_acquisition_and_incomplete_workflows(app, tmp_path):
    case_id, _, _ = make_case_and_acquisition(app, tmp_path)
    with app.app_context():
        summary = correlation_summary(case_id)
        assert summary["accepted_results"] == []
        assert "0 accepted" in summary["statement"]


def test_report_contains_acquisition_provenance_hashes_and_correlation(app, tmp_path):
    case_id, acquisition_id, _ = make_case_and_acquisition(app, tmp_path)
    with app.app_context():
        case = db.session.get(Case, case_id)
        acquisition = db.session.get(ForensicAcquisition, acquisition_id)
        config = create_configuration(case, {
            "report_title": "Forensic acquisition completion",
            "report_type": "Full Forensic Investigation Report",
            "include_ai_assistance": False,
        })
        report = generate_report(case, config)
        payload = json.loads((run_dir(report) / "report.json").read_text(encoding="utf-8"))
        manifest = json.loads((run_dir(report) / "evidence_manifest.json").read_text(encoding="utf-8"))
        serialized = json.dumps(payload)
        assert acquisition.acquisition_reference in serialized
        assert acquisition.source_sha256 in serialized and acquisition.image_sha256 in serialized
        assert "forensic_correlation_summary" in serialized
        assert manifest["forensic_acquisitions"][0]["reference"] == acquisition.acquisition_reference
        assert any(link.reference_type == "Forensic Acquisition" for link in report.references)
