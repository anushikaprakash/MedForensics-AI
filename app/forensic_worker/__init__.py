"""Authenticated, allowlisted forensic-workstation protocol."""

from flask import Blueprint


forensic_worker = Blueprint("forensic_worker", __name__, url_prefix="/worker/v1")


from . import routes  # noqa: E402,F401
