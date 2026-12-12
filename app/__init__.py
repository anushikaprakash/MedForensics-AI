"""Application factory for MedForensics AI."""

import logging
from pathlib import Path

from flask import Flask, render_template, session
from flask_wtf.csrf import CSRFError

from .config import TestingConfig, configuration_for_environment, validate_production_config
from .extensions import csrf, db, limiter, login_manager, migrate
from .routes import main


def create_app(test_config: dict | None = None) -> Flask:
    """Create and configure the MedForensics AI Flask application."""
    app = Flask(__name__, instance_relative_config=True)
    config_class = TestingConfig if test_config and test_config.get("TESTING") else configuration_for_environment()
    app.config.from_object(config_class)

    if test_config is not None:
        app.config.from_mapping(test_config)
        if app.config.get("TESTING") and "REPORT_FOLDER" not in test_config:
            app.config["REPORT_FOLDER"] = str(Path(app.config["UPLOAD_FOLDER"]).parent / "reports")
            app.config["GENERATED_REPORTS_FOLDER"] = app.config["REPORT_FOLDER"]
        if app.config.get("TESTING") and "BACKUP_FOLDER" not in test_config:
            app.config["BACKUP_FOLDER"] = str(Path(app.config["UPLOAD_FOLDER"]).parent / "backups")
        if app.config.get("TESTING") and "RESEARCH_DATA_FOLDER" not in test_config:
            app.config["RESEARCH_DATA_FOLDER"] = str(Path(app.config["UPLOAD_FOLDER"]).parent / "research_data")
        if app.config.get("TESTING") and "PACKAGE_FOLDER" not in test_config:
            app.config["PACKAGE_FOLDER"] = str(Path(app.config["UPLOAD_FOLDER"]).parent / "packages")
        if app.config.get("TESTING") and "FORENSIC_WORKSPACE_ROOT" not in test_config:
            app.config["FORENSIC_WORKSPACE_ROOT"] = str(Path(app.config["UPLOAD_FOLDER"]).parent / "forensic-workspaces")

    from .local_connector_config import configure_local_connector
    configure_local_connector(app.config, Path(__file__).resolve().parents[1])

    # The simulator is owned exclusively by create_meridian_app().  Ignore stale
    # deployment flags here so MedForensics cannot render links to an unregistered
    # Digital Twin blueprint.
    app.config["DIGITAL_TWIN_ENABLED"] = False

    validate_production_config(app.config)
    from .operations.logging import configure_logging
    configure_logging(app)
    if app.config.get("TRUST_PROXY_HEADERS"):
        from werkzeug.middleware.proxy_fix import ProxyFix
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_port=1)
    if app.config.get("DEVELOPMENT_SECRET_FALLBACK"):
        app.logger.warning("SECRET_KEY is not set; sessions will reset when this development process restarts.")

    Path(app.instance_path).mkdir(parents=True, exist_ok=True)
    from .storage import configure_storage
    configure_storage(app)
    if app.config.get("RESEARCH_ENABLED"):
        Path(app.config["RESEARCH_DATA_FOLDER"]).mkdir(parents=True, exist_ok=True)

    db.init_app(app)
    migrate.init_app(app, db)
    csrf.init_app(app)
    login_manager.init_app(app)
    limiter.init_app(app)
    login_manager.login_view = "auth.login"
    login_manager.login_message = "Sign in to access MedForensics AI."
    login_manager.login_message_category = "error"

    from . import models  # noqa: F401 - models must be visible to migrations
    from .cases import cases
    from .commands import register_commands
    from .evidence import evidence
    from .events import events
    from .timeline import timeline
    from .detection import detection
    from .ai_assistant import ai_assistant
    from .claims import claims
    from .reports import reports
    from .auth import auth
    from .admin import admin
    from .security import security
    from .research import research
    from .research import models as research_models  # noqa: F401 - migration discovery
    from .digital_twin import models as digital_twin_models  # noqa: F401 - migration discovery
    from .monitoring import models as monitoring_models  # noqa: F401 - migration discovery
    from .edge import edge
    from .edge import models as edge_models  # noqa: F401 - migration discovery
    from .research.commands import register_research_commands
    from .security.hooks import register_security_hooks
    from .investigation import investigation
    from .forensic_tools import forensic_tools
    from .forensic_worker import forensic_worker
    from .investigation.commands import register_investigation_commands

    app.register_blueprint(auth)
    app.register_blueprint(main)
    app.register_blueprint(cases)
    app.register_blueprint(evidence)
    app.register_blueprint(events)
    app.register_blueprint(timeline)
    app.register_blueprint(detection)
    app.register_blueprint(ai_assistant)
    app.register_blueprint(claims)
    app.register_blueprint(reports)
    app.register_blueprint(admin)
    app.register_blueprint(security)
    app.register_blueprint(investigation)
    from .monitoring import monitoring
    app.register_blueprint(monitoring)
    from .guidance import guidance
    app.register_blueprint(guidance)
    app.register_blueprint(forensic_tools)
    app.register_blueprint(forensic_worker)
    csrf.exempt(forensic_worker)
    app.register_blueprint(research)
    if app.config.get("EDGE_ENABLED"):
        app.register_blueprint(edge)
    register_commands(app)
    register_research_commands(app)
    register_investigation_commands(app)
    from .monitoring.commands import register_monitoring_commands
    register_monitoring_commands(app)
    register_security_hooks(app)

    from .models import User

    @login_manager.user_loader
    def load_user(user_id: str):
        try:
            return db.session.get(User, int(user_id))
        except (TypeError, ValueError):
            return None

    @app.template_filter("filesize")
    def format_filesize(size: int) -> str:
        if size < 1024:
            return f"{size} B"
        if size < 1024 * 1024:
            return f"{size / 1024:.1f} KB"
        return f"{size / (1024 * 1024):.1f} MB"

    @app.context_processor
    def security_template_helpers():
        from flask_login import current_user
        from .security.permissions import can_review_findings, can_write_case
        from .version import APP_VERSION, RELEASE_NAME
        def navigation_case():
            """Resolve a read-only, authorized fallback for case module shortcuts."""
            from .models import Case
            from .security.permissions import case_scope_statement
            if not current_user.is_authenticated:
                return None
            return db.session.scalar(
                case_scope_statement(current_user)
                .order_by(Case.updated_at.desc(), Case.id.desc()).limit(1)
            )
        monitoring_alerts = []
        if current_user.is_authenticated:
            from .monitoring.models import IncidentCandidate
            monitoring_alerts = db.session.scalars(
                db.select(IncidentCandidate).where(IncidentCandidate.status.in_(("New", "Investigating")))
                .order_by(IncidentCandidate.severity.desc(), IncidentCandidate.created_at.desc()).limit(5)
            ).all()
        return {
            "navigation_case": navigation_case,
            "app_version": APP_VERSION,
            "release_name": RELEASE_NAME,
            "can_write_case": lambda case_id: (
                current_user.is_authenticated and can_write_case(current_user, case_id)
            ),
            "can_review_case": lambda case_id: (
                current_user.is_authenticated and can_review_findings(current_user, case_id)
            ),
            "research_enabled": app.config.get("RESEARCH_ENABLED", False),
            "digital_twin_enabled": app.config.get("DIGITAL_TWIN_ENABLED", False),
            "edge_enabled": app.config.get("EDGE_ENABLED", False),
            "presentation_mode": bool(session.get("presentation_mode")),
            "monitoring_alerts": monitoring_alerts,
        }

    @app.errorhandler(404)
    def not_found(_error):
        return render_template("404.html"), 404

    @app.errorhandler(500)
    def internal_server_error(_error):
        app.logger.error(
            "Unhandled request failure",
            exc_info=getattr(_error, "original_exception", None) or _error,
        )
        return render_template("500.html"), 500

    @app.errorhandler(413)
    def request_too_large(_error):
        return render_template("413.html"), 413

    @app.errorhandler(400)
    def bad_request(_error):
        return render_template("errors/400.html"), 400

    @app.errorhandler(401)
    def unauthorized(_error):
        return render_template("errors/401.html"), 401

    @app.errorhandler(403)
    def forbidden(_error):
        return render_template("errors/403.html"), 403

    @app.errorhandler(429)
    def rate_limited(_error):
        from .security.audit import record_event
        record_event("Request rate limited", "Authentication", "Denied")
        from flask import request, jsonify
        if request.blueprint == "edge" and request.endpoint == "edge.telemetry":
            return jsonify({"accepted": False, "error": "rate_limit", "message": "Edge telemetry rate limit exceeded."}), 429
        return render_template("errors/429.html"), 429

    @app.errorhandler(CSRFError)
    def csrf_error(_error):
        from .security.audit import record_event
        record_event("CSRF validation failed", "Security", "Denied")
        return render_template("errors/400.html", message="The form expired or was invalid. Please try again."), 400

    return app
