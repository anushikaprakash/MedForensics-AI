"""Environment-specific configuration for MedForensics AI."""

import os
import secrets
from datetime import timedelta
from pathlib import Path

from sqlalchemy.engine import make_url

from .version import APP_VERSION


PROJECT_ROOT = Path(__file__).resolve().parent.parent
RENDER_EXTERNAL_HOSTNAME = os.environ.get("RENDER_EXTERNAL_HOSTNAME", "").strip()


def _boolean(name: str, default: bool = False) -> bool:
    return os.environ.get(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


def _integer(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, str(default)))
    except ValueError:
        return default


def _csv(name: str) -> list[str] | None:
    values = [value.strip() for value in os.environ.get(name, "").split(",") if value.strip()]
    return values or None


def _text(name: str, default: str) -> str:
    """Return a trimmed environment value, treating blank values as unset."""

    return os.environ.get(name, "").strip() or default


def _database_url() -> str:
    """Normalize managed-Postgres URLs to the installed psycopg v3 driver."""

    value = _text("DATABASE_URL", "sqlite:///medforensics.db")
    if value.startswith("postgres://"):
        return "postgresql+psycopg://" + value[len("postgres://"):]
    if value.startswith("postgresql://"):
        return "postgresql+psycopg://" + value[len("postgresql://"):]
    return value


class BaseConfig:
    """Safe shared defaults. Environment subclasses control deployment behavior."""

    ENVIRONMENT_NAME = "base"
    APP_VERSION = APP_VERSION
    SECRET_KEY = os.environ.get("SECRET_KEY")
    DATABASE_URL = _database_url()
    SQLALCHEMY_DATABASE_URI = DATABASE_URL
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}
    STORAGE_BACKEND = _text("STORAGE_BACKEND", "filesystem").lower()
    STORAGE_ROOT = _text("STORAGE_ROOT", str(PROJECT_ROOT))
    PERSISTENT_STORAGE_REQUIRED = _boolean("PERSISTENT_STORAGE_REQUIRED", False)
    UPLOAD_FOLDER = _text("UPLOAD_FOLDER", str(Path(STORAGE_ROOT) / "uploads"))
    GENERATED_REPORTS_FOLDER = _text(
        "GENERATED_REPORTS_FOLDER", _text("REPORT_FOLDER", str(Path(STORAGE_ROOT) / "generated_reports"))
    )
    REPORT_FOLDER = GENERATED_REPORTS_FOLDER
    BACKUP_FOLDER = _text("BACKUP_FOLDER", str(Path(STORAGE_ROOT) / "backups"))
    PACKAGE_FOLDER = _text("PACKAGE_FOLDER", str(Path(STORAGE_ROOT) / "investigation_packages"))
    FORENSIC_WORKSPACE_ROOT = _text(
        "FORENSIC_WORKSPACE_ROOT", str(Path(STORAGE_ROOT) / "forensic_workspaces")
    )
    FORENSIC_ACQUISITION_ROOT = _text(
        "FORENSIC_ACQUISITION_ROOT", str(Path(STORAGE_ROOT) / "forensic_acquisitions")
    )
    FORENSIC_EXECUTION_MODE = _text("FORENSIC_EXECUTION_MODE", "local").lower()
    MERIDIAN_BASE_URL = _text("MERIDIAN_BASE_URL", "")
    JUICE_SHOP_BASE_URL = _text("JUICE_SHOP_BASE_URL", "http://127.0.0.1:3000")
    MEDFORENSICS_BASE_URL = _text("MEDFORENSICS_BASE_URL", "")
    MERIDIAN_MONITORING_TOKEN = os.environ.get("MERIDIAN_MONITORING_TOKEN", "")
    MONITORING_BATCH_SIZE = _integer("MONITORING_BATCH_SIZE", 25)
    MONITORING_QUEUE_MAX = _integer("MONITORING_QUEUE_MAX", 500)
    MONITORING_RETENTION_HOURS = _integer("MONITORING_RETENTION_HOURS", 72)
    MONITORING_POLL_INTERVAL_SECONDS = _integer("MONITORING_POLL_INTERVAL_SECONDS", 10)
    MONITORING_HTTP_TIMEOUT_SECONDS = _integer("MONITORING_HTTP_TIMEOUT_SECONDS", 5)
    MONITORING_AUTO_CASE_CRITICAL = _boolean("MONITORING_AUTO_CASE_CRITICAL", False)
    MONITORING_EMBEDDED_WORKER = _boolean("MONITORING_EMBEDDED_WORKER", False)
    WORKER_TOKEN_PEPPER = os.environ.get("WORKER_TOKEN_PEPPER", "")
    WORKER_JOB_LEASE_SECONDS = _integer("WORKER_JOB_LEASE_SECONDS", 300)
    WORKER_AUTOPSY_LEASE_SECONDS = _integer("WORKER_AUTOPSY_LEASE_SECONDS", 86400)
    WORKER_MAX_RESULT_BYTES = _integer("WORKER_MAX_RESULT_BYTES", 10 * 1024 * 1024)
    WORKER_MAX_DOWNLOAD_BYTES = _integer("WORKER_MAX_DOWNLOAD_BYTES", 512 * 1024 * 1024)
    AUTOPSY_PATH = _text(
        "AUTOPSY_PATH", r"C:\Program Files\Autopsy-4.23.1\bin\autopsy64.exe"
    )
    AUTOPSY_VERSION = _text("AUTOPSY_VERSION", "4.23.1")
    VOLATILITY_PATH = _text(
        "VOLATILITY_PATH", str(PROJECT_ROOT / ".venv" / "Scripts" / "vol.exe")
    )
    VOLATILITY_SYMBOLS_PATH = _text(
        "VOLATILITY_SYMBOLS_PATH", str(PROJECT_ROOT / "tools" / "forensic_runtime" / "volatility-test-data" / "symbols")
    )
    TSHARK_PATH = _text("TSHARK_PATH", r"C:\Program Files\Wireshark\tshark.exe")
    WIRESHARK_PATH = _text("WIRESHARK_PATH", r"C:\Program Files\Wireshark\Wireshark.exe")
    YARA_PATH = _text(
        "YARA_PATH", str(PROJECT_ROOT / "tools" / "forensic_runtime" / "yara-4.5.5" / "yara64.exe")
    )
    YARA_RULES_PATH = _text(
        "YARA_RULES_PATH", str(PROJECT_ROOT / "app" / "forensic_tools" / "rules" / "managed_benign.yar")
    )
    EXIFTOOL_PATH = _text(
        "EXIFTOOL_PATH", str(PROJECT_ROOT / "tools" / "forensic_runtime" / "exiftool-13.59" / "exiftool-13.59_64" / "exiftool.exe")
    )
    MAX_CONTENT_LENGTH = _integer("MAX_CONTENT_LENGTH", 10 * 1024 * 1024)
    JSON_SORT_KEYS = False
    DEBUG = False
    TESTING = False
    TRUSTED_HOSTS = _csv("TRUSTED_HOSTS") or (
        [RENDER_EXTERNAL_HOSTNAME] if RENDER_EXTERNAL_HOSTNAME else None
    )
    PUBLIC_BASE_URL = os.environ.get("PUBLIC_BASE_URL", "").strip() or (
        f"https://{RENDER_EXTERNAL_HOSTNAME}" if RENDER_EXTERNAL_HOSTNAME else ""
    )

    SESSION_TIMEOUT_MINUTES = _integer("SESSION_TIMEOUT_MINUTES", 30)
    PERMANENT_SESSION_LIFETIME = timedelta(minutes=SESSION_TIMEOUT_MINUTES)
    LOGIN_MAX_ATTEMPTS = _integer("LOGIN_MAX_ATTEMPTS", 5)
    LOGIN_LOCKOUT_MINUTES = _integer("LOGIN_LOCKOUT_MINUTES", 15)
    WTF_CSRF_ENABLED = True
    # Flask-WTF passes this value to itsdangerous as ``max_age`` seconds.
    WTF_CSRF_TIME_LIMIT = 60 * 60
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = False
    REMEMBER_COOKIE_HTTPONLY = True
    REMEMBER_COOKIE_SECURE = False
    REMEMBER_COOKIE_SAMESITE = "Lax"

    RATELIMIT_STORAGE_URI = os.environ.get("RATELIMIT_STORAGE_URI", "memory://")
    RATELIMIT_ENABLED = _boolean("RATELIMIT_ENABLED", True)
    LOGIN_RATE_LIMIT = os.environ.get("LOGIN_RATE_LIMIT", "10 per minute")
    TRUST_PROXY_HEADERS = _boolean("TRUST_PROXY_HEADERS", False)
    HTTPS_ENABLED = _boolean("HTTPS_ENABLED", False)
    ENABLE_HSTS = _boolean("ENABLE_HSTS", False)
    AUDITOR_GLOBAL_ACCESS = _boolean("AUDITOR_GLOBAL_ACCESS", False)
    REVIEWER_CAN_DOWNLOAD_EVIDENCE = _boolean("REVIEWER_CAN_DOWNLOAD_EVIDENCE", True)

    AI_ENABLED = _boolean("AI_ENABLED", False)
    OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY", "")
    OPENAI_MODEL = os.environ.get("OPENAI_MODEL", "")
    OPENAI_TIMEOUT_SECONDS = _integer("OPENAI_TIMEOUT_SECONDS", 45)
    OPENAI_MAX_OUTPUT_TOKENS = _integer("OPENAI_MAX_OUTPUT_TOKENS", 2000)
    AI_MAX_EVENTS = _integer("AI_MAX_EVENTS", 100)
    AI_MAX_FINDINGS = _integer("AI_MAX_FINDINGS", 30)
    AI_MAX_TIMELINE_ENTRIES = _integer("AI_MAX_TIMELINE_ENTRIES", 100)
    AI_MAX_TEXT_LENGTH = _integer("AI_MAX_TEXT_LENGTH", 50000)
    # Independent local MFAI-Core integration flag. It is intentionally off by default.
    MFAI_ENABLED = _boolean("MFAI_ENABLED", False)
    MFAI_MODEL_VERSION = os.environ.get("MFAI_MODEL_VERSION", "v3").strip().lower()
    MFAI_BUNDLE_PATH = os.environ.get(
        "MFAI_BUNDLE_PATH", str(PROJECT_ROOT / "self_ai/release/mfai_core_v3")
    )
    MFAI_INFERENCE_CONFIG_PATH = os.environ.get(
        "MFAI_INFERENCE_CONFIG_PATH", str(PROJECT_ROOT / "self_ai/config/inference_config_v1.json")
    )
    MFAI_INTEGRATION_CONFIG_PATH = os.environ.get(
        "MFAI_INTEGRATION_CONFIG_PATH", str(PROJECT_ROOT / "self_ai/config/integration_config_v1.json")
    )
    MFAI_MAPPING_CONFIG_PATH = os.environ.get(
        "MFAI_MAPPING_CONFIG_PATH",
        str(PROJECT_ROOT / "self_ai/config/deterministic_mfai_mapping_v1.json"),
    )
    MFAI_REPORT_MAX_EVENTS = _integer("MFAI_REPORT_MAX_EVENTS", 10)
    MFAI_MAX_BATCH_EVENTS = _integer("MFAI_MAX_BATCH_EVENTS", 25)
    RESEARCH_ENABLED = False
    RESEARCH_DATA_FOLDER = os.environ.get(
        "RESEARCH_DATA_FOLDER", str(PROJECT_ROOT / "research_data")
    )
    RESEARCH_MAX_EVENTS = _integer("RESEARCH_MAX_EVENTS", 25000)
    DIGITAL_TWIN_ENABLED = False
    EDGE_ENABLED = False
    EDGE_REQUIRE_LOOPBACK = _boolean("EDGE_REQUIRE_LOOPBACK", True)
    EDGE_RATE_LIMIT = os.environ.get("EDGE_RATE_LIMIT", "120 per minute")
    EDGE_MAX_PAYLOAD_BYTES = _integer("EDGE_MAX_PAYLOAD_BYTES", 8 * 1024)
    EDGE_BATCH_SIZE = _integer("EDGE_BATCH_SIZE", 10)
    EDGE_CONNECTED_SECONDS = _integer("EDGE_CONNECTED_SECONDS", 30)
    EDGE_IDLE_SECONDS = _integer("EDGE_IDLE_SECONDS", 120)
    FINAL_DEMO_ENABLED = _boolean("FINAL_DEMO_ENABLED", True)


class DevelopmentConfig(BaseConfig):
    """Local HTTP configuration with a one-process random fallback secret."""

    ENVIRONMENT_NAME = "development"
    SECRET_KEY = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
    DEVELOPMENT_SECRET_FALLBACK = not bool(os.environ.get("SECRET_KEY"))
    DEBUG = _boolean("FLASK_DEBUG", False)
    RESEARCH_ENABLED = _boolean("RESEARCH_ENABLED", True)
    DIGITAL_TWIN_ENABLED = _boolean("DIGITAL_TWIN_ENABLED", True)
    EDGE_ENABLED = _boolean("EDGE_ENABLED", True)


class TestingConfig(BaseConfig):
    """Isolated configuration used only by automated tests."""

    ENVIRONMENT_NAME = "testing"
    TESTING = True
    SECRET_KEY = "isolated-test-secret-not-for-deployment"
    WTF_CSRF_ENABLED = False
    RATELIMIT_ENABLED = False
    SESSION_COOKIE_SECURE = False
    REMEMBER_COOKIE_SECURE = False
    RESEARCH_ENABLED = True
    DIGITAL_TWIN_ENABLED = True
    EDGE_ENABLED = True
    # Preserve historical v1 integration tests unless a test opts into v3.
    MFAI_MODEL_VERSION = "v1"
    MFAI_BUNDLE_PATH = str(PROJECT_ROOT / "self_ai/models/model_v1_explainable_candidate")


class LanConfig(DevelopmentConfig):
    """Trusted-LAN demonstration configuration; HTTP and debugger-off by design."""

    ENVIRONMENT_NAME = "lan"
    DEBUG = False
    DEVELOPMENT_SECRET_FALLBACK = not bool(os.environ.get("SECRET_KEY"))


class ProductionConfig(BaseConfig):
    """Production-like configuration with no secret fallback and no debugger."""

    ENVIRONMENT_NAME = "production"
    SECRET_KEY = os.environ.get("SECRET_KEY")
    DEBUG = False
    PREFERRED_URL_SCHEME = "https"
    SESSION_COOKIE_SECURE = _boolean("HTTPS_ENABLED", False)
    REMEMBER_COOKIE_SECURE = _boolean("HTTPS_ENABLED", False)
    PERSISTENT_STORAGE_REQUIRED = True


# Backward-compatible import for older tests and local tooling.
Config = DevelopmentConfig


def configuration_for_environment():
    name = os.environ.get("APP_ENV", os.environ.get("FLASK_ENV", "development")).lower()
    return {
        "development": DevelopmentConfig,
        "lan": LanConfig,
        "testing": TestingConfig,
        "production": ProductionConfig,
    }.get(name, DevelopmentConfig)


def validate_production_config(config: dict) -> None:
    """Raise a blocking error for an insecure production configuration."""

    if config.get("ENVIRONMENT_NAME") != "production":
        return
    secret = config.get("SECRET_KEY") or ""
    insecure = {"secret", "changeme", "change-me", "replace-with-a-secure-random-value"}
    if len(secret) < 32 or secret.lower() in insecure or len(set(secret)) < 8:
        raise RuntimeError("Production requires a strong SECRET_KEY of at least 32 characters.")
    if config.get("DEBUG"):
        raise RuntimeError("Production cannot run with debug mode enabled.")
    if not config.get("SQLALCHEMY_DATABASE_URI"):
        raise RuntimeError("Production requires a valid DATABASE_URL.")
    try:
        backend = make_url(config["SQLALCHEMY_DATABASE_URI"]).get_backend_name()
    except Exception as exc:
        raise RuntimeError("Production DATABASE_URL is invalid.") from exc
    if backend != "postgresql":
        raise RuntimeError("Production requires a durable PostgreSQL DATABASE_URL; SQLite remains development-only.")
    if not config.get("WTF_CSRF_ENABLED"):
        raise RuntimeError("Production cannot disable CSRF protection.")
    if int(config.get("MAX_CONTENT_LENGTH", 0)) <= 0:
        raise RuntimeError("Production requires a positive MAX_CONTENT_LENGTH.")
    if not config.get("HTTPS_ENABLED"):
        raise RuntimeError("Production requires HTTPS_ENABLED, directly or behind a trusted TLS proxy.")
    if not config.get("TRUST_PROXY_HEADERS"):
        raise RuntimeError("Production requires trusted proxy headers behind the managed HTTPS proxy.")
    if not config.get("TRUSTED_HOSTS"):
        raise RuntimeError("Production requires an explicit TRUSTED_HOSTS allowlist.")
    public_url = str(config.get("PUBLIC_BASE_URL") or "")
    if not public_url.startswith("https://"):
        raise RuntimeError("Production requires an HTTPS PUBLIC_BASE_URL.")
    if not config.get("SESSION_COOKIE_SECURE") or not config.get("SESSION_COOKIE_HTTPONLY"):
        raise RuntimeError("Production requires Secure and HttpOnly session cookies.")
    if config.get("SESSION_COOKIE_SAMESITE") not in {"Lax", "Strict"}:
        raise RuntimeError("Production requires SameSite=Lax or Strict session cookies.")
    if config.get("PREFERRED_URL_SCHEME") != "https":
        raise RuntimeError("Production requires PREFERRED_URL_SCHEME=https.")
    storage = config.get("RATELIMIT_STORAGE_URI", "")
    if not config.get("RATELIMIT_ENABLED") or not storage.startswith(("redis://", "rediss://", "redis+sentinel://", "redis+cluster://")):
        raise RuntimeError("Production requires enabled rate limiting with a shared Redis backend.")
    if config.get("ENABLE_HSTS") and not config.get("HTTPS_ENABLED"):
        raise RuntimeError("HSTS can be enabled only when HTTPS is confirmed.")
    if config.get("SESSION_COOKIE_SECURE") and not config.get("HTTPS_ENABLED"):
        raise RuntimeError("Secure cookies require an HTTPS deployment.")
    if config.get("AI_ENABLED") and not (
        config.get("OPENAI_API_KEY") and config.get("OPENAI_MODEL")
    ):
        raise RuntimeError("AI is enabled but its required configuration is incomplete.")
    if config.get("STORAGE_BACKEND") != "filesystem":
        raise RuntimeError("This release supports the filesystem storage backend only.")
    storage_root = Path(str(config.get("STORAGE_ROOT") or ""))
    if not config.get("PERSISTENT_STORAGE_REQUIRED") or not storage_root.is_absolute():
        raise RuntimeError("Production requires an absolute persistent STORAGE_ROOT.")
    resolved_root = storage_root.resolve()
    for key in ("UPLOAD_FOLDER", "REPORT_FOLDER", "BACKUP_FOLDER", "PACKAGE_FOLDER", "FORENSIC_WORKSPACE_ROOT", "FORENSIC_ACQUISITION_ROOT"):
        directory = Path(str(config.get(key) or ""))
        if not directory.is_absolute() or not directory.resolve().is_relative_to(resolved_root):
            raise RuntimeError(f"Production {key} must be located under the persistent STORAGE_ROOT.")
    execution_mode = config.get("FORENSIC_EXECUTION_MODE")
    if execution_mode not in {"worker", "disabled"}:
        raise RuntimeError("Production forensic execution must use an authorized worker or be disabled.")
    if execution_mode == "worker" and len(str(config.get("WORKER_TOKEN_PEPPER") or "")) < 32:
        raise RuntimeError("Worker mode requires a secret WORKER_TOKEN_PEPPER of at least 32 characters.")
