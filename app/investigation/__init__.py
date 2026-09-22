"""Unified Phase 16 investigation integration surface."""

from flask import Blueprint


investigation = Blueprint("investigation", __name__)


from . import routes  # noqa: E402,F401
