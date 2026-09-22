"""Action-level coverage for Phase 2 wiring; synthetic temporary fixtures only."""
from io import BytesIO
import hashlib

import pytest

from app.demo import setup_demo
from app.extensions import db
from app.models import Case, CaseAssignment, NormalizedEvent, SecurityAuditLog, User
from app.security.audit import record_event


def demo():
    admin = db.session.scalar(db.select(User).where(User.username == 'test-admin'))
    return setup_demo(admin, complete=True)['case']


def sign_in(app, user):
    client = app.test_client()
    with app.app_context():
        assert client.post('/login', data={'username': user.username, 'password': 'Synthetic-only Harbor 47!'}).status_code == 302
    class IsolatedClient:
        # The shared fixture holds an app context; requests by another account
        # must not reuse Flask-Login's g cache from the administrator's request.
        def get(self, *args, **kwargs):
            with app.app_context():
                return client.get(*args, **kwargs)
        def post(self, *args, **kwargs):
            with app.app_context():
                return client.post(*args, **kwargs)
    return IsolatedClient()


def outsider(role='Investigator'):
    user = User(username='phase2-reader', display_name='Synthetic reader', role=role, is_active=True)
    user.set_password('Synthetic-only Harbor 47!')
    db.session.add(user)
    db.session.commit()
    return user


def test_local_insights_disabled_is_explicit_and_no_inference_on_get(client, app):
    case = demo()
    response = client.get(f'/cases/{case.id}/mfai')
    assert response.status_code == 200
    assert b'MFAI is disabled' in response.data
    assert b'AI suggestion' in response.data
    assert 'mfai_phase15_orchestrator' not in app.extensions
    assert b'/cases/1/mfai' in client.get(f'/cases/{case.id}').data


def test_local_insights_real_prediction_has_seven_scores_source_and_no_persistence(client, app):
    case = demo()
    event = case.normalized_events[0]
    app.config['MFAI_ENABLED'] = True
    original = (event.description, event.severity, event.evidence.sha256_hash)
    response = client.post(f'/cases/{case.id}/mfai', data={'event_id': event.id})
    assert response.status_code == 200
    text = response.get_data(as_text=True)
    assert 'VERIFIED' in text and 'Prediction timestamp' in text
    assert text.count('data-mfai-score=') == 7
    assert event.event_number in text and event.evidence.evidence_number in text
    assert 'not forensic proof' in text and 'not persisted' in text
    audit_rows = db.session.scalars(db.select(SecurityAuditLog).where(SecurityAuditLog.case_id == case.id, SecurityAuditLog.category == 'MFAI Analysis')).all()
    assert [(row.action, row.outcome) for row in audit_rows] == [('MFAI analysis requested', 'Requested'), ('MFAI analysis completed', 'Success')]
    db.session.expire_all()
    assert (event.description, event.severity, event.evidence.sha256_hash) == original
    assert 'data-mfai-score=' not in client.get(f'/cases/{case.id}/mfai').get_data(as_text=True)


@pytest.mark.parametrize('enabled', [False, True])
def test_local_mfai_status_safe_and_scoped(client, app, enabled):
    case = demo()
    app.config['MFAI_ENABLED'] = enabled
    response = client.get(f'/cases/{case.id}/mfai/status')
    assert response.status_code == 200
    assert (b'Verified' if enabled else b'Disabled') in response.data
    assert str(app.config['MFAI_BUNDLE_PATH']).encode() not in response.data
    other = sign_in(app, outsider())
    assert other.get(f'/cases/{case.id}/mfai/status').status_code == 404
    assert other.post(f'/cases/{case.id}/mfai', data={'event_id': case.normalized_events[0].id}).status_code == 404


def test_local_mfai_rejects_foreign_event_and_missing_bundle(client, app, tmp_path):
    case = demo()
    second = Case(case_number='MF-P2-OTHER', title='Other', hospital_name='Synthetic', incident_type='Other', status='Open', priority='Low')
    db.session.add(second); db.session.commit()
    app.config['MFAI_ENABLED'] = True
    assert client.post(f'/cases/{second.id}/mfai', data={'event_id': case.normalized_events[0].id}).status_code == 404
    app.config['MFAI_BUNDLE_PATH'] = str(tmp_path / 'missing')
    response = client.post(f'/cases/{case.id}/mfai', data={'event_id': case.normalized_events[0].id})
    assert response.status_code == 200 and b'unavailable' in response.data.lower()
    assert b'Traceback' not in response.data


def test_threat_findings_are_scoped_filterable_and_source_linked(client, app):
    case = demo()
    response = client.get('/detection/rules?severity=High')
    assert response.status_code == 200 and b'Stored threat findings' in response.data
    assert case.case_number.encode() in response.data and b'/findings/' in response.data
    assert b'not live hospital monitoring' in response.data
    other = sign_in(app, outsider())
    hidden = other.get('/detection/rules')
    assert hidden.status_code == 200 and case.case_number.encode() not in hidden.data
    assert b'No authorized findings' in hidden.data


def test_metadata_search_matches_filename_and_shows_case_without_cross_case_leak(client, app):
    case = demo()
    evidence = case.evidence_items[0]
    response = client.get('/search', query_string={'q': evidence.original_filename})
    assert evidence.evidence_number.encode() in response.data
    assert case.case_number.encode() in response.data
    other = sign_in(app, outsider())
    assert evidence.evidence_number.encode() not in other.get('/search', query_string={'q': evidence.original_filename}).data
    assert b'No authorized' in client.get('/search?q=%25%25%25').data


def test_inventory_processing_hash_and_detail_lineage(client, app):
    case = demo()
    evidence = case.evidence_items[0]
    page = client.get(f'/cases/{case.id}/evidence')
    assert evidence.sha256_hash.encode() in page.data
    assert b'Processing' in page.data and b'Completed' in page.data
    detail = client.get(f'/evidence/{evidence.id}')
    assert b'Related findings' in detail.data and b'Trace Evidence' in detail.data
    assert hashlib.sha256(client.get(f'/evidence/{evidence.id}/download').data).hexdigest() == evidence.sha256_hash


def test_auditor_cannot_enumerate_unassigned_audit_in_list_detail_export(app):
    case = demo()
    log = record_event('Restricted case operation', 'Private category', case_id=case.id, target_reference='PRIVATE-PHASE2-REF')
    user = outsider('Auditor')
    client = sign_in(app, user)
    for path in ['/audit', '/audit/export.csv']:
        page = client.get(path)
        assert page.status_code == 200
        assert b'PRIVATE-PHASE2-REF' not in page.data
        assert b'Private category' not in page.data
    assert client.get(f'/audit/{log.id}').status_code == 404
    db.session.add(CaseAssignment(case_id=case.id, user_id=user.id, access_level='Viewer', is_active=True))
    db.session.commit()
    assert b'PRIVATE-PHASE2-REF' in client.get(f'/audit/{log.id}').data


def test_investigator_health_uses_real_internal_checks_without_admin_access(app):
    client = sign_in(app, outsider())
    page = client.get('/system-health')
    assert page.status_code == 200
    for word in (b'Database', b'Evidence storage', b'Report storage', b'Migration', b'MFAI'):
        assert word in page.data
    assert b'not external hospital monitoring' in page.data
    assert client.get('/admin/users').status_code == 403
    assert client.get('/audit').status_code == 403


def test_case_workspace_exposes_existing_stages_and_present_mode(client, app):
    case = demo()
    page = client.get(f'/cases/{case.id}')
    for suffix in ('evidence', 'events', 'timeline', 'findings', 'mfai', 'claims', 'lineage', 'reports'):
        assert f'/cases/{case.id}/{suffix}'.encode() in page.data
    assert client.post('/presentation-mode', data={'next': f'/cases/{case.id}'}).status_code == 302
    assert b'presentation-mode' in client.get(f'/cases/{case.id}').data


def test_custody_records_current_actor_not_original_uploader(app):
    case = demo()
    user = outsider()
    db.session.add(CaseAssignment(case_id=case.id, user_id=user.id, access_level='Contributor', is_active=True))
    db.session.commit()
    evidence = case.evidence_items[0]
    client = sign_in(app, user)
    assert client.get(f'/evidence/{evidence.id}/download').status_code == 200
    from app.models import EvidenceAuditLog
    log = db.session.scalar(db.select(EvidenceAuditLog).where(EvidenceAuditLog.evidence_id == evidence.id, EvidenceAuditLog.action == 'Downloaded').order_by(EvidenceAuditLog.id.desc()))
    assert log.actor == user.username


def test_missing_generated_report_returns_safe_not_found(client, app):
    from app.models import ReportGenerationRun
    from app.reports.services import run_dir
    case = demo()
    report = db.session.scalar(db.select(ReportGenerationRun).where(ReportGenerationRun.case_id == case.id))
    # Fixture output only, never an existing user's report.
    (run_dir(report) / report.pdf_filename).unlink()
    response = client.get(f'/reports/{report.id}/download/pdf')
    assert response.status_code == 404
    assert b'Traceback' not in response.data


def test_user_list_is_bounded_and_searchable(client, app):
    db.session.add_all([User(username=f'page-user-{i:03d}', display_name=f'Synthetic {i}',
        role='Investigator', is_active=False, password_hash='test-only-not-a-valid-login') for i in range(30)])
    db.session.commit()
    first = client.get('/admin/users')
    assert b'page-user-000' in first.data and b'page-user-029' not in first.data
    assert b'page-user-029' in client.get('/admin/users?page=2').data
    assert b'page-user-029' in client.get('/admin/users?q=page-user-029').data


def test_local_mfai_csrf_and_read_only_assignment_cannot_run(client, app):
    case = demo()
    event_id = case.normalized_events[0].id
    app.config.update(MFAI_ENABLED=True, WTF_CSRF_ENABLED=True)
    assert client.post(f'/cases/{case.id}/mfai', data={'event_id': event_id}).status_code == 400
    app.config['WTF_CSRF_ENABLED'] = False
    user = outsider('Reviewer')
    db.session.add(CaseAssignment(case_id=case.id, user_id=user.id, access_level='Reviewer', is_active=True))
    db.session.commit()
    reader = sign_in(app, user)
    assert reader.get(f'/cases/{case.id}/mfai').status_code == 200
    assert reader.post(f'/cases/{case.id}/mfai', data={'event_id': event_id}).status_code == 404


def test_archived_case_does_not_offer_or_execute_local_ai(client, app):
    case = demo()
    app.config['MFAI_ENABLED'] = True
    case.is_archived = True
    db.session.commit()
    page = client.get(f'/cases/{case.id}/mfai')
    assert page.status_code == 200 and b'Analyze Event</button>' not in page.data
    assert client.post(f'/cases/{case.id}/mfai', data={'event_id': case.normalized_events[0].id}).status_code == 403
