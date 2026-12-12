"""Phase 16 unified workflow, lineage, package, archive, demo, and diagnostic tests."""

import hashlib
import json
import zipfile

from app.cases.services import create_case
from app.demo import setup_demo
from app.extensions import db
from app.investigation.demo import demo_readiness, prepare_final_demo
from app.investigation.lineage import build_lineage
from app.investigation.packages import create_package, package_path, verify_package
from app.investigation.traceability import verify_traceability
from app.investigation.workflow import case_alerts, case_health, case_workflow, command_center
from app.models import (
    Case,
    CaseAssignment,
    Evidence,
    ForensicFinding,
    InvestigationPackage,
    NormalizedEvent,
    SecurityAuditLog,
    User,
    VerificationRecordLink,
)
from app.version import APP_VERSION


def _investigator(username="phase16-investigator"):
    user = User(
        username=username,
        display_name="Phase 16 Investigator",
        role="Investigator",
        is_active=True,
    )
    user.set_password("Indigo Harbor 57! Compass")
    db.session.add(user)
    db.session.flush()
    return user


def _login(app, username, password="Indigo Harbor 57! Compass"):
    client = app.test_client()
    assert client.post("/auth/login", data={"username": username, "password": password}).status_code == 302
    return client


def test_command_center_and_public_safe_pages_load(client):
    for route, phrase in (
        ("/investigation", "Investigation Command Center"),
        ("/about", "AI-Assisted Healthcare Digital Forensic Investigation Platform"),
        ("/system-architecture", "System Map"),
        ("/search", "Global Search"),
    ):
        response = client.get(route)
        assert response.status_code == 200
        assert phrase.encode() in response.data
    assert APP_VERSION.encode() in client.get("/about").data
    assert b"SECRET_KEY" not in client.get("/system-architecture").data


def test_command_center_counts_and_recent_records_respect_authorization(app):
    with app.app_context():
        user = _investigator()
        visible = create_case(
            title="Visible Phase 16 Synthetic Case", hospital_name="Synthetic Hospital",
            incident_type="Other", status="Open", priority="High",
        )
        hidden = create_case(
            title="Hidden Phase 16 Synthetic Case", hospital_name="Synthetic Hospital",
            incident_type="Other", status="Open", priority="Critical",
        )
        db.session.flush()
        db.session.add(CaseAssignment(case_id=visible.id, user_id=user.id, access_level="Owner", assigned_by_id=1))
        db.session.commit()
        username = user.username
    role_client = _login(app, username)
    page = role_client.get("/investigation").get_data(as_text=True)
    listing = role_client.get("/cases").get_data(as_text=True)
    assert "Visible Phase 16 Synthetic Case" not in page
    assert "Hidden Phase 16 Synthetic Case" not in page
    assert "Visible Phase 16 Synthetic Case" in listing
    assert "Hidden Phase 16 Synthetic Case" not in listing
    assert "<strong>1</strong><span>Active Cases</span>" in page


def test_workflow_readiness_health_and_stale_states_are_deterministic(app):
    with app.app_context():
        result = setup_demo(complete=True, with_fake_ai=True)
        case = result["case"]
        first = case_workflow(case)
        second = case_workflow(case)
        assert first["readiness"] == second["readiness"]
        assert "AI" not in first["readiness"]["basis"] or "not AI-derived" in first["readiness"]["basis"]
        assert [stage["label"] for stage in first["stages"]] == [
            "Case created", "Evidence collected", "Integrity verified", "Evidence parsed",
            "Events extracted", "Timeline built", "Detection completed", "Findings reviewed",
            "Claims verified", "Report generated",
        ]
        assert first["timeline"] and first["detection"] and first["report"]
        first["timeline"].total_events -= 1
        db.session.commit()
        stale = case_workflow(case)
        assert stale["timeline_stale"] is True
        assert next(item for item in stale["stages"] if item["key"] == "timeline")["state"] == "Stale"
        health = case_health(case, stale)
        assert health["timeline"] == "Stale"
        assert any(alert["label"] == "Timeline is stale" for alert in case_alerts(case, stale))


def test_notifications_are_derived_from_mismatch_critical_finding_and_stale_report(app):
    with app.app_context():
        case = setup_demo(complete=True)["case"]
        case.evidence_items[0].integrity_status = "Mismatch"
        finding = db.session.scalar(
            db.select(ForensicFinding).where(ForensicFinding.case_id == case.id)
        )
        finding.severity = "Critical"
        finding.status = "New"
        case.description = (case.description or "") + " Phase 16 source-state change."
        db.session.commit()
        labels = {item["label"] for item in case_alerts(case)}
        assert "Evidence integrity mismatch" in labels
        assert any(label.endswith("new Critical finding(s)") for label in labels)
        assert "Latest report is stale" in labels


def test_lineage_contains_full_existing_provenance_and_trace_filters(app, client):
    with app.app_context():
        result = setup_demo(complete=True, with_fake_ai=True)
        case = result["case"]
        graph = build_lineage(case)
        types = {node["type"] for node in graph["nodes"]}
        assert {"Case", "Evidence", "Event", "Timeline Entry", "Finding", "Claim", "Verification", "AI Insight", "Report"}.issubset(types)
        assert any(edge["relationship"] == "parsed into" for edge in graph["edges"])
        finding = next(node for node in graph["nodes"] if node["type"] == "Finding")
        filtered = build_lineage(case, focus=finding["label"])
        assert any(node["label"] == finding["label"] for node in filtered["nodes"])
        case_id = case.id
    page = client.get(f"/cases/{case_id}/lineage")
    assert page.status_code == 200
    assert b"Trace This Finding" in page.data and b"Trace This Claim" in page.data


def test_traceability_service_cli_and_cross_case_rejection(app):
    with app.app_context():
        result = setup_demo(complete=True, with_fake_ai=True)
        case = result["case"]
        clean = verify_traceability(case.id)
        assert clean["status"] == "PASS"
        assert clean["records_checked"] and clean["broken_links"] == 0
        other = create_case(
            title="Cross Case Trace Synthetic", hospital_name="Synthetic Hospital",
            incident_type="Other", status="Open", priority="Low",
        )
        db.session.commit()
        from app.models import VerificationRun
        run = db.session.scalar(db.select(VerificationRun).where(VerificationRun.case_id == case.id))
        db.session.add(VerificationRecordLink(
            verification_run_id=run.id,
            reference_type="Evidence",
            reference_id=db.session.scalar(db.select(Evidence.id).where(Evidence.case_id == other.id)) or 999999,
            reference_label="EV-CROSS-CASE",
            relationship="Direct Support",
            match_score=1.0,
            match_explanation="Deliberate Phase 16 validation fixture.",
        ))
        db.session.commit()
        invalid = verify_traceability(case.id)
        assert invalid["broken_links"] == 1 or invalid["cross_case_violations"] == 1
        runner = app.test_cli_runner()
        assert runner.invoke(args=["verify-traceability", "--case-id", str(case.id)]).exit_code != 0


def test_bulk_parse_is_post_only_and_preserves_original_evidence(client, app):
    with app.app_context():
        result = setup_demo(complete=False)
        case = result["case"]
        hashes = {item.id: item.sha256_hash for item in case.evidence_items}
        case_id = case.id
    assert client.get(f"/cases/{case_id}/parse-pending").status_code == 405
    response = client.post(f"/cases/{case_id}/parse-pending", data={})
    assert response.status_code == 302
    with app.app_context():
        for item in db.session.scalars(db.select(Evidence).where(Evidence.case_id == case_id)):
            assert item.sha256_hash == hashes[item.id]
        assert db.session.scalar(db.select(db.func.count(NormalizedEvent.id)).where(NormalizedEvent.case_id == case_id)) > 0


def test_demo_preparation_is_idempotent_inputs_only_and_readiness_is_real(app):
    with app.app_context():
        first = prepare_final_demo()
        second = prepare_final_demo()
        case = first["case"]
        assert first["evidence_created"] == 7 and second["evidence_created"] == 0
        assert first["edge_device"].id == second["edge_device"].id
        assert first["edge_token"] and second["edge_token"] is None
        from app.models import Claim, ForensicFinding, ReportGenerationRun
        assert db.session.scalar(db.select(db.func.count(ForensicFinding.id)).where(ForensicFinding.case_id == case.id)) == 0
        assert db.session.scalar(db.select(db.func.count(Claim.id)).where(Claim.case_id == case.id)) == 0
        assert db.session.scalar(db.select(db.func.count(ReportGenerationRun.id)).where(ReportGenerationRun.case_id == case.id)) == 0
        readiness = demo_readiness()
        assert readiness["case"].id == case.id
        assert any(item["label"] == "Physical Hardware Validation" and item["status"] == "Optional" for item in readiness["checks"])
        runner = app.test_cli_runner()
        assert runner.invoke(args=["prepare-final-demo"]).exit_code == 0
        assert runner.invoke(args=["demo-readiness"]).exit_code == 0


def test_demo_center_is_administrator_only(app, client):
    assert client.get("/demo").status_code == 200
    with app.app_context():
        user = _investigator("demo-denied-investigator")
        db.session.commit()
        username = user.username
    assert client.post("/auth/logout", data={}).status_code == 302
    role_client = _login(app, username)
    denied = role_client.get("/demo")
    assert denied.status_code == 403, denied.headers.get("Location")


def test_presentation_mode_is_ui_only_and_does_not_bypass_case_security(app):
    with app.app_context():
        user = _investigator("presentation-investigator")
        hidden = create_case(
            title="Presentation Hidden Case", hospital_name="Synthetic Hospital",
            incident_type="Other", status="Open", priority="Low",
        )
        db.session.commit(); hidden_id = hidden.id; username = user.username
    role_client = _login(app, username)
    assert role_client.post("/presentation-mode", data={"next": "/investigation"}).status_code == 302
    assert b"presentation-mode" in role_client.get("/investigation").data
    assert role_client.get(f"/cases/{hidden_id}").status_code == 404


def test_investigation_package_manifest_hashes_exclusions_and_integrity(app):
    with app.app_context():
        result = setup_demo(complete=True, with_fake_ai=True)
        package = create_package(result["case"], db.session.get(User, 1))
        path = package_path(package)
        assert path.is_file() and package.sha256_hash == hashlib.sha256(path.read_bytes()).hexdigest()
        with zipfile.ZipFile(path) as archive:
            names = archive.namelist()
            assert "package_manifest.json" in names
            assert not any(".env" in name or ".." in name or name.startswith(("/", "\\")) for name in names)
            assert not any(item.original_filename in names for item in result["case"].evidence_items)
            manifest = json.loads(archive.read("package_manifest.json"))
            assert manifest["original_evidence_included"] is False
            for artifact in manifest["included_artifacts"]:
                assert hashlib.sha256(archive.read(artifact["filename"])).hexdigest() == artifact["sha256"]
        assert verify_package(package) == "Verified"
        original_hash = package.sha256_hash
        path.write_bytes(path.read_bytes() + b"modified")
        assert verify_package(package) == "Mismatch"
        assert package.sha256_hash == original_hash


def test_package_routes_authorization_download_and_no_unrelated_case_data(app):
    with app.app_context():
        owner = _investigator("package-owner")
        visible = setup_demo(complete=True)["case"]
        hidden = create_case(
            title="Unrelated Secret-Named Synthetic Case", hospital_name="Synthetic Hospital",
            incident_type="Other", status="Open", priority="Low",
        )
        db.session.add(CaseAssignment(case_id=visible.id, user_id=owner.id, access_level="Owner", assigned_by_id=1))
        db.session.commit()
        visible_id, hidden_id, username = visible.id, hidden.id, owner.username
        evidence_number = visible.evidence_items[0].evidence_number
        finding_number = db.session.scalar(
            db.select(ForensicFinding.finding_number).where(ForensicFinding.case_id == visible.id)
        )
    role_client = _login(app, username)
    response = role_client.post(f"/cases/{visible_id}/packages", data={"case_summary": "y", "lineage": "y"})
    assert response.status_code == 302
    with app.app_context():
        package = db.session.scalar(db.select(InvestigationPackage).where(InvestigationPackage.case_id == visible_id))
        package_id = package.id
        assert b"Unrelated Secret-Named" not in package_path(package).read_bytes()
    assert role_client.get(f"/packages/{package_id}").status_code == 200
    assert role_client.get(f"/packages/{package_id}/download").status_code == 200
    assert role_client.get(f"/cases/{hidden_id}/packages").status_code == 404
    assert evidence_number.encode() in role_client.get(f"/search?q={evidence_number}").data
    assert finding_number.encode() in role_client.get(f"/search?q={finding_number}").data


def test_archive_is_warning_aware_read_only_audited_and_restorable(client, app):
    with app.app_context():
        case = create_case(
            title="Archivable Synthetic Case", hospital_name="Synthetic Hospital",
            incident_type="Other", status="Open", priority="Medium",
        )
        db.session.commit(); case_id = case.id
    review = client.get(f"/cases/{case_id}/archive")
    assert review.status_code == 200 and b"Archive with warnings" in review.data
    assert client.post(f"/cases/{case_id}/archive", data={"acknowledge": "y"}).status_code == 302
    assert b"Archivable Synthetic Case" not in client.get("/cases").data
    assert b"Archivable Synthetic Case" in client.get("/cases?archive=archived").data
    with app.app_context():
        case = db.session.get(Case, case_id)
        assert case.is_archived is True
        assert db.session.scalar(db.select(SecurityAuditLog).where(SecurityAuditLog.case_id == case_id, SecurityAuditLog.action == "Case archived"))
    assert client.post(f"/cases/{case_id}/status", data={"status": "Closed"}).status_code == 403
    assert client.get(f"/cases/{case_id}").status_code == 200
    assert client.post(f"/cases/{case_id}/restore", data={}).status_code == 302
    with app.app_context():
        assert db.session.get(Case, case_id).is_archived is False


def test_global_search_finds_identifiers_without_leaking_inaccessible_cases(app):
    with app.app_context():
        user = _investigator("search-investigator")
        visible = create_case(
            title="Visible Search Synthetic", hospital_name="Synthetic Hospital",
            incident_type="Other", status="Open", priority="Low",
        )
        hidden = create_case(
            title="Hidden Search Synthetic", hospital_name="Synthetic Hospital",
            incident_type="Other", status="Open", priority="Low",
        )
        db.session.flush()
        db.session.add(CaseAssignment(case_id=visible.id, user_id=user.id, access_level="Viewer", assigned_by_id=1))
        db.session.commit()
        username = user.username
        visible_number = visible.case_number
        hidden_number = hidden.case_number
    role_client = _login(app, username)
    assert b"Visible Search Synthetic" in role_client.get(f"/search?q={visible_number}").data
    assert b"Hidden Search Synthetic" not in role_client.get(f"/search?q={hidden_number}").data


def test_final_diagnostics_are_secret_free_and_cli_operational(app):
    with app.app_context():
        prepare_final_demo()
        runner = app.test_cli_runner()
        result = runner.invoke(args=["final-system-check"])
        assert result.exit_code == 0
        assert "PASS Application version" in result.output
        lowered = result.output.lower()
        assert "secret_key" not in lowered and "openai_api_key" not in lowered


def test_demo_reset_is_development_only_and_never_removes_normal_or_evidence_data(app):
    with app.app_context():
        prepared = prepare_final_demo()
        demo_case_id = prepared["case"].id
        demo_evidence_ids = sorted(item.id for item in prepared["case"].evidence_items)
        normal = create_case(
            title="Normal Case Must Survive Demo Reset",
            hospital_name="Synthetic Hospital",
            incident_type="Other",
            status="Open",
            priority="Low",
        )
        db.session.commit()
        normal_id = normal.id
        runner = app.test_cli_runner()
        missing_confirmation = runner.invoke(args=["reset-final-demo"])
        assert missing_confirmation.exit_code != 0
        reset = runner.invoke(args=[
            "reset-final-demo", "--confirm", "RESET-SYNTHETIC-DEMO",
        ])
        assert reset.exit_code == 0
        assert db.session.get(Case, normal_id) is not None
        assert db.session.get(Case, demo_case_id) is not None
        assert sorted(db.session.scalars(
            db.select(Evidence.id).where(Evidence.case_id == demo_case_id)
        )) == demo_evidence_ids
        app.config["ENVIRONMENT_NAME"] = "production"
        denied = runner.invoke(args=[
            "reset-final-demo", "--confirm", "RESET-SYNTHETIC-DEMO",
        ])
        assert denied.exit_code != 0


def test_existing_evidence_event_timeline_finding_claim_and_report_records_are_unchanged_by_read_views(app, client):
    with app.app_context():
        result = setup_demo(complete=True, with_fake_ai=True)
        case = result["case"]
        before = {
            "evidence": [(row.id, row.sha256_hash, row.integrity_status) for row in case.evidence_items],
            "events": [(row.id, row.event_number, row.description) for row in case.normalized_events],
            "timeline": [(run.id, run.run_reference, run.total_events) for run in case.timeline_runs],
            "findings": [(run.id, run.findings_created) for run in case.detection_runs],
        }
        case_id = case.id
    assert client.get(f"/investigation").status_code == 200
    assert client.get(f"/cases/{case_id}/lineage").status_code == 200
    assert client.get(f"/cases/{case_id}").status_code == 200
    with app.app_context():
        case = db.session.get(Case, case_id)
        after = {
            "evidence": [(row.id, row.sha256_hash, row.integrity_status) for row in case.evidence_items],
            "events": [(row.id, row.event_number, row.description) for row in case.normalized_events],
            "timeline": [(run.id, run.run_reference, run.total_events) for run in case.timeline_runs],
            "findings": [(run.id, run.findings_created) for run in case.detection_runs],
        }
        assert after == before
