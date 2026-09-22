"""Backup reference and path validation."""

import re
from pathlib import Path


BACKUP_REFERENCE = re.compile(r"^BK-\d{4}-\d{4}$")


def validate_reference(reference: str) -> str:
    value = (reference or "").strip().upper()
    if not BACKUP_REFERENCE.fullmatch(value):
        raise ValueError("Backup reference must use BK-YYYY-NNNN format.")
    return value


def contained_path(root: str | Path, filename: str) -> Path:
    base = Path(root).resolve()
    target = (base / filename).resolve()
    if target.parent != base:
        raise ValueError("Backup path is outside the configured backup directory.")
    return target
