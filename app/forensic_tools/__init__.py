"""Case-scoped external forensic tool coordination."""

from flask import Blueprint


forensic_tools = Blueprint("forensic_tools", __name__)


from . import routes  # noqa: E402,F401
