"""Phase 5 governance, verified inference, persistence, review, and security tests."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import shutil

import pytest

from app.demo import setup_demo
from app.extensions import db
from app.mfai.services import analyze_case_for_report, reset_for_testing
from app.models import MFAIAnalysisRun, User
from app.reports.services import create_configuration, generate_report, run_dir, verify_pdf
from self_ai.v3.inference import MFAICoreV3
from self_ai.v3.loaders import LockedPartitionError, load_development_partition


ROOT = Path(__file__).resolve().parents[1]
RELEASE = ROOT / "self_ai" / "release" / "mfai_core_v3"
PHASE5 = ROOT / "self_ai" / "v3" / "phase5"


def _case():
    admin = db.session.scalar(db.select(User).where(User.username == "test-admin"))
    return setup_demo(admin, complete=True)["case"]


def _enable(app):
    app.config.update(MFAI_ENABLED=True, MFAI_MODEL_VERSION="v3", MFAI_BUNDLE_PATH=str(RELEASE))
    reset_for_testing()


@pytest.mark.parametrize("alias", ["locked_test", "locked", "test", "final_test", "holdout", "all", "full"])
def test_development_loader_rejects_every_locked_alias(alias):
    with pytest.raises(LockedPartitionError):
        load_development_partition(alias)


def test_locked_evaluation_is_single_use_and_report_is_immutable():
    ledger = json.loads((PHASE5 / "locked_test_ledger.json").read_text(encoding="utf-8"))
    report = PHASE5 / "LOCKED_TEST_FINAL_REPORT.json"
    assert ledger["access_count"] == ledger["evaluation_count"] == 1
    assert ledger["evaluation_performed"] is True
    assert ledger["post_test_tuning"] == "NONE"
    assert hashlib.sha256(report.read_bytes()).hexdigest() == ledger["report_sha256"]
    from self_ai.v3.locked_evaluation import preflight
    check = preflight()
    assert check["passed"] is False and "ledger not pristine" in check["failures"]


def test_release_rebuild_is_refused_after_locked_evaluation():
    from self_ai.v3.release import build

    manifest = (RELEASE / "MODEL_BUNDLE_MANIFEST.json").read_bytes()
    with pytest.raises(PermissionError, match="immutable LOCKED_TEST report"):
        build()
    assert (RELEASE / "MODEL_BUNDLE_MANIFEST.json").read_bytes() == manifest


def test_verified_bundle_loads_and_corruption_fails_closed(tmp_path):
    engine = MFAICoreV3(RELEASE)
    assert len(engine.feature_contract["ordered_features"]) == 41
    target = tmp_path / "bundle"; shutil.copytree(RELEASE, target)
    (target / "calibration_v3.json").write_text("{}\n", encoding="utf-8")
    with pytest.raises(ValueError, match="bundle verification failed"):
        MFAICoreV3(target)


def test_v3_persists_reuses_reanalyzes_reviews_and_reports(client, app):
    case = _case(); event = case.normalized_events[-1]; _enable(app)
    first = client.post(f"/cases/{case.id}/mfai", data={"event_id": event.id})
    assert first.status_code == 200 and b"data-mfai-score=" in first.data
    run = db.session.scalar(db.select(MFAIAnalysisRun).where(MFAIAnalysisRun.normalized_event_id == event.id))
    assert run and run.model_version == "3.0.0" and run.review_state == "UNREVIEWED"
    assert len(json.loads(run.class_scores_json)) == 7 and run.model_hash
    detail = client.get(f"/mfai/runs/{run.id}")
    assert detail.status_code == 200
    assert b"41 / 41 features created" in detail.data
    assert b"VIEW INPUT FEATURES" in detail.data
    assert detail.data.count(b"data-mfai-feature=") == 41
    second = client.post(f"/cases/{case.id}/mfai", data={"event_id": event.id})
    assert second.status_code == 200 and b"identical persisted result reused" in second.data
    assert db.session.scalar(db.select(db.func.count(MFAIAnalysisRun.id))) == 1
    reanalyzed = client.post(f"/mfai/runs/{run.id}/reanalyze")
    assert reanalyzed.status_code == 302
    latest = db.session.scalar(db.select(MFAIAnalysisRun).where(MFAIAnalysisRun.normalized_event_id == event.id).order_by(MFAIAnalysisRun.reanalysis_number.desc()))
    assert latest.reanalysis_number == 1 and latest.supersedes_run_id == run.id
    reviewed = client.post(f"/mfai/runs/{latest.id}/review", data={"review_state": "INCONCLUSIVE", "review_note": "Synthetic acceptance review"})
    assert reviewed.status_code == 302
    db.session.refresh(latest); assert latest.review_state == "INCONCLUSIVE" and latest.reviewer_snapshot == "test-admin"
    before = db.session.scalar(db.select(db.func.count(MFAIAnalysisRun.id)))
    report_rows = analyze_case_for_report(case)
    assert len(report_rows) == 2 and report_rows[-1]["mfai"]["review_state"] == "INCONCLUSIVE"
    assert db.session.scalar(db.select(db.func.count(MFAIAnalysisRun.id))) == before


def test_v3_bundle_failure_does_not_create_prediction(client, app, tmp_path):
    case = _case(); event = case.normalized_events[0]
    app.config.update(MFAI_ENABLED=True, MFAI_MODEL_VERSION="v3", MFAI_BUNDLE_PATH=str(tmp_path / "missing"))
    reset_for_testing()
    response = client.get(f"/cases/{case.id}/mfai/status")
    assert response.status_code == 200 and b"Unavailable" in response.data
    assert db.session.scalar(db.select(db.func.count(MFAIAnalysisRun.id))) == 0


def test_v3_run_review_and_reanalysis_are_case_isolated(client, app):
    case = _case(); event = case.normalized_events[0]; _enable(app)
    assert client.post(f"/cases/{case.id}/mfai", data={"event_id": event.id}).status_code == 200
    run = db.session.scalar(db.select(MFAIAnalysisRun).where(MFAIAnalysisRun.case_id == case.id))
    outsider = User(username="mfai-outsider", display_name="MFAI Outsider", role="Investigator", is_active=True)
    outsider.set_password("Synthetic Harbor 83! Compass"); db.session.add(outsider); db.session.commit()
    other = app.test_client()
    with app.app_context():
        assert other.post("/login", data={"username": outsider.username, "password": "Synthetic Harbor 83! Compass"}).status_code == 302
    with app.app_context():
        assert other.post(f"/mfai/runs/{run.id}/review", data={"review_state": "SUPPORTED"}).status_code == 404
    with app.app_context():
        assert other.post(f"/mfai/runs/{run.id}/reanalyze").status_code == 404


def test_v3_persisted_result_is_hashed_into_report_without_reinference(client, app):
    case = _case(); event = case.normalized_events[-1]; _enable(app)
    assert client.post(f"/cases/{case.id}/mfai", data={"event_id": event.id}).status_code == 200
    count = db.session.scalar(db.select(db.func.count(MFAIAnalysisRun.id)))
    configuration = create_configuration(case, {
        "report_title": "MFAI v3 persisted result report", "report_type": "Full Forensic Investigation Report",
        "purpose": "Synthetic Phase 5 acceptance", "prepared_by": "test-admin",
        "include_mfai_assistance": True, "include_ai_assistance": False,
    })
    report = generate_report(case, configuration)
    assert db.session.scalar(db.select(db.func.count(MFAIAnalysisRun.id))) == count
    document = json.loads((run_dir(report) / "report.json").read_text(encoding="utf-8"))
    serialized = json.dumps(document)
    run = db.session.scalar(db.select(MFAIAnalysisRun).where(MFAIAnalysisRun.case_id == case.id))
    assert run.run_reference in serialized and run.model_hash in serialized
    assert verify_pdf(report) == "Verified"
