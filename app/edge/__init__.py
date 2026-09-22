"""Optional local synthetic IoMT edge-device gateway."""

from flask import Blueprint


edge = Blueprint("edge", __name__, url_prefix="/edge")

from . import routes  # noqa: E402,F401
