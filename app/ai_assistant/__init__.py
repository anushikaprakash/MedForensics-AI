from flask import Blueprint
ai_assistant=Blueprint("ai_assistant",__name__)
from . import routes  # noqa
