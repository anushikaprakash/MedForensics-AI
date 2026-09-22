"""Public health and authenticated product routes."""

from flask import Blueprint, current_app, jsonify, render_template
from flask_login import current_user

from .extensions import db
from .storage import private_storage

from .investigation.workflow import command_center


main = Blueprint("main", __name__)


@main.get("/")
def index():
    """Render the authorization-scoped Investigation Command Center."""
    return render_template("index.html", dashboard=command_center(current_user))


@main.get("/about")
def about():
    """Describe the implemented product and its responsible-use boundary."""
    return render_template("about.html")


@main.get("/health")
def health():
    """Check database and storage without disclosing topology or credentials."""
    healthy = True
    try:
        db.session.execute(db.text("SELECT 1"))
    except Exception:
        healthy = False
        db.session.rollback()
    if not private_storage().ready():
        healthy = False
    payload = {
        "status": "ok" if healthy else "unavailable",
        "application": "MedForensics AI",
        "version": current_app.config["APP_VERSION"],
    }
    return jsonify(payload), 200 if healthy else 503
