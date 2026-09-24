"""Read-only internal checks; configuration is not proof of operational health."""
import importlib.util
import os
from pathlib import Path

from flask import current_app
from sqlalchemy.engine import make_url

from app.extensions import db


def migration_state():
    try:
        from alembic.migration import MigrationContext
        from alembic.script import ScriptDirectory
        scripts = ScriptDirectory(str(Path(__file__).resolve().parents[2] / "migrations"))
        with db.engine.connect() as connection:
            actual = set(MigrationContext.configure(connection).get_current_heads())
        if not actual:
            return "Not checked — no migration revision recorded", False
        return ("Verified current", True) if actual == set(scripts.get_heads()) else ("Degraded — migration mismatch", False)
    except Exception:
        return "Unavailable — migration check failed", False


def model_state():
    if not current_app.config.get("MFAI_ENABLED"):
        return "Not checked — inference disabled", False
    try:
        if str(current_app.config.get("MFAI_MODEL_VERSION", "v3")).strip().lower() == "v3":
            from self_ai.v3.inference import MFAICoreV3
            MFAICoreV3(current_app.config["MFAI_BUNDLE_PATH"])
        else:
            from self_ai.src.explainability.model_bundle import load_verified_bundle
            load_verified_bundle(current_app.config["MFAI_BUNDLE_PATH"])
        return "Verified frozen bundle", True
    except Exception:
        return "Unavailable — bundle verification failed", False


def _database_identity(uri):
    url = make_url(uri)
    if url.get_backend_name() == "sqlite":
        path = Path(url.database or "")
        if not path.is_absolute():
            path = Path(current_app.instance_path) / path
        return ("sqlite", os.path.normcase(str(path.resolve())))
    return (url.get_backend_name(), url.host, url.port, url.database)


def separation_state():
    try:
        root = Path(__file__).resolve().parents[2]
        meridian = os.environ.get("MERIDIAN_DATABASE_URL", "").strip() or f"sqlite:///{(root/'instance'/'meridian.db').as_posix()}"
        main = os.environ.get("DATABASE_URL", "").strip() or "sqlite:///medforensics.db"
        if current_app.config.get("MERIDIAN_STANDALONE"):
            meridian = str(db.engine.url)
        else:
            main = str(db.engine.url)
        separate = _database_identity(main) != _database_identity(meridian)
        return ("Separate configured databases", True) if separate else ("Degraded — shared database override", False)
    except Exception:
        return "Unavailable — database configuration invalid", False


def additional_checks():
    config = current_app.config
    production = config.get("ENVIRONMENT_NAME") == "production"
    secret = config.get("SECRET_KEY") or ""
    strong = len(secret) >= 32 and len(set(secret)) >= 8
    shared = config.get("RATELIMIT_STORAGE_URI", "").startswith(("redis://", "rediss://", "redis+sentinel://", "redis+cluster://"))
    secure = bool(config.get("HTTPS_ENABLED") and config.get("SESSION_COOKIE_SECURE") and config.get("SESSION_COOKIE_HTTPONLY") and not config.get("DEBUG"))
    dependencies = all(importlib.util.find_spec(name) is not None for name in ("flask", "numpy", "reportlab", "sqlalchemy", "waitress"))
    from app.forensic_tools.constants import DISPLAY_NAMES
    from app.forensic_tools.registry import registry
    tool_checks = []
    for tool_id, item in registry().availability().items():
        label = DISPLAY_NAMES[tool_id]
        value = f"{item.version or item.detail} · {item.invocation_type} · verified this request"
        tool_checks.append((f"Forensic tool: {label}", value, item.detected and bool(item.version)))
    return [
        ("Migration revision", *migration_state()),
        ("Secret configuration", "Strong secret configured" if strong else "Development-only or weak secret", strong),
        ("Production HTTPS", "Secure configuration; TLS must be verified at deployment" if secure else "Local HTTP allowed" if not production else "Unavailable — insecure configuration", secure or not production),
        ("Limiter storage", "Shared backend configured; connectivity not checked" if shared else "Local in-memory only", shared or not production),
        ("MFAI bundle", *model_state()),
        ("Meridian separation", *separation_state()),
        ("Runtime dependencies", "Available" if dependencies else "Unavailable", dependencies),
    ] + tool_checks
