"""Phase 3 registry, security, real CLI, provenance, UI and report integration."""

import hashlib
import io
import json
from pathlib import Path

import pytest
from werkzeug.datastructures import FileStorage

from app.evidence.services import evidence_path, store_evidence_file
from app.evidence.validators import EvidenceValidationError, validate_upload
from app.extensions import db
from app.forensic_tools.adapters.base import ToolValidationError
from app.forensic_tools.registry import registry
from app.forensic_tools.services import execute_cli, import_autopsy_result, launch_wireshark, prepare_autopsy
from app.models import Case, CaseAssignment, Evidence, ForensicToolArtifact, ForensicToolRun, User
from app.reports.services import create_configuration, generate_report, run_dir


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "sample_data" / "phase3_forensic_tools"


def seed_case(app, fixture_name, evidence_type="Other"):
    with app.app_context():
        user = db.session.scalar(db.select(User).where(User.username == "test-admin"))
        case = Case(case_number=f"MF-2026-{db.session.scalar(db.select(db.func.count(Case.id)))+1:04d}", title="Phase 3 synthetic tool case", hospital_name="Synthetic Hospital", incident_type="Other", status="Open", priority="Medium", investigator_name=user.display_name)
        db.session.add(case); db.session.flush()
        source = FIXTURES / fixture_name
        storage = FileStorage(stream=io.BytesIO(source.read_bytes()), filename=source.name, content_type="application/octet-stream")
        evidence = store_evidence_file(case.id, storage, {
            "original_filename": source.name, "file_extension": source.suffix,
            "mime_type": "application/octet-stream", "file_size": source.stat().st_size,
        }, {"evidence_type": evidence_type, "source_system": "Safe Phase 3 fixture", "description": "Synthetic only", "uploaded_by": user.username, "notes": None})
        return case.id, evidence.id, user.id


def test_registry_detects_exact_real_tools(app):
    with app.app_context():
        found = registry().availability()
        assert set(found) == {"autopsy", "volatility3", "tshark", "wireshark", "yara", "exiftool"}
        assert found["autopsy"].version == "4.23.1"
        assert found["volatility3"].version == "2.28.0"
        assert found["tshark"].version == found["wireshark"].version == "4.6.4"
        assert found["yara"].version == "4.5.5"
        assert found["exiftool"].version == "13.59"


@pytest.mark.parametrize("name", ["synthetic_network.pcap", "synthetic_metadata.png"])
def test_binary_forensic_upload_validation(name):
    source = FIXTURES / name
    upload = FileStorage(stream=io.BytesIO(source.read_bytes()), filename=name, content_type="application/octet-stream")
    assert validate_upload(upload, 10 * 1024 * 1024)["file_size"] == source.stat().st_size


def test_signature_spoof_is_rejected():
    upload = FileStorage(stream=io.BytesIO(b"not a packet capture"), filename="unsafe.pcap", content_type="application/octet-stream")
    with pytest.raises(EvidenceValidationError): validate_upload(upload, 1000)


def test_real_yara_hit_and_clean_control_preserve_originals(app):
    with app.app_context():
        user = db.session.scalar(db.select(User).where(User.username == "test-admin"))
        marker = seed_case(app, "yara_marker.txt")[1]
        clean = seed_case(app, "yara_clean.txt")[1]
        marker_evidence, clean_evidence = db.session.get(Evidence, marker), db.session.get(Evidence, clean)
        marker_bytes, clean_bytes = evidence_path(marker_evidence).read_bytes(), evidence_path(clean_evidence).read_bytes()
        hit = execute_cli(marker_evidence, "yara", user)
        no_hit = execute_cli(clean_evidence, "yara", user)
        assert hit.status == no_hit.status == "Completed"
        assert hit.actual_execution and no_hit.actual_execution
        assert hit.result_count == 1 and no_hit.result_count == 0
        assert evidence_path(marker_evidence).read_bytes() == marker_bytes
        assert evidence_path(clean_evidence).read_bytes() == clean_bytes


def test_real_tshark_packet_decode(app):
    case_id, evidence_id, user_id = seed_case(app, "synthetic_network.pcap", "Packet Capture")
    with app.app_context():
        run = execute_cli(db.session.get(Evidence, evidence_id), "tshark", db.session.get(User, user_id))
        assert run.status == "Completed" and run.actual_execution and run.result_count == 1
        assert "eth:ethertype:ip:udp:data" in run.structured_result_json
        assert run.input_sha256 == run.post_run_sha256


def test_wireshark_companion_uses_fixed_read_only_launch(app, monkeypatch):
    _, evidence_id, user_id = seed_case(app, "synthetic_network.pcap", "Packet Capture")
    launched = []
    with app.app_context():
        availability = registry().get("wireshark").detect()
    class Process:
        pass
    def safe_popen(arguments, **kwargs):
        launched.append((arguments, kwargs))
        return Process()
    monkeypatch.setattr("app.forensic_tools.adapters.tshark.WiresharkAdapter.detect", lambda self: availability)
    monkeypatch.setattr("app.forensic_tools.services.subprocess.Popen", safe_popen)
    with app.app_context():
        run = launch_wireshark(db.session.get(Evidence, evidence_id), db.session.get(User, user_id))
        assert run.status == "Completed With Warnings" and run.actual_execution
        assert run.input_sha256 == run.post_run_sha256
        assert launched[0][0][1] == "-r"
        assert launched[0][1]["shell"] is False
        assert ";" not in " ".join(launched[0][0])


def test_real_exiftool_read_only_metadata(app):
    _, evidence_id, user_id = seed_case(app, "synthetic_metadata.png", "Media or Document")
    with app.app_context():
        evidence = db.session.get(Evidence, evidence_id); before = evidence_path(evidence).read_bytes()
        run = execute_cli(evidence, "exiftool", db.session.get(User, user_id))
        assert run.status == "Completed" and run.actual_execution
        assert "MedForensics Synthetic Lab" in run.structured_result_json
        assert '"SourceFile": "metadata-input.png"' in run.structured_result_json
        assert str(evidence_path(evidence)) not in run.structured_result_json
        assert evidence_path(evidence).read_bytes() == before


def test_volatility_rejects_non_memory_and_unknown_plugin(app):
    _, text_id, user_id = seed_case(app, "yara_clean.txt")
    with app.app_context():
        adapter = registry().get("volatility3")
        with pytest.raises(ToolValidationError): adapter.validate_input(evidence_path(db.session.get(Evidence, text_id)))
        raw = Path(app.config["UPLOAD_FOLDER"]) / "safe.raw"; raw.write_bytes(b"SAFE SYNTHETIC NON-MEMORY CONTROL")
        with pytest.raises(ToolValidationError): adapter.execute(raw, raw.parent, {"plugin": "windows.malfind;whoami"})


def test_autopsy_handoff_and_attested_import_parser(app):
    case_id, evidence_id, user_id = seed_case(app, "synthetic_disk.img", "Disk / Logical Forensic Image")
    with app.app_context():
        evidence, user = db.session.get(Evidence, evidence_id), db.session.get(User, user_id)
        run = prepare_autopsy(evidence, user)
        assert run.status == "Awaiting External Analysis" and not run.actual_execution
        assert run.artifacts[0].artifact_type == "Autopsy Handoff Manifest"
        before = evidence_path(evidence).read_bytes()
        export = FileStorage(stream=io.BytesIO(f"Case,Name,Type,Comment\n{evidence.case.case_number},incident_note.txt,File,Synthetic parser fixture\n".encode()), filename="autopsy-export.csv", content_type="text/csv")
        import_autopsy_result(run, export, user, analysis_attested=True)
        assert run.status == "Completed" and run.actual_execution and run.result_count == 1
        assert len(run.artifacts) == 2 and run.artifacts[1].is_derived
        assert evidence_path(evidence).read_bytes() == before


def test_autopsy_import_requires_investigator_attestation(app):
    _, evidence_id, user_id = seed_case(app, "synthetic_disk.img", "Disk / Logical Forensic Image")
    with app.app_context():
        run = prepare_autopsy(db.session.get(Evidence, evidence_id), db.session.get(User, user_id))
        export = FileStorage(stream=io.BytesIO(f"Case,Name,Type\n{run.case.case_number},file.txt,File\n".encode()), filename="export.csv")
        with pytest.raises(ToolValidationError, match="confirmation"):
            import_autopsy_result(run, export, db.session.get(User, user_id))


def test_artifacts_are_hashed_and_case_linked(app):
    case_id, evidence_id, user_id = seed_case(app, "yara_marker.txt")
    with app.app_context():
        run = execute_cli(db.session.get(Evidence, evidence_id), "yara", db.session.get(User, user_id))
        artifact = run.artifacts[0]
        assert artifact.case_id == case_id and artifact.evidence_id == evidence_id
        from app.forensic_tools.services import artifact_path
        assert hashlib.sha256(artifact_path(artifact).read_bytes()).hexdigest() == artifact.sha256_hash
        assert len(run.custody_events) >= 4


def test_tool_pages_and_post_only_mutations(client, app):
    case_id, evidence_id, _ = seed_case(app, "yara_marker.txt")
    assert client.get("/forensic-tools").status_code == 200
    assert client.get(f"/cases/{case_id}/tools").status_code == 200
    response = client.post(f"/cases/{case_id}/tools", data={"evidence_id": evidence_id, "tool_id": "yara", "volatility_plugin": "windows.info"})
    assert response.status_code == 302
    with app.app_context(): run = db.session.scalar(db.select(ForensicToolRun).where(ForensicToolRun.case_id == case_id))
    assert client.get(f"/tool-runs/{run.id}").status_code == 200
    assert client.get(f"/tool-runs/{run.id}/launch-autopsy").status_code == 405
    assert client.get(f"/tool-runs/{run.id}/import-autopsy").status_code == 405


def test_cross_case_tool_run_is_not_disclosed(app):
    case_id, evidence_id, admin_id = seed_case(app, "yara_marker.txt")
    with app.app_context():
        run = execute_cli(db.session.get(Evidence, evidence_id), "yara", db.session.get(User, admin_id)); run_id = run.id
        outsider = User(username="phase3-outsider", display_name="Outside Investigator", role="Investigator", is_active=True); outsider.set_password("Outside Quartz 71! Harbor"); db.session.add(outsider); db.session.commit()
    client = app.test_client(); client.post("/auth/login", data={"username":"phase3-outsider","password":"Outside Quartz 71! Harbor"})
    assert client.get(f"/tool-runs/{run_id}").status_code == 404


def test_forensic_tool_authorization_matrix_covers_run_artifact_import_and_hub(app):
    case_id, evidence_id, admin_id = seed_case(app, "yara_marker.txt")
    with app.app_context():
        admin = db.session.get(User, admin_id)
        run = execute_cli(db.session.get(Evidence, evidence_id), "yara", admin)
        run_id, artifact_id, reference = run.id, run.artifacts[0].id, run.run_reference
        assigned = User(username="phase3-assigned", display_name="Assigned Investigator", role="Investigator", is_active=True)
        assigned.set_password("Assigned Quartz 82! Harbor")
        outsider = User(username="phase3-unassigned", display_name="Unassigned Investigator", role="Investigator", is_active=True)
        outsider.set_password("Outside Quartz 83! Harbor")
        db.session.add_all([assigned, outsider]); db.session.flush()
        db.session.add(CaseAssignment(case_id=case_id, user_id=assigned.id, access_level="Contributor",
                                      assigned_by_id=admin.id, is_active=True))
        db.session.commit()

    def invoke(client, method, path, **kwargs):
        # The shared app fixture retains an outer application context. Nested
        # contexts prevent Flask-Login's request user cache crossing clients.
        with app.app_context():
            return getattr(client, method)(path, **kwargs)

    administrator = app.test_client()
    invoke(administrator, "post", "/auth/login", data={"username": "test-admin", "password": "Harbor Quartz 47! Beacon"})
    assert invoke(administrator, "get", f"/tool-runs/{run_id}").status_code == 200
    assert invoke(administrator, "get", f"/tool-artifacts/{artifact_id}/download").status_code == 200

    assigned_client = app.test_client()
    invoke(assigned_client, "post", "/auth/login", data={"username": "phase3-assigned", "password": "Assigned Quartz 82! Harbor"})
    assert invoke(assigned_client, "get", f"/tool-runs/{run_id}").status_code == 200
    assert invoke(assigned_client, "get", f"/tool-artifacts/{artifact_id}/download").status_code == 200

    outsider_client = app.test_client()
    invoke(outsider_client, "post", "/auth/login", data={"username": "phase3-unassigned", "password": "Outside Quartz 83! Harbor"})
    assert invoke(outsider_client, "get", f"/tool-runs/{run_id}").status_code == 404
    assert invoke(outsider_client, "get", f"/tool-artifacts/{artifact_id}/download").status_code == 404
    assert invoke(outsider_client, "post", f"/tool-runs/{run_id}/import-autopsy", data={}).status_code == 404
    assert reference.encode() not in invoke(outsider_client, "get", "/forensic-tools").data


def test_forensic_tool_result_is_searchable_only_in_scope(client, app):
    case_id, evidence_id, admin_id = seed_case(app, "yara_marker.txt")
    with app.app_context():
        run = execute_cli(db.session.get(Evidence, evidence_id), "yara", db.session.get(User, admin_id))
        reference = run.run_reference
    page = client.get(f"/search?q={reference}")
    assert page.status_code == 200 and reference.encode() in page.data


def test_completed_tool_provenance_is_in_report(app):
    case_id, evidence_id, admin_id = seed_case(app, "yara_marker.txt")
    with app.app_context():
        run = execute_cli(db.session.get(Evidence, evidence_id), "yara", db.session.get(User, admin_id))
        case = db.session.get(Case, case_id)
        config = create_configuration(case, {"report_title":"Phase 3 tool provenance", "report_type":"Full Forensic Investigation Report", "include_ai_assistance":False})
        report = generate_report(case, config)
        payload = json.loads((run_dir(report) / "report.json").read_text(encoding="utf-8"))
        assert run.run_reference in json.dumps(payload)
        appendices = next(section for section in payload["sections"] if section["key"] == "appendices")
        tool_result = next(
            item for item in appendices["data"]["external_forensic_tool_results"]
            if item["reference"] == run.run_reference
        )
        assert len(tool_result["structured_results"]) == run.result_count == 1
        assert tool_result["structured_results"][0]["result"] == "match"
        assert tool_result["interpretation"]["human_review_required"] is True
        assert tool_result["artifacts"][0]["sha256"]
        assert tool_result["custody"]
        assert any(link.reference_type == "Forensic Tool Run" and link.reference_id == run.id for link in report.references)


def test_readiness_and_system_health_are_truthful(client):
    admin = client.get("/admin/readiness")
    health = client.get("/system-health")
    for label in (b"Autopsy", b"Volatility 3", b"TShark", b"Wireshark", b"YARA", b"ExifTool"):
        assert label in admin.data and label in health.data


def test_no_shell_execution_path_exists():
    source = "\n".join(path.read_text(encoding="utf-8") for path in (ROOT / "app" / "forensic_tools").rglob("*.py"))
    assert "shell=True" not in source
    assert "os.system" not in source
