"""Secure first-run configuration for the two local demonstration services.

The connector credential is intentionally generated at runtime, stored only in
the ignored instance directory, and shared by MedForensics and Meridian.  An
explicit environment configuration always wins.  Production never uses this
development bootstrap.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import secrets
import stat
import time


DEFAULT_MERIDIAN_URL = "http://127.0.0.1:5088"


def _read(path: Path) -> dict:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return {}
    if not isinstance(payload, dict):
        return {}
    token = str(payload.get("monitoring_token") or "")
    base_url = str(payload.get("base_url") or "")
    return payload if len(token) >= 24 and base_url.startswith(("http://", "https://")) else {}


def _create(path: Path) -> dict:
    """Create the ignored secret file once, with an inter-process lock."""
    path.parent.mkdir(parents=True, exist_ok=True)
    lock = path.with_suffix(path.suffix + ".lock")
    for _ in range(100):
        existing = _read(path)
        if existing:
            return existing
        try:
            descriptor = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError:
            time.sleep(0.05)
            continue
        else:
            os.close(descriptor)
            try:
                existing = _read(path)
                if existing:
                    return existing
                payload = {
                    "schema_version": 1,
                    "base_url": DEFAULT_MERIDIAN_URL,
                    "monitoring_token": secrets.token_urlsafe(48),
                }
                temporary = path.with_name(f".{path.name}.{os.getpid()}.tmp")
                temporary.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
                os.chmod(temporary, stat.S_IRUSR | stat.S_IWUSR)
                os.replace(temporary, path)
                os.chmod(path, stat.S_IRUSR | stat.S_IWUSR)
                return payload
            finally:
                lock.unlink(missing_ok=True)
    raise RuntimeError("Local Meridian connector configuration could not be initialized safely.")


def configure_local_connector(config: dict, project_root: Path) -> None:
    """Load a shared local connector credential without weakening production."""
    environment = str(config.get("ENVIRONMENT_NAME") or "development").lower()
    if environment == "production":
        return
    if config.get("TESTING") and not config.get("LOCAL_CONNECTOR_BOOTSTRAP"):
        return
    explicit_token = str(config.get("MERIDIAN_MONITORING_TOKEN") or "").strip()
    explicit_url = str(config.get("MERIDIAN_BASE_URL") or "").strip()
    if len(explicit_token) >= 24:
        config["MERIDIAN_BASE_URL"] = explicit_url or DEFAULT_MERIDIAN_URL
        return
    configured_path = str(config.get("LOCAL_CONNECTOR_CONFIG_PATH") or "").strip()
    path = Path(configured_path) if configured_path else project_root / "instance" / "local_connector.json"
    payload = _create(path)
    config["MERIDIAN_MONITORING_TOKEN"] = payload["monitoring_token"]
    config["MERIDIAN_BASE_URL"] = explicit_url or payload["base_url"]
    config["LOCAL_CONNECTOR_CONFIG_PATH"] = str(path)
