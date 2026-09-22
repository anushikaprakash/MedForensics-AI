"""Post-test release and MedForensics integration verification on synthetic inputs."""

from __future__ import annotations

import hashlib
import json
import shutil
import tempfile
from pathlib import Path

import numpy as np

from app import create_app
from app.demo import setup_demo
from app.extensions import db
from app.mfai.services import analyze_event, reset_for_testing
from app.models import Claim, NormalizedEvent, User
from app.reports.services import create_configuration, generate_report, run_dir
from self_ai.src.explainability.model_bundle import load_verified_bundle


ROOT = Path(__file__).resolve().parents[2]
RELEASE = ROOT / "release/mfai_core_v1"
BUNDLE = RELEASE / "verified_inference_bundle"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def snapshot(case) -> dict:
    claims = db.session.scalars(db.select(Claim).where(Claim.case_id == case.id)).all()
    return {
        "evidence": [(x.id, x.sha256_hash, x.integrity_status) for x in case.evidence_items],
        "events": [(x.id, x.description, x.severity) for x in case.normalized_events],
        "findings": [(x.id, x.status, x.confidence) for run in case.detection_runs for x in run.findings],
        "claims": [(x.id, x.status, x.claim_text) for x in claims],
    }


def verify() -> dict:
    declared = json.loads((RELEASE / "artifact_hashes.json").read_text(encoding="utf-8"))["sha256"]
    mismatches = [name for name, digest in declared.items() if sha256(RELEASE / name) != digest]
    if mismatches:
        raise RuntimeError(f"release hash mismatch: {mismatches}")
    bundle = load_verified_bundle(BUNDLE)
    if not all(np.isfinite(p.weights).all() and np.isfinite(p.biases).all() for p in bundle.network.parameters):
        raise RuntimeError("non-finite release parameters")

    with tempfile.TemporaryDirectory(prefix="mfai-final-verification-", ignore_cleanup_errors=True) as folder:
        temp = Path(folder)
        app = create_app({
            "TESTING": True,
            "SECRET_KEY": "phase16-local-verification-only",
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{(temp / 'verification.db').as_posix()}",
            "UPLOAD_FOLDER": str(temp / "uploads"),
            "WTF_CSRF_ENABLED": False,
            "MFAI_ENABLED": True,
            "MFAI_BUNDLE_PATH": str(BUNDLE),
        })
        with app.app_context():
            db.create_all()
            user = User(username="phase16-verifier", display_name="Phase 16 Verifier", role="Administrator", is_active=True)
            user.set_password("Final Local Verification 47! Beacon")
            db.session.add(user)
            db.session.commit()
            case = setup_demo(user, complete=True)["case"]
            before = snapshot(case)
            event = db.session.scalar(db.select(NormalizedEvent).where(
                NormalizedEvent.case_id == case.id,
                NormalizedEvent.event_action == "config_change",
            ))
            reset_for_testing()
            result = analyze_event(event, prediction_time="2026-08-24T14:00:00.000Z")
            if not result or not result["mfai"]["available"] or result["mfai"]["integrity_status"] != "VERIFIED":
                raise RuntimeError("release-backed application inference failed")
            config = create_configuration(case, {
                "report_title": "MFAI-Core v1 Final Synthetic Verification",
                "report_type": "Full Forensic Investigation Report",
                "purpose": "Final release verification on the synthetic Meridian demo",
                "prepared_by": user.display_name,
                "include_mfai_assistance": True,
                "include_ai_assistance": False,
            })
            report = generate_report(case, config)
            report_json = json.loads((run_dir(report) / "report.json").read_text(encoding="utf-8"))
            mfai_section = next(section for section in report_json["sections"] if section["key"] == "mfai_assistance")
            after = snapshot(case)

            corrupt = temp / "corrupt_bundle"
            shutil.copytree(BUNDLE, corrupt)
            with (corrupt / "weights.npz").open("ab") as handle:
                handle.write(b"intentional-phase16-corruption")
            app.config["MFAI_BUNDLE_PATH"] = str(corrupt)
            reset_for_testing()
            unavailable = analyze_event(event, prediction_time="2026-08-24T14:01:00.000Z")
            app.config["MFAI_BUNDLE_PATH"] = str(BUNDLE)
            reset_for_testing()

            output = {
                "verification_version": "1.0.0",
                "release_hash_entries_checked": len(declared),
                "release_hash_mismatches": mismatches,
                "verified_bundle_loaded": True,
                "synthetic_demo": {
                    "hospital": case.hospital_name,
                    "case_reference": case.case_number,
                    "event_reference": result["event_reference"],
                    "mfai_available": result["mfai"]["available"],
                    "integrity_status": result["mfai"]["integrity_status"],
                    "model_version": result["mfai"]["model_version"],
                    "report_generated": bool(report_json),
                    "report_mfai_records": len(mfai_section["data"]),
                },
                "evidence_and_deterministic_state_unchanged": before == after,
                "evidence_hashes_before": [row[1] for row in before["evidence"]],
                "evidence_hashes_after": [row[1] for row in after["evidence"]],
                "deterministic_findings_unchanged": before["findings"] == after["findings"],
                "deterministic_claims_unchanged": before["claims"] == after["claims"],
                "failure_isolation": {
                    "corrupted_bundle_detected": unavailable["mfai"]["available"] is False,
                    "reason_code": unavailable["mfai"]["reason_code"],
                    "deterministic_output_remained_available": unavailable["deterministic"]["available"],
                    "no_fabricated_mfai_prediction": unavailable["mfai"].get("prediction") is None,
                },
                "synthetic_inference_safety": {
                    "investigator_assistance_only": True,
                    "forensic_proof": False,
                    "legal_conclusion": False,
                    "clinical_diagnosis": False,
                },
            }
            db.session.remove()
            db.drop_all()
            db.engine.dispose()
    (RELEASE / "release_verification.json").write_text(
        json.dumps(output, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return output


if __name__ == "__main__":
    result = verify()
    print(json.dumps({
        "release_hash_entries_checked": result["release_hash_entries_checked"],
        "synthetic_demo": result["synthetic_demo"],
        "failure_isolation": result["failure_isolation"],
    }, sort_keys=True))
