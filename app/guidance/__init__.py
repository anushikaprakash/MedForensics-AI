"""Discoverable help and read-only feature verification."""
from flask import Blueprint

guidance = Blueprint('guidance', __name__)
from . import routes  # noqa: E402,F401
