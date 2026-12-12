"""Independent web-runtime and package-boundary checks."""
import hashlib
from datetime import datetime,timedelta,timezone
from io import BytesIO
from zipfile import ZipFile
from app import create_app
from app.extensions import db
from app.interoperability.meridian_package import manifest_digest, validate_manifest, PackageValidationError
from app.models import User
from meridian_app import create_meridian_app
from app.digital_twin.services import setup_demo_hospital
from app.digital_twin.normal_behavior import NormalBehaviourConfiguration
from app.digital_twin.scenario_engine import ScenarioConfiguration
from app.digital_twin.scenario_runs import create_scenario_run,execute_scenario_run
from app.digital_twin.evidence_generation import generate_evidence_artifacts
from app.digital_twin.package_export import build_evidence_package

def _config(tmp_path):
    return {"TESTING":True,"SECRET_KEY":"test","SQLALCHEMY_DATABASE_URI":f"sqlite:///{(tmp_path/'db.sqlite').as_posix()}","UPLOAD_FOLDER":str(tmp_path/'storage'),"WTF_CSRF_ENABLED":False}

def test_medforensics_has_no_digital_twin_routes_or_navigation(tmp_path):
    app=create_app(_config(tmp_path))
    assert not any(str(rule).startswith('/digital-twin') for rule in app.url_map.iter_rules())
    with app.app_context():
        db.create_all();u=User(username='admin',display_name='Admin',role='Administrator',is_active=True);u.set_password('Long safe password 42!');db.session.add(u);db.session.commit()
        client=app.test_client();client.post('/login',data={'username':'admin','password':'Long safe password 42!'})
        page=client.get('/')
        nav=page.data.split(b'<nav aria-label="Primary navigation"',1)[1].split(b'</nav>',1)[0]
        assert page.status_code==200 and b'MedForensics AI' in page.data and b'>Digital Twin<' not in nav
        assert client.get('/digital-twin').status_code==404
        assert client.get('/evidence/import-meridian').status_code==200

def test_meridian_factory_has_own_surface(tmp_path):
    app=create_meridian_app(_config(tmp_path))
    rules={str(rule) for rule in app.url_map.iter_rules()}
    assert '/digital-twin' in rules and not any(rule.startswith('/cases') for rule in rules)
    assert 'generate-synthetic-evidence' in app.cli.list_commands(None)
    with app.app_context():
        db.create_all();u=User(username='operator',display_name='Operator',role='Administrator',is_active=True);u.set_password('Long safe password 42!');db.session.add(u);db.session.commit()
        client=app.test_client();client.post('/login',data={'username':'operator','password':'Long safe password 42!'})
        root=client.get('/',follow_redirects=True);page=client.get('/digital-twin')
        assert root.status_code==page.status_code==200
        assert b'Meridian Care Hospital Digital Twin' in root.data
        assert b'Synthetic Healthcare Cyber Range' in root.data
        assert b'Command Center' not in page.data and b'>Cases<' not in page.data
        assert client.get('/cases').status_code==404

def test_package_contract_is_canonical_and_truth_free():
    artifact_hash=hashlib.sha256(b'event').hexdigest()
    value={"package_schema_version":"1.0","package_id":"MERIDIAN-PKG-SIM-2026-0001","source_environment":"Meridian Care Hospital Digital Twin","source_environment_version":"2.0","source_run_reference":"SIM-2026-0001","synthetic":True,"generator_version":"v1","artifacts":[{"artifact_id":"ART-1","filename":"events.json","format":"JSON","source_category":"authentication","record_count":1,"sha256":artifact_hash}]}
    value['manifest_sha256']=manifest_digest(value);assert validate_manifest(value)==value
    leaked=dict(value);leaked['ground_truth']={}
    try: validate_manifest(leaked)
    except PackageValidationError: pass
    else: raise AssertionError('ground truth accepted')

def test_meridian_runs_and_exports_without_medforensics_routes(tmp_path):
    app=create_meridian_app(_config(tmp_path))
    with app.app_context():
        db.create_all();operator=User(username='operator',display_name='Operator',role='Administrator',is_active=True);operator.set_password('Long safe password 42!');db.session.add(operator);db.session.commit()
        hospital,_=setup_demo_hospital(operator)
        normal=NormalBehaviourConfiguration(42,datetime(2026,8,1,8,tzinfo=timezone.utc),timedelta(minutes=30),'LOW')
        run=create_scenario_run(hospital,ScenarioConfiguration('SCN-NORMAL-001',normal),operator);execute_scenario_run(run,operator);generate_evidence_artifacts(run,operator)
        payload,manifest=build_evidence_package(run,operator)
        with ZipFile(BytesIO(payload)) as archive:
            assert set(archive.namelist())=={'evidence_manifest.json',*[row['filename'] for row in manifest['artifacts']]}
            assert all('truth' not in name.lower() for name in archive.namelist())

def test_meridian_incident_simulation_and_export_remain_standalone(tmp_path):
    app=create_meridian_app(_config(tmp_path))
    with app.app_context():
        db.create_all();operator=User(username='incident-operator',display_name='Incident Operator',role='Administrator',is_active=True);operator.set_password('Long safe password 42!');db.session.add(operator);db.session.commit()
        hospital,_=setup_demo_hospital(operator)
        normal=NormalBehaviourConfiguration(42,datetime(2026,8,1,8,tzinfo=timezone.utc),timedelta(minutes=30),'LOW')
        run=create_scenario_run(hospital,ScenarioConfiguration('SCN-RANSOMWARE-001',normal),operator)
        execute_scenario_run(run,operator);generated=generate_evidence_artifacts(run,operator)
        payload,manifest=build_evidence_package(run,operator)
        assert run.case_id is None and run.status=='Completed'
        assert manifest['package_id']==f'MERIDIAN-PKG-{run.session_reference}'
        assert len(manifest['artifacts'])==generated['artifact_count'] and payload
