"""Deployment-mode contracts without opening public listeners."""
import importlib
import os
import socket
import pytest
from app import create_app
from app.config import LanConfig, ProductionConfig, configuration_for_environment
from meridian_app import create_meridian_app
from tools.network_urls import lan_ipv4

def test_lan_config_is_debug_off(monkeypatch):
    monkeypatch.setenv("APP_ENV","lan")
    assert configuration_for_environment() is LanConfig and LanConfig.DEBUG is False

def test_both_factories_remain_separate_in_lan_mode(monkeypatch,tmp_path):
    monkeypatch.setenv("APP_ENV","lan"); monkeypatch.setenv("SECRET_KEY","deployment-test-secret-with-more-than-32-characters")
    common={"SQLALCHEMY_DATABASE_URI":f"sqlite:///{(tmp_path/'shared.db').as_posix()}","UPLOAD_FOLDER":str(tmp_path/'uploads'),"WTF_CSRF_ENABLED":False}
    med=create_app(common); meridian=create_meridian_app(common)
    assert med.config["ENVIRONMENT_NAME"]==meridian.config["ENVIRONMENT_NAME"]=="lan"
    assert med.debug is meridian.debug is False
    assert not any(str(rule).startswith('/digital-twin') for rule in med.url_map.iter_rules())
    assert any(str(rule).startswith('/digital-twin') for rule in meridian.url_map.iter_rules())

def test_upload_limits_are_environment_configurable(monkeypatch):
    monkeypatch.setenv("MAX_CONTENT_LENGTH","2097152")
    module=importlib.reload(importlib.import_module("app.config"))
    assert module.BaseConfig.MAX_CONTENT_LENGTH==2097152

def test_network_helper_uses_private_non_loopback(monkeypatch):
    monkeypatch.setattr(socket,"getaddrinfo",lambda *a,**k:[(socket.AF_INET,0,0,"",("192.168.20.15",0))])
    class FailedProbe:
        def __enter__(self): raise OSError
        def __exit__(self,*args): return False
    monkeypatch.setattr(socket,"socket",lambda *a,**k:FailedProbe())
    assert lan_ipv4()=="192.168.20.15"

def test_production_rejects_missing_secret(monkeypatch):
    monkeypatch.setenv("APP_ENV","production"); monkeypatch.delenv("SECRET_KEY",raising=False)
    with pytest.raises(RuntimeError,match="SECRET_KEY"): create_meridian_app()
