"""Backup manifest hashing and verification."""

import hashlib
import json
from pathlib import Path


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_manifest(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ValueError("The backup manifest is missing or invalid.") from exc
    # Core fields remain compatible with backups created during the Phase 11
    # migration window; current manifests add database/app/actor/status metadata.
    required = {"backup_reference", "created_at", "database_filename", "sha256", "size_bytes"}
    if not required.issubset(data):
        raise ValueError("The backup manifest is incomplete.")
    return data
