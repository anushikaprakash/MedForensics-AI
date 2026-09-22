from flask import Blueprint

timeline = Blueprint("timeline", __name__)

from . import routes  # noqa: E402,F401
