"""Closure A: visible workflows, read-only provenance and scoped predictions."""
import json
import re
from pathlib import Path
from urllib.parse import unquote
import pytest
from app.extensions import db
from app.models import User, MFAIAnalysisRun, Evidence
from app.demo import setup_demo
from app.guidance.registry import FEATURES
from app.guidance.services import progress
from app.mfai.history import training_history, RELEASE
from app.mfai.services import reset_for_testing


def seed(app):
    admin = db.session.scalar(db.select(User).where(User.username == 'test-admin'))
    case = setup_demo(admin, complete=True)['case']
    app.config.update(MFAI_ENABLED=True, MFAI_MODEL_VERSION='v3', MFAI_BUNDLE_PATH=str(RELEASE))
    reset_for_testing()
    return case


@pytest.mark.parametrize('path', ['/how-it-works','/feature-status','/model-information','/training-history','/meridian-workflow','/demonstration','/choose-case','/system-architecture'])
def test_guidance_pages_authenticated_and_reachable(client, app, path):
    # Derive architecture URL from the registered route rather than an assumed alias.
    if path == '/system-architecture':
        from flask import url_for
        with app.test_request_context(): path = url_for('investigation.system_architecture')
    result = client.get(path)
    assert result.status_code == 200
    assert b'href="#"' not in result.data
    assert app.test_client().get(path).status_code == 302


def test_training_proof_reads_only_manifests_and_aggregate_reports(app, monkeypatch):
    app.config.update(MFAI_MODEL_VERSION='v3', MFAI_BUNDLE_PATH=str(RELEASE))
    import app.mfai.history as history
    original_read, original_digest = history.read, history.digest
    paths = []
    def read(p):
        paths.append(str(p)); return original_read(p)
    def digest(p):
        paths.append(str(p)); return original_digest(p)
    monkeypatch.setattr(history, 'read', read); monkeypatch.setattr(history, 'digest', digest)
    result = training_history()
    assert result['verified'] and all(c['passed'] for c in result['checks'])
    assert result['counts'] == dict(train=24200,validation=6400,robustness=3200,locked_test=4800)
    assert result['parameters'] == 2071 and result['architecture'] == [41,32,16,8,7]
    assert result['candidate_count'] == 6
    assert not any(p.endswith(('.jsonl','.csv','.npz')) or '/partitions/' in p.replace('\\','/') for p in paths)


def test_model_and_training_page_exposes_frozen_release_proof(client, app):
    app.config.update(MFAI_MODEL_VERSION='v3', MFAI_BUNDLE_PATH=str(RELEASE))
    page = client.get('/training-history').get_data(as_text=True)
    for expected in ['Model &amp; Training', 'MFAI-Core v3', 'TRAINED', 'FROZEN',
                     '41 → 32 → 16 → 8 → 7', '2,071', 'Meridian Dataset v3.0.0',
                     '24,200', '6,400', '3,200', '4,800', '38,600',
                     '85.35%', '88.03%', '93.99%', '34.79%',
                     'Model identity SHA-256', 'No post-test tuning or retraining']:
        assert expected in page


def test_missing_bundle_withholds_metrics(client, app, tmp_path):
    app.config.update(MFAI_MODEL_VERSION='v3', MFAI_BUNDLE_PATH=str(tmp_path/'absent'))
    result = client.get('/training-history')
    assert result.status_code == 200 and b'Unable to confirm' in result.data
    assert b'85.35%' not in result.data


def test_feature_registry_points_to_real_code_and_tests(app):
    root = Path(__file__).resolve().parents[1]
    for name, endpoint, backend, model, action, test in FEATURES:
        if endpoint is None: continue
        assert endpoint in app.view_functions, name
        assert (root/'app'/backend).is_file(), (name, backend)
        assert (root/'tests'/test).is_file(), (name,test)
        assert model and action


def test_empty_state_and_case_progress_do_not_fake_ai(client, app):
    case = seed(app)
    with app.test_request_context(): status = progress(case)
    assert next(s for s in status['steps'] if s['key']=='mfai')['state'].startswith('0 / ')
    result = client.get(f'/cases/{case.id}/mfai')
    assert b'No persisted v3 analyses yet. Select a timestamped event' in result.data
    assert b'View Training History' in result.data and b'View Predictions' in result.data
    demo = client.get(f'/demonstration?case_id={case.id}').get_data(as_text=True)
    assert demo.count('class="guide-step"') == 11
    assert 'Your next step' in demo and 'Export evidence from Meridian' in demo


def test_persisted_prediction_detail_contains_scores_provenance_review_and_is_read_only(client, app):
    case = seed(app); event = case.normalized_events[-1]
    client.post(f'/cases/{case.id}/mfai',data={'event_id':event.id})
    run = db.session.scalar(db.select(MFAIAnalysisRun))
    before = db.session.scalar(db.select(db.func.count(MFAIAnalysisRun.id)))
    response = client.get(f'/mfai/runs/{run.id}')
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert html.count('data-mfai-score=') == 7
    assert run.context_snapshot_hash in html and run.model_hash in html
    assert 'Context events (including input)' in html and 'Human review' in html
    assert f'/evidence/{run.evidence_id}' in html and 'Important features' in html
    assert db.session.scalar(db.select(db.func.count(MFAIAnalysisRun.id))) == before


def test_guidance_and_prediction_objects_are_case_isolated(client, app):
    case = seed(app); client.post(f'/cases/{case.id}/mfai',data={'event_id':case.normalized_events[0].id})
    run = db.session.scalar(db.select(MFAIAnalysisRun))
    outsider = User(username='closure-outsider',display_name='Outsider',role='Investigator',is_active=True)
    outsider.set_password('Synthetic Harbor 83! Compass'); db.session.add(outsider); db.session.commit()
    other = app.test_client()
    # Use fresh application contexts: Flask-Login's request user cannot leak from the fixture context.
    with app.app_context(): other.post('/login',data={'username':outsider.username,'password':'Synthetic Harbor 83! Compass'})
    for path in [f'/mfai/runs/{run.id}',f'/how-it-works?case_id={case.id}',f'/demonstration?case_id={case.id}',f'/feature-status?case_id={case.id}']:
        with app.app_context(): assert other.get(path).status_code == 404


def test_tool_selection_preserved_and_cross_case_evidence_denied(client, app):
    case = seed(app); evidence = db.session.scalar(db.select(Evidence).where(Evidence.case_id == case.id))
    page = client.get('/choose-case?destination=forensic_tools.case_tools&tool=tshark').get_data(as_text=True)
    assert f'/cases/{case.id}/tools?tool=tshark' in page
    result = client.get(f'/cases/{case.id}/tools?evidence_id={evidence.id}&tool=tshark')
    assert result.status_code == 200 and b'selected value="tshark"' in result.data
    assert client.get(f'/cases/{case.id}/tools?evidence_id=999999').status_code == 404
    assert client.get('/choose-case?destination=https://example.com').status_code == 400


def test_unresolved_timestamp_and_missing_bundle_show_feedback_without_prediction(client, app, tmp_path):
    case = seed(app); event = case.normalized_events[0]
    event.event_timestamp = None; db.session.commit()
    response = client.post(f'/cases/{case.id}/mfai',data={'event_id':event.id})
    assert response.status_code == 200 and b'no resolved timestamp' in response.data
    app.config['MFAI_BUNDLE_PATH'] = str(tmp_path/'missing'); reset_for_testing()
    response = client.post(f'/cases/{case.id}/mfai/batch',follow_redirects=True)
    assert response.status_code == 200 and b'no batch inference' in response.data
    assert db.session.scalar(db.select(db.func.count(MFAIAnalysisRun.id))) == 0


def test_feature_status_is_honest_without_verification_receipt(client, monkeypatch, tmp_path):
    import app.guidance.registry as registry
    monkeypatch.setattr(registry, 'ROOT', tmp_path)
    page = client.get('/feature-status').get_data(as_text=True)
    assert 'PARTIAL' in page and 'NOT IMPLEMENTED' in page
    assert 'WORKING AND VISIBLE' not in page


def test_binary_evidence_uses_tools_not_log_parser(client, app):
    import io
    from app.investigation.workflow import case_workflow
    case = seed(app)
    source = Path(__file__).resolve().parents[1]/'sample_data/phase3_forensic_tools/synthetic_network.pcap'
    upload = client.post(f'/cases/{case.id}/evidence/upload', data={
        'evidence_file': (io.BytesIO(source.read_bytes()), source.name),
        'evidence_type': 'Packet Capture', 'source_system': 'Synthetic regression fixture'},
        content_type='multipart/form-data')
    assert upload.status_code == 302
    item = db.session.scalar(db.select(Evidence).where(Evidence.case_id == case.id).order_by(Evidence.id.desc()))
    assert item.file_extension == '.pcap'
    detail = client.get(f'/evidence/{item.id}').get_data(as_text=True)
    assert 'Use TShark' in detail and 'not a supported log input' in detail
    assert f'action="/evidence/{item.id}/parse"' not in detail
    rejected = client.post(f'/evidence/{item.id}/parse', follow_redirects=True)
    assert rejected.status_code == 200 and b'Choose a compatible forensic tool' in rejected.data
    assert case_workflow(case)['pending_parse_count'] == 0
    assert client.post(f'/cases/{case.id}/parse-pending').status_code == 302
    from app.investigation.pipeline import run_forensic_pipeline
    result = run_forensic_pipeline(case)
    assert result['parsing']['skipped_non_log'] == 1 and result['parsing']['failed'] == 0
