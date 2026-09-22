from flask import Blueprint
detection = Blueprint("detection", __name__)
from . import routes  # noqa: E402,F401
