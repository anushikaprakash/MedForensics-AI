"""Security policy, audit, and operational status features."""

from flask import Blueprint


security = Blueprint("security", __name__)


from . import routes  # noqa: E402,F401
