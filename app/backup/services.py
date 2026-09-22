"""Consistent SQLite backup creation and integrity verification."""

import json
import os
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path

from flask import current_app

from app.extensions import db
from app.models import BackupSequence, utc_now

from .manifest import read_manifest, sha256_file
from .validators import contained_path, validate_reference


def _source_database() -> Path:
    if db.engine.url.drivername != "sqlite":
        raise RuntimeError("The built-in backup service currently supports SQLite only.")
    database = db.engine.url.database
    if not database or database == ":memory:":
        raise RuntimeError("A file-backed SQLite database is required for backups.")
    return Path(database).resolve()


def _next_reference() -> str:
    year = utc_now().year
    sequence = db.session.get(BackupSequence, year)
    if sequence is None:
        sequence = BackupSequence(year=year, last_number=0)
        db.session.add(sequence)
    sequence.last_number += 1
    db.session.commit()
    return f"BK-{year}-{sequence.last_number:04d}"


def create_backup(created_by: str = "Application service") -> dict:
    source_path = _source_database()
    root = Path(current_app.config["BACKUP_FOLDER"]).resolve()
    root.mkdir(parents=True, exist_ok=True)
    reference = _next_reference()
    database_path = contained_path(root, f"{reference}.sqlite3")
    manifest_path = contained_path(root, f"{reference}.manifest.json")
    descriptor, temporary_name = tempfile.mkstemp(prefix=f".{reference}-", suffix=".tmp", dir=root)
    os.close(descriptor)
    temporary_path = Path(temporary_name)
    try:
        with closing(sqlite3.connect(source_path)) as source, closing(sqlite3.connect(temporary_path)) as destination:
            source.backup(destination)
            result = destination.execute("PRAGMA integrity_check").fetchone()
            if not result or result[0] != "ok":
                raise RuntimeError("SQLite integrity verification failed while creating the backup.")
            destination.commit()
        digest = sha256_file(temporary_path)
        size = temporary_path.stat().st_size
        os.replace(temporary_path, database_path)
        manifest = {
            "backup_reference": reference,
            "created_at": utc_now().isoformat(),
            "database_filename": database_path.name,
            "sha256": digest,
            "size_bytes": size,
            "database_type": "SQLite",
            "source_type": "SQLite online backup API",
            "application_version": current_app.config["APP_VERSION"],
            "created_by": created_by[:120],
            "verification_status": "Created - not independently verified",
        }
        manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        return manifest
    finally:
        if temporary_path.exists():
            temporary_path.unlink()


def verify_backup(reference: str) -> dict:
    value = validate_reference(reference)
    root = Path(current_app.config["BACKUP_FOLDER"]).resolve()
    database_path = contained_path(root, f"{value}.sqlite3")
    manifest_path = contained_path(root, f"{value}.manifest.json")
    if not database_path.exists() or not manifest_path.exists():
        return {"backup_reference": value, "status": "Missing", "message": "Backup file or manifest is missing."}
    try:
        manifest = read_manifest(manifest_path)
    except ValueError as exc:
        return {"backup_reference": value, "status": "Mismatch", "message": str(exc)}
    digest = sha256_file(database_path)
    size = database_path.stat().st_size
    matches = (
        manifest["backup_reference"] == value
        and manifest["database_filename"] == database_path.name
        and manifest["sha256"] == digest
        and manifest["size_bytes"] == size
    )
    if matches:
        try:
            with closing(sqlite3.connect(f"file:{database_path.as_posix()}?mode=ro", uri=True)) as connection:
                integrity = connection.execute("PRAGMA integrity_check").fetchone()
            matches = bool(integrity and integrity[0] == "ok")
        except sqlite3.Error:
            matches = False
    return {
        "backup_reference": value,
        "status": "Verified" if matches else "Mismatch",
        "message": "Hash, size, manifest, and SQLite integrity match." if matches else "Backup verification failed.",
        "sha256": digest,
        "size_bytes": size,
    }
