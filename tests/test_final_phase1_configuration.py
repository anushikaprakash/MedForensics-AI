"""Deployment, readiness, UI-contract and safe-copy regressions."""
import hashlib
import json
from pathlib import Path
import sqlite3
import subprocess

import pytest
from flask import render_template

from app.config import validate_production_config
from app.extensions import db
from app.security.readiness import additional_checks, migration_state, model_state

ROOT=Path(__file__).resolve().parents[1]


def secure_config(app):
    config=dict(app.config)
    storage_root = Path(app.config["UPLOAD_FOLDER"]).resolve().parent
    config.update(ENVIRONMENT_NAME="production", SECRET_KEY="Synthetic-configuration-test-72!Harbor",
                  HTTPS_ENABLED=True, SESSION_COOKIE_SECURE=True, SESSION_COOKIE_HTTPONLY=True,
                  SESSION_COOKIE_SAMESITE="Lax", PREFERRED_URL_SCHEME="https", WTF_CSRF_ENABLED=True,
                  DEBUG=False, RATELIMIT_ENABLED=True, RATELIMIT_STORAGE_URI="redis://localhost:6379/0",
                  SQLALCHEMY_DATABASE_URI="postgresql+psycopg://example.invalid/medforensics",
                  TRUST_PROXY_HEADERS=True, TRUSTED_HOSTS=["medforensics.example"],
                  PUBLIC_BASE_URL="https://medforensics.example", STORAGE_BACKEND="filesystem",
                  STORAGE_ROOT=str(storage_root), PERSISTENT_STORAGE_REQUIRED=True,
                  UPLOAD_FOLDER=str(storage_root / "uploads"), REPORT_FOLDER=str(storage_root / "reports"),
                  BACKUP_FOLDER=str(storage_root / "backups"), PACKAGE_FOLDER=str(storage_root / "packages"),
                  FORENSIC_WORKSPACE_ROOT=str(storage_root / "forensic-workspaces"),
                  FORENSIC_ACQUISITION_ROOT=str(storage_root / "forensic-acquisitions"),
                  FORENSIC_EXECUTION_MODE="worker",
                  WORKER_TOKEN_PEPPER="Synthetic-worker-pepper-93!Compass")
    return config


@pytest.mark.parametrize("key,value",[("HTTPS_ENABLED",False),("SESSION_COOKIE_SECURE",False),
    ("SESSION_COOKIE_HTTPONLY",False),("SESSION_COOKIE_SAMESITE","None"),("PREFERRED_URL_SCHEME","http"),
    ("DEBUG",True),("RATELIMIT_ENABLED",False),("RATELIMIT_STORAGE_URI","memory://"),("WTF_CSRF_ENABLED",False),
    ("TRUST_PROXY_HEADERS",False),("TRUSTED_HOSTS",None),("PUBLIC_BASE_URL","http://medforensics.example"),
    ("SQLALCHEMY_DATABASE_URI","sqlite:///unsafe-production.db"),("PERSISTENT_STORAGE_REQUIRED",False),
    ("FORENSIC_EXECUTION_MODE","local"),("WORKER_TOKEN_PEPPER","short")])
def test_production_rejects_insecure_settings(app,key,value):
    config=secure_config(app); config[key]=value
    with pytest.raises(RuntimeError): validate_production_config(config)


def test_secure_config_and_local_http_still_work(app,unauthenticated_client):
    validate_production_config(secure_config(app))
    assert unauthenticated_client.get("/login").status_code==200
    app.config["ENVIRONMENT_NAME"]="production"
    assert unauthenticated_client.get("/login").status_code==400
    assert unauthenticated_client.get("/login",base_url="https://localhost").status_code==200


def test_proxy_ip_uses_configured_hop_not_leftmost_header(app):
    from app.security.audit import request_ip
    app.config["TRUST_PROXY_HEADERS"]=True
    with app.test_request_context("/",environ_base={"REMOTE_ADDR":"10.0.0.4"},headers={"X-Forwarded-For":"spoofed, 10.0.0.4"}):
        assert request_ip()=="10.0.0.4"


def test_meridian_default_separate_and_override_explicit(monkeypatch,tmp_path):
    from meridian_app import create_meridian_app
    monkeypatch.delenv("MERIDIAN_DATABASE_URL",raising=False)
    config={"TESTING":True,"UPLOAD_FOLDER":str(tmp_path/"uploads"),"RATELIMIT_ENABLED":False}
    app=create_meridian_app(config)
    assert app.config["SQLALCHEMY_DATABASE_URI"].endswith("/instance/meridian.db")
    assert {"init-db","create-admin"} <= set(app.cli.commands)
    assert "reset-admin-password" not in app.cli.commands
    explicit=f"sqlite:///{(tmp_path/'operator-choice.db').as_posix()}"
    monkeypatch.setenv("MERIDIAN_DATABASE_URL",explicit)
    assert create_meridian_app(config).config["SQLALCHEMY_DATABASE_URI"]==explicit


def test_readiness_reports_missing_revision_bundle_and_shared_override(app,monkeypatch):
    assert migration_state()[1] is False
    app.config.update(MFAI_ENABLED=True,MFAI_BUNDLE_PATH="does-not-exist")
    assert model_state()[1] is False
    monkeypatch.setenv("MERIDIAN_DATABASE_URL",str(db.engine.url))
    checks={name:(text,ok) for name,text,ok in additional_checks()}
    assert checks["Meridian separation"][1] is False
    assert checks["Runtime dependencies"][1] is True


def test_runtime_numpy_explicit_and_installed_closure_matches_lock():
    from tools.runtime_dependencies import runtime_closure
    assert "numpy==2.5.1" in (ROOT/"requirements.txt").read_text()
    locked=(ROOT/"requirements-runtime-lock.txt").read_text()
    assert all(f"{name}=={version}" in locked for name,version in runtime_closure())


def test_progress_metrics_no_inline_style(client, app):
    with app.test_request_context("/research"):
        from flask_login import login_user
        from app.models import User
        login_user(db.session.scalar(db.select(User)))
        html=render_template("research/dashboard.html",latest_metrics={"Precision":.375},
                             counts={"total":0,"completed":0,"failed":0,"scenarios":0,"runs":0},experiments=[])
        assert 'value="0.375"' in html and 'max="1"' in html and '37.50%' in html
        assert 'style="width:' not in html
    assert "'unsafe-inline'" not in client.get("/research").headers["Content-Security-Policy"]


def test_theme_initialization_executes_saved_light_dark_system_and_failure():
    script=r'''
const vm=require('node:vm'), fs=require('node:fs'), assert=require('node:assert/strict');
const source=fs.readFileSync('app/static/js/theme-init.js','utf8');
for(const [saved,system,expected] of [['light',true,'light'],['dark',false,'dark'],['system',true,'light'],['system',false,'light'],[null,true,'light'],['invalid',true,'light']]) {
 const document={documentElement:{dataset:{}}};
 const localStorage={getItem:key=>{assert.equal(key,'medforensics-theme-v2');return saved}};
 vm.runInNewContext(source,{document,localStorage,window:{matchMedia:()=>({matches:system})}});
 assert.equal(document.documentElement.dataset.theme,expected);
}
const document={documentElement:{dataset:{}}};
vm.runInNewContext(source,{document,localStorage:{getItem:()=>{throw Error('blocked')}},window:{}});
assert.equal(document.documentElement.dataset.theme,'light');
console.log('7 theme preference checks passed');
'''
    result=subprocess.run(["node","-e",script],cwd=ROOT,capture_output=True,text=True,timeout=15)
    assert result.returncode==0,result.stderr


def test_safe_database_copy_and_non_overwrite(tmp_path):
    from tools.separate_meridian_database import copy_database
    source=tmp_path/"source.db"; dest=tmp_path/"independent.db"
    with sqlite3.connect(source) as connection:
        connection.execute("CREATE TABLE sample(id INTEGER PRIMARY KEY, value TEXT)")
        connection.execute("INSERT INTO sample VALUES(1,'synthetic')")
    original=hashlib.sha256(source.read_bytes()).hexdigest()
    result=copy_database(source,dest)
    assert result["sha256"]==hashlib.sha256(dest.read_bytes()).hexdigest()
    assert hashlib.sha256(source.read_bytes()).hexdigest()==original
    with sqlite3.connect(dest) as connection: assert connection.execute("SELECT value FROM sample").fetchone()==("synthetic",)
    with pytest.raises(ValueError): copy_database(source,dest)
    with pytest.raises(ValueError): copy_database(source,source)
