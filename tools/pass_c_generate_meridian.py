"""Generate a real Meridian package in an isolated producer process for Pass C."""

from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path

from app.digital_twin.evidence_generation import generate_evidence_artifacts
from app.digital_twin.normal_behavior import NormalBehaviourConfiguration
from app.digital_twin.package_export import build_evidence_package
from app.digital_twin.scenario_engine import ScenarioConfiguration
from app.digital_twin.scenario_runs import create_scenario_run, execute_scenario_run
from app.digital_twin.services import setup_demo_hospital
from app.extensions import db
from app.models import User
from meridian_app import create_meridian_app


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--scenario", required=True)
    parser.add_argument("--package", required=True)
    parser.add_argument("--evaluation", required=True)
    parser.add_argument("--database", required=True)
    parser.add_argument("--storage", required=True)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    app = create_meridian_app({
        "TESTING": True,
        "SECRET_KEY": "pass-c-isolated-producer",
        "SQLALCHEMY_DATABASE_URI": f"sqlite:///{Path(args.database).resolve().as_posix()}",
        "UPLOAD_FOLDER": str(Path(args.storage).resolve()),
        "WTF_CSRF_ENABLED": False,
    })
    with app.app_context():
        db.create_all()
        actor = db.session.scalar(db.select(User).where(User.username == "pass-c-meridian"))
        if actor is None:
            actor = User(username="pass-c-meridian", display_name="Pass C Meridian Operator",
                         role="Administrator", is_active=True)
            actor.set_password("Pass C isolated producer 42!")
            db.session.add(actor)
            db.session.commit()
        hospital, _ = setup_demo_hospital(actor)
        normal = NormalBehaviourConfiguration(
            args.seed, datetime(2026, 8, 1, 8, 0, tzinfo=timezone.utc),
            timedelta(hours=1), "LOW",
        )
        run = create_scenario_run(hospital, ScenarioConfiguration(args.scenario, normal), actor)
        execute_scenario_run(run, actor)
        artifact_manifest = generate_evidence_artifacts(run, actor)
        package_bytes, package_manifest = build_evidence_package(run, actor)
        truth_digest = run.ground_truth_manifest.integrity_sha256
        Path(args.package).write_bytes(package_bytes)
        Path(args.evaluation).write_text(json.dumps({
            "scenario": args.scenario,
            "seed": args.seed,
            "run_id": run.session_reference,
            "package_id": package_manifest["package_id"],
            "manifest_sha256": package_manifest["manifest_sha256"],
            "artifact_count": len(package_manifest["artifacts"]),
            "artifacts": package_manifest["artifacts"],
            "record_count": artifact_manifest["record_count"],
            "protected_truth_digest": truth_digest,
            "meridian_domain_version": run.domain_version,
            "scenario_registry_version": run.scenario_version,
            "scenario_generator_version": run.generator_version,
        }, sort_keys=True, indent=2), encoding="utf-8")
        db.session.remove()
        db.engine.dispose()


if __name__ == "__main__":
    main()
