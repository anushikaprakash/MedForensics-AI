"""Synthetic Hospital Digital Twin blueprint."""

from flask import Blueprint


digital_twin = Blueprint("digital_twin", __name__, url_prefix="/digital-twin")

from . import routes  # noqa: E402,F401

