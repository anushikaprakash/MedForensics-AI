"""Run and seal the source-bound final MedForensics research-build audit."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.guidance.verification import source_fingerprint

OUT = ROOT / "outputs" / "final-acceptance"


def now():
    return datetime.now(timezone.utc).isoformat()


def save(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2) + "\n", encoding="utf-8")


def run_tests():
    OUT.mkdir(parents=True, exist_ok=True)
    save(OUT / "test-start.json", {"started_at": now(), "source_sha256": source_fingerprint()})
    return subprocess.call(
        [sys.executable, "-B", "-m", "pytest", "tests", "self_ai/tests", "-q",
         "-p", "no:cacheprovider", "--junitxml=outputs/final-acceptance/full-suite.xml"],
        cwd=ROOT,
    )


def seal():
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
    from app import create_app
    from app.guidance.registry import FEATURES
    from app.mfai.history import training_history

    start = json.loads((OUT / "test-start.json").read_text(encoding="utf-8"))
    browser = json.loads((OUT / "browser-results.json").read_text(encoding="utf-8"))
    document = ET.parse(OUT / "full-suite.xml").getroot()
    suites = list(document.iter("testsuite"))
    counts = {key: sum(int(float(s.get(key, "0"))) for s in suites) for key in ("tests", "failures", "errors", "skipped")}
    if counts["tests"] < 2000 or counts["failures"] or counts["errors"]:
        raise SystemExit("Refusing seal: the full regression is incomplete or failed.")
    if start["source_sha256"] != source_fingerprint():
        raise SystemExit("Refusing seal: source changed after the full regression started.")
    if not browser.get("passed") or not browser.get("results") or not browser.get("linkChecks"):
        raise SystemExit("Refusing seal: the live browser audit did not pass.")
    if not browser.get("incidentCaseWorkflow", {}).get("created"):
        raise SystemExit("Refusing seal: incident-to-case browser acceptance is absent or failed.")
    review_states = {row.get("reviewed") for row in browser.get("mfaiChecks", []) if row.get("reviewed")}
    required_reviews = {"SUPPORTED", "NOT_SUPPORTED", "INCONCLUSIVE"}
    if len(browser.get("mfaiChecks", [])) != 7 or not required_reviews.issubset(review_states):
        raise SystemExit("Refusing seal: seven-class MFAI UI acceptance and all review states are required.")
    checked = datetime.fromisoformat(browser["verified_at"].replace("Z", "+00:00"))
    started = datetime.fromisoformat(start["started_at"])
    if checked < started:
        raise SystemExit("Refusing seal: browser evidence predates the tested source.")

    app = create_app()
    with app.app_context():
        history = training_history()
        if not history["verified"]:
            raise SystemExit("Refusing seal: frozen MFAI v3 lineage verification failed.")
        receipt = {
            "passed": True,
            "verified_at": now(),
            "source_sha256": source_fingerprint(),
            "features": [row[0] for row in FEATURES if row[1]],
            "suite": counts,
            "browser_visits": len(browser["results"]),
            "browser_links": len(browser["linkChecks"]),
            "browser_skipped": browser["skipped"],
            "monitoring_visible": browser.get("liveVisible") and browser.get("incidentsVisible"),
            "mfai_ui_classes": len(browser.get("mfaiChecks", [])),
            "mfai_ui_reviews": [row.get("reviewed") for row in browser.get("mfaiChecks", []) if row.get("reviewed")],
            "training_lineage_checks": len(history["checks"]),
            "model_sha256": history["hash"],
            "scope": "Local research application, continuous synthetic monitoring, full regression, and authenticated browser audit. Not real-hospital validation or autonomous clinical decision-making.",
        }
        save(ROOT / "docs" / "final_acceptance_receipt.json", receipt)
        passed = counts["tests"] - counts["failures"] - counts["errors"] - counts["skipped"]
        lines = [
            "# Final verification receipt", "",
            f"Verified at: `{receipt['verified_at']}`", "",
            f"Source SHA-256 fingerprint: `{receipt['source_sha256']}`", "",
            "## Full regression", "",
            f"- Collected: {counts['tests']}",
            f"- Passed: {passed}",
            f"- Failed: {counts['failures']}",
            f"- Errors: {counts['errors']}",
            f"- Skipped: {counts['skipped']}", "",
            "## Authenticated browser acceptance", "",
            f"- Rendered visits: {receipt['browser_visits']}",
            f"- Checked in-app links: {receipt['browser_links']}",
            f"- Live Monitoring and Incident Inbox visible: {'Yes' if receipt['monitoring_visible'] else 'No'}",
            f"- Incident-to-case browser action: {'Passed' if browser.get('incidentCaseWorkflow', {}).get('created') else 'Not part of this browser run'}", "",
            "## Frozen MFAI-Core v3", "",
            f"- Lineage checks: {receipt['training_lineage_checks']}",
            f"- Model SHA-256: `{receipt['model_sha256']}`", "",
            f"- UI-visible class results: {receipt['mfai_ui_classes']} of 7",
            f"- UI human-review states exercised: {', '.join(receipt['mfai_ui_reviews']) or 'None'}", "",
            "This receipt covers the local synthetic research application. It does not claim real-hospital validation, regulatory approval, autonomous clinical decision-making, or a public deployment unless a separately recorded HTTPS acceptance proves those external systems.", "",
            "The receipt is valid only while the source fingerprint above matches the current application, test, and tool source.",
        ]
        (ROOT / "docs" / "FINAL_VERIFICATION_RECEIPT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("test", "seal"))
    args = parser.parse_args()
    if args.action == "test":
        sys.exit(run_tests())
    seal()
