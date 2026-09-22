"""Minimal production-safe stdout logging configuration."""

from __future__ import annotations

import logging
import os
import sys


class OperationalFormatter(logging.Formatter):
    """Emit useful operational context without request bodies or credentials."""

    def format(self, record: logging.LogRecord) -> str:
        message = super().format(record)
        return message.replace("\r", "\\r").replace("\n", "\\n")


def configure_logging(app) -> None:
    if app.config.get("ENVIRONMENT_NAME") != "production":
        return
    level_name = os.environ.get("LOG_LEVEL", "INFO").upper()
    level = getattr(logging, level_name, logging.INFO)
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(OperationalFormatter(
        "%(asctime)sZ level=%(levelname)s logger=%(name)s message=%(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S",
    ))
    app.logger.handlers.clear()
    app.logger.addHandler(handler)
    app.logger.setLevel(level)
    app.logger.propagate = False
