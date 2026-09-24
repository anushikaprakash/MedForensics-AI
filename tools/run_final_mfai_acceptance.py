"""Persist seven UI-visible post-lock MFAI v3 acceptance predictions.

This uses the existing evidence, parser and inference services. It never reads the
locked-test partition, changes model files, or trains a model.
"""
from io import BytesIO
import json
from pathlib import Path
import sys

from werkzeug.datastructures import FileStorage
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
load_dotenv(ROOT / ".env")

from app import create_app
from app.cases.services import create_case
from app.evidence.services import store_evidence_file
from app.extensions import db
from app.mfai.services import analyze_event
from app.models import Case, CaseAssignment, NormalizedEvent, User
from app.services.parsing_service import parse_evidence
from self_ai.v3.acceptance import SCENARIOS


TITLE = "Final MFAI v3 UI acceptance (synthetic)"
FILENAME = "mfai-v3-ui-acceptance-v2.json"
SELECTED = {
    "normal-routine-shift": "NORMAL",
    "multistage-auth": "AUTHENTICATION_ANOMALY",
    "network-anomaly": "NETWORK_ANOMALY",
    "ehr-anomaly": "SUSPICIOUS_EHR_ACCESS",
    "ransomware-file-activity": "FILE_RANSOMWARE_ACTIVITY",
    "device-configuration-anomaly": "MEDICAL_DEVICE_CONFIGURATION_ACTIVITY",
    "availability-incident": "SYSTEM_AVAILABILITY_INCIDENT",
}


def main():
    app = create_app()
    with app.app_context():
        admin = db.session.scalar(db.select(User).where(User.role == "Administrator", User.is_active.is_(True)).order_by(User.id))
        if admin is None:
            raise SystemExit("An active Administrator is required.")
        case = db.session.scalar(db.select(Case).where(Case.title == TITLE))
        if case is None:
            case = create_case(
                title=TITLE, hospital_name="Meridian Care Hospital (Synthetic)",
                incident_type="Other", description="Post-lock UI acceptance using declared synthetic probes; no training or locked-test access.",
                status="Under Investigation", priority="Medium", investigator_name=admin.display_name,
                is_research_case=True, origin="Manual",
            )
            db.session.flush()
            db.session.add(CaseAssignment(case_id=case.id, user_id=admin.id, access_level="Owner", assigned_by_id=admin.id))
            db.session.commit()

        evidence = next((row for row in case.evidence_items if row.original_filename == FILENAME), None)
        if evidence is None:
            events = []
            for scenario, _expected, rows in SCENARIOS:
                if scenario not in SELECTED:
                    continue
                for source in rows:
                    observable = dict(source["observable"])
                    observable["timestamp"] = observable.pop("event_timestamp")
                    if observable.get("actor") and not observable.get("username"):
                        observable["username"] = observable["actor"]
                    observable["description"] = f"[{scenario}] {observable.get('description', '')}"
                    observable["synthetic"] = True
                    events.append(observable)
            content = json.dumps({"provider": "MFAI post-lock acceptance", "synthetic": True, "events": events}, sort_keys=True).encode("utf-8")
            evidence = store_evidence_file(
                case.id,
                FileStorage(stream=BytesIO(content), filename=FILENAME, content_type="application/json"),
                {"original_filename": FILENAME, "file_extension": ".json", "mime_type": "application/json", "file_size": len(content)},
                {"evidence_type": "Hospital Server Log", "source_system": "Declared post-lock acceptance probes", "description": "Synthetic observable events for seven-class UI acceptance.", "uploaded_by": admin.username, "notes": "No locked-test rows; no training; no model changes."},
            )
            parse_evidence(evidence, admin)
        case_events = db.session.scalars(db.select(NormalizedEvent).where(NormalizedEvent.evidence_id == evidence.id).order_by(NormalizedEvent.event_timestamp, NormalizedEvent.id)).all()
        results = []
        for scenario, expected in SELECTED.items():
            candidates = [row for row in case_events if f"[{scenario}]" in (row.description or "")]
            if not candidates:
                raise RuntimeError(f"Parsed event missing for {scenario}.")
            view = analyze_event(candidates[-1])
            mfai = view["mfai"]
            results.append({
                "scenario": scenario, "expected_research_behavior": expected,
                "run_id": mfai["run_id"], "run_reference": mfai["prediction_id"],
                "event_id": candidates[-1].id, "event_number": candidates[-1].event_number,
                "prediction": mfai["class_name"], "confidence": mfai["softmax_score"],
                "confidence_flag": mfai["score_label"], "score_count": len(mfai["class_scores"]),
                "model_version": mfai["model_version"], "model_hash": mfai["model_weight_hash"],
                "source_evidence": evidence.evidence_number, "review_state": mfai["review_state"],
                "expected_match": mfai["class_name"] == expected,
            })
        payload = {"case_id": case.id, "case_number": case.case_number, "evidence": evidence.evidence_number,
                   "all_seven_classes_present": {row["prediction"] for row in results} == set(SELECTED.values()),
                   "results": results, "locked_test_accessed": False, "trained": False}
        target = ROOT / "outputs" / "final-acceptance" / "mfai-ui.json"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(json.dumps(payload, sort_keys=True))
        if not payload["all_seven_classes_present"]:
            raise SystemExit("The seven-class UI acceptance set did not produce every class; no model change was made.")


if __name__ == "__main__":
    main()
