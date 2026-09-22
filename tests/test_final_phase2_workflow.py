"""Two independent temporary apps joined only by browser-equivalent ZIP requests."""
from io import BytesIO
import hashlib

import pytest

from app.extensions import db
from app.models import Case, Claim, ForensicFinding, MeridianPackageImport, ReportGenerationRun, User
from meridian_app import create_meridian_app


@pytest.mark.parametrize('scenario,incident', [('SCN-NORMAL-001', False), ('SCN-RANSOMWARE-001', True)])
def test_independent_meridian_web_export_to_complete_investigation(app, client, tmp_path, scenario, incident):
    meridian = create_meridian_app({'TESTING': True, 'SECRET_KEY': 'phase2-synthetic-test-only',
        'SQLALCHEMY_DATABASE_URI': f"sqlite:///{(tmp_path / 'separate-meridian.db').as_posix()}",
        'UPLOAD_FOLDER': str(tmp_path / 'meridian-storage'), 'WTF_CSRF_ENABLED': False,
        'RATELIMIT_ENABLED': False})
    assert meridian.config['SQLALCHEMY_DATABASE_URI'] != app.config['SQLALCHEMY_DATABASE_URI']
    with meridian.app_context():
        db.create_all()
        operator = User(username='sim-operator', display_name='Synthetic operator', role='Administrator', is_active=True)
        operator.set_password('Synthetic Meridian 47! Harbor')
        db.session.add(operator); db.session.commit()
        browser = meridian.test_client()
        assert browser.post('/login', data={'username': operator.username, 'password': 'Synthetic Meridian 47! Harbor'}).status_code == 302
        assert browser.post('/digital-twin/setup').status_code == 302
        from app.digital_twin.models import DigitalTwinHospital, SimulationSession
        hospital = db.session.scalar(db.select(DigitalTwinHospital))
        response = browser.post(f'/digital-twin/{hospital.id}/control', data={
            'action': 'start', 'scenario_code': scenario, 'random_seed': '42',
            'simulation_start': '2026-08-01T08:00', 'duration_minutes': '30',
            'event_volume': 'LOW', 'intensity': 'MEDIUM'})
        assert response.status_code == 302
        run = db.session.scalar(db.select(SimulationSession))
        assert run.status == 'Completed'
        assert browser.post(f'/digital-twin/sessions/{run.id}/generate-evidence').status_code == 302
        package = browser.get(f'/digital-twin/sessions/{run.id}/evidence-package.zip')
        assert package.status_code == 200
        package_bytes = package.data
        assert db.session.scalar(db.select(db.func.count(Case.id))) == 0
        db.session.remove()

    response = client.post('/evidence/import-meridian', data={'destination': 'new',
        'package_file': (BytesIO(package_bytes), 'meridian.zip')}, content_type='multipart/form-data')
    assert response.status_code == 302
    imported = db.session.scalar(db.select(MeridianPackageImport))
    assert imported.status == 'COMPLETE'
    case = db.session.get(Case, imported.case_id)
    for evidence in case.evidence_items:
        assert client.post(f'/evidence/{evidence.id}/verify').status_code == 302
        assert client.post(f'/evidence/{evidence.id}/parse').status_code == 302
        assert client.get(f'/evidence/{evidence.id}/events').status_code == 200
        assert hashlib.sha256(client.get(f'/evidence/{evidence.id}/download').data).hexdigest() == evidence.sha256_hash
    assert client.post(f'/cases/{case.id}/timeline/build').status_code == 302
    assert client.post(f'/cases/{case.id}/detection/run').status_code == 302
    findings = db.session.scalars(db.select(ForensicFinding).where(ForensicFinding.case_id == case.id)).all()
    assert bool([f for f in findings if f.rule_id == 'RANSOM-001']) is incident
    if not incident:
        assert not findings
    for finding in findings:
        assert client.post(f'/findings/{finding.id}/status', data={'status': 'Under Review', 'reviewed_by': 'Synthetic Reviewer'}).status_code == 302
        assert client.post(f'/findings/{finding.id}/note', data={'note': 'Reviewing original linked records.'}).status_code == 302
        db.session.expire(finding)
        assert finding.status == 'Under Review' and finding.investigator_note
        assert finding.event_links
    app.config['MFAI_ENABLED'] = True
    event = case.normalized_events[0]
    inference = client.post(f'/cases/{case.id}/mfai', data={'event_id': event.id})
    assert inference.status_code == 200 and b'data-mfai-score=' in inference.data
    response = client.post(f'/cases/{case.id}/claims/new', data={
        'claim_text': f'Event {event.event_number} records authentication activity.',
        'claim_type': 'Authentication', 'submitted_by': 'Synthetic Investigator', 'status': 'Draft'})
    assert response.status_code == 302
    claim = db.session.scalar(db.select(Claim).where(Claim.case_id == case.id))
    assert claim is not None
    assert client.post(f'/claims/{claim.id}/verify').status_code == 302
    assert client.get(f'/claims/{claim.id}').status_code == 200
    assert client.get(f'/cases/{case.id}/lineage').status_code == 200
    response = client.post(f'/cases/{case.id}/reports/new', data={
        'report_title': 'Phase 2 synthetic workflow report', 'report_type': 'Full Forensic Investigation Report',
        'prepared_by': 'Synthetic Investigator', 'include_case_information': 'y',
        'include_evidence_inventory': 'y', 'include_chain_of_custody': 'y', 'include_findings': 'y'})
    assert response.status_code == 302
    report = db.session.scalar(db.select(ReportGenerationRun).where(ReportGenerationRun.case_id == case.id))
    assert report and report.status.startswith('Completed')
    assert client.post(f'/reports/{report.id}/verify').status_code == 302
    assert report.pdf_integrity_status == 'Verified'
    for kind in ('pdf', 'html', 'json', 'manifest'):
        assert client.get(f'/reports/{report.id}/download/{kind}').status_code == 200
    db.session.expire_all()
    assert client.get(f'/cases/{case.id}/reports').status_code == 200
    from app import create_app
    reopened = create_app(dict(app.config))
    with reopened.app_context():
        fresh = reopened.test_client()
        assert fresh.post('/login', data={'username': 'test-admin', 'password': 'Harbor Quartz 47! Beacon'}).status_code == 302
        assert fresh.get(f'/cases/{case.id}/events').status_code == 200
        assert fresh.get(f'/reports/{report.id}/download/pdf').data.startswith(b'%PDF')
    print(f'PHASE2_E2E {scenario}: {len(case.evidence_items)} evidence, {len(case.normalized_events)} events, {len(findings)} findings; four report downloads verified')
