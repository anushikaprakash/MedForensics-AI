"""Machine-readable final-demo integrity and readiness checks."""

from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path
import sys
from urllib.request import urlopen
from uuid import uuid4

from dotenv import load_dotenv


ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

EXPECTED_MODEL_HASH = "efd44b2beef7f0cb525a33f3d4e556d136e9fdccc03aec79ce5c3e8038a88b62"
EXPECTED_CORRELATION_HASH = "8a55a7a8214ae42f3dacac89a8a5208d631c665ea02ffc21b30122ced0d535d9"


def _http_ok(url: str) -> bool:
    try:
        with urlopen(url, timeout=5) as response:  # noqa: S310 - fixed loopback URLs from caller
            return 200 <= response.status < 400
    except Exception:
        return False


def run_checks(*, include_services: bool = True) -> dict:
    from app import create_app
    from app.extensions import db
    from app.forensic_tools.registry import registry
    from app.services.connectors import JuiceShopConnector
    from self_ai.final_mfai.inference import FinalMFAIInferenceEngine

    bundle = ROOT / "self_ai" / "final_mfai" / "release_candidate"
    engine = FinalMFAIInferenceEngine(bundle)
    correlation_hash = sha256((bundle / "correlation_logic.json").read_bytes()).hexdigest()
    app = create_app()
    checks: dict[str, dict] = {
        "MFAI model present": {"passed": bundle.is_dir()},
        "MFAI model hash": {"passed": engine.model_hash == EXPECTED_MODEL_HASH, "value": engine.model_hash},
        "Correlation logic hash": {"passed": correlation_hash == EXPECTED_CORRELATION_HASH, "value": correlation_hash},
    }
    with app.app_context():
        try:
            db.session.execute(db.text("SELECT 1")).scalar_one()
            database_ok = True
        except Exception as error:
            database_ok = False
            checks["Database accessible"] = {"passed": False, "detail": type(error).__name__}
        else:
            checks["Database accessible"] = {"passed": True}
        availability = registry().availability()
        labels = {
            "autopsy": "Autopsy detection", "volatility3": "Volatility detection",
            "tshark": "TShark detection", "wireshark": "Wireshark detection",
            "yara": "YARA detection", "exiftool": "ExifTool detection",
        }
        for tool_id, label in labels.items():
            item = availability[tool_id]
            checks[label] = {
                "passed": bool(item.detected and item.version),
                "value": item.version or item.detail,
            }
        report_root = Path(app.config["REPORT_FOLDER"]).resolve()
        try:
            report_root.mkdir(parents=True, exist_ok=True)
            probe = report_root / f".final-demo-write-{uuid4().hex}.tmp"
            probe.write_bytes(b"medforensics-final-demo-write-check")
            writable = probe.read_bytes() == b"medforensics-final-demo-write-check"
            probe.unlink(missing_ok=True)
        except OSError:
            writable = False
        checks["Report directory writable"] = {"passed": writable, "value": str(report_root)}
        if database_ok:
            db.session.remove()
    if include_services:
        checks["Juice Shop reachable"] = {"passed": _http_ok("http://127.0.0.1:3000/")}
        checks["MedForensics reachable"] = {"passed": _http_ok("http://127.0.0.1:5077/health")}
        source_health = JuiceShopConnector().health_check()
        checks["Juice Shop connector health"] = {
            "passed": source_health["status"] == "CONNECTED",
            "value": source_health["status"],
        }
    return {
        "ready": all(item["passed"] for item in checks.values()),
        "checks": checks,
        "model_hash": engine.model_hash,
        "correlation_hash": correlation_hash,
    }


if __name__ == "__main__":
    result = run_checks(include_services="--without-services" not in sys.argv)
    print(json.dumps(result, indent=2, sort_keys=True))
    raise SystemExit(0 if result["ready"] else 1)
