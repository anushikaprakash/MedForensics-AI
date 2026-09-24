"""Independent Meridian Care Hospital Digital Twin application factory."""
import os
from pathlib import Path
from flask import Flask, Blueprint, abort, redirect, request, url_for
from app.config import configuration_for_environment, validate_production_config
from app.extensions import csrf, db, limiter, login_manager

def create_meridian_app(test_config=None):
    app=Flask("meridian_app",template_folder="../app/templates",static_folder="../app/static")
    app.config.from_object(configuration_for_environment())
    project_root=Path(__file__).resolve().parents[1]
    app.config.update(MERIDIAN_STANDALONE=True,DIGITAL_TWIN_ENABLED=True,EDGE_ENABLED=False,
                      RESEARCH_ENABLED=False,AI_ENABLED=False,MFAI_ENABLED=False,
                      SQLALCHEMY_DATABASE_URI=os.environ.get("MERIDIAN_DATABASE_URL", "").strip() or f"sqlite:///{(project_root/'instance'/'meridian.db').as_posix()}",
                      UPLOAD_FOLDER=os.environ.get("MERIDIAN_UPLOAD_FOLDER", "").strip() or str(project_root/"meridian_data"),
                      MAX_CONTENT_LENGTH=int(os.environ.get("MERIDIAN_MAX_CONTENT_LENGTH", os.environ.get("MAX_CONTENT_LENGTH", 10*1024*1024))))
    app.config["MERIDIAN_MONITORING_TOKEN"] = os.environ.get("MERIDIAN_MONITORING_TOKEN", "")
    if test_config: app.config.update(test_config)
    validate_production_config(app.config)
    if app.config.get("TRUST_PROXY_HEADERS"):
        from werkzeug.middleware.proxy_fix import ProxyFix
        app.wsgi_app=ProxyFix(app.wsgi_app,x_for=1,x_proto=1,x_host=1,x_port=1)
    Path(app.config["UPLOAD_FOLDER"]).mkdir(parents=True,exist_ok=True)
    db.init_app(app);csrf.init_app(app);login_manager.init_app(app);limiter.init_app(app)
    login_manager.login_view="auth.login";login_manager.login_message="Sign in as an authorized Meridian operator."
    from app import models  # noqa:F401
    from app.digital_twin import models as twin_models  # noqa:F401
    from app.monitoring import models as monitoring_models  # noqa:F401
    from app.auth import auth
    from app.digital_twin import digital_twin
    shell=Blueprint("main",__name__)
    @shell.get("/")
    def index(): return redirect(url_for("digital_twin.dashboard"))
    @shell.get("/health")
    def health(): return {"status":"ok","application":"Meridian Care Hospital Digital Twin"}
    from .monitoring_api import monitoring_api
    app.register_blueprint(auth);app.register_blueprint(shell);app.register_blueprint(digital_twin);app.register_blueprint(monitoring_api)
    csrf.exempt(monitoring_api)
    blocked_case_endpoints={"digital_twin.import_artifacts","digital_twin.import_new_case","digital_twin.import_existing_case"}
    @app.before_request
    def enforce_meridian_route_ownership():
        if request.endpoint in blocked_case_endpoints: abort(404)
    from app.digital_twin.commands import register_digital_twin_commands
    register_digital_twin_commands(app)
    from app.commands import register_commands
    register_commands(app, identity_only=True)
    from app.security.hooks import register_security_hooks
    register_security_hooks(app)
    from app.models import User
    @login_manager.user_loader
    def load_user(user_id):
        try:return db.session.get(User,int(user_id))
        except (TypeError,ValueError):return None
    @app.context_processor
    def context(): return {"meridian_site":True,"presentation_mode":False,"app_version":"1.0",
                           "research_enabled":False,"digital_twin_enabled":True,"edge_enabled":False}
    return app
