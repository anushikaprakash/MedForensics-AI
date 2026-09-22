"""Private storage boundary for local folders or one durable mounted volume."""

import os
from pathlib import Path

from flask import current_app


DURABLE_DIRECTORY_KEYS = (
    "UPLOAD_FOLDER", "REPORT_FOLDER", "BACKUP_FOLDER", "PACKAGE_FOLDER", "FORENSIC_WORKSPACE_ROOT"
)


class FilesystemStorage:
    """Resolve configured private paths without exposing them as public objects."""

    def __init__(self, app):
        self.root = Path(app.config["STORAGE_ROOT"]).resolve()
        self.directories = {key: Path(app.config[key]).resolve() for key in DURABLE_DIRECTORY_KEYS}

    def initialize(self) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        for directory in self.directories.values():
            directory.mkdir(parents=True, exist_ok=True)

    def ready(self) -> bool:
        return all(
            directory.is_dir() and os.access(directory, os.R_OK | os.W_OK)
            for directory in self.directories.values()
        )

    def directory(self, key: str) -> Path:
        return self.directories[key]


def configure_storage(app) -> FilesystemStorage:
    if app.config.get("STORAGE_BACKEND") != "filesystem":
        raise RuntimeError("Unsupported private storage backend.")
    storage = FilesystemStorage(app)
    storage.initialize()
    app.extensions["private_storage"] = storage
    return storage


def private_storage() -> FilesystemStorage:
    return current_app.extensions["private_storage"]
