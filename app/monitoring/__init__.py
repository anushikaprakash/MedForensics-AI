"""Continuous synthetic monitoring and incident triage."""

from flask import Blueprint

monitoring = Blueprint("monitoring", __name__, url_prefix="/monitoring")

from . import routes  # noqa: E402,F401
