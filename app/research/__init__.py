"""Phase 13 research blueprint."""

from flask import Blueprint

research = Blueprint("research", __name__, url_prefix="/research")

from . import routes  # noqa: E402,F401

