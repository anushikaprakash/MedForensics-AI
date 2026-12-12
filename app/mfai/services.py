"""Minimal production-style application wiring for the Phase 14 adapter."""

from __future__ import annotations

from datetime import timedelta, timezone
import hashlib
import json
import time

from flask import current_app, has_request_context
from flask_login import current_user

from app.extensions import db
from app.models import Claim, FindingEventLink, MFAIAnalysisRun, NormalizedEvent, TimelineEntry, utc_now
from app.security.audit import record_event
from self_ai.integration.orchestrator import DualEngineOrchestrator

from .presentation import DISCLAIMER, present


EXTENSION_KEY = "mfai_phase15_orchestrator"
V3_EXTENSION_KEY = "mfai_core_v3_engine"


def is_enabled() -> bool:
    return current_app.config.get("MFAI_ENABLED") is True


def _model_version() -> str:
    return str(current_app.config.get("MFAI_MODEL_VERSION", "v3")).strip().lower()


def _v3_engine():
    from self_ai.v3.inference import MFAICoreV3
    signature = (current_app.config.get("MFAI_BUNDLE_PATH"), "v3")
    cached = current_app.extensions.get(V3_EXTENSION_KEY)
    if cached and cached[0] == signature:
        return cached[1]
    engine = MFAICoreV3(signature[0])
    current_app.extensions[V3_EXTENSION_KEY] = (signature, engine)
    return engine


def _audit_sink(item: dict) -> None:
    action_map = {
        "MFAI_INTEGRATION_REQUESTED": "MFAI analysis requested",
        "MFAI_INTEGRATION_COMPLETED": "MFAI analysis completed",
        "MFAI_INTEGRATION_FAILED": "MFAI analysis failed",
    }
    action = action_map.get(item.get("action"))
    if action is None:
        return
    case_ref = item.get("case_reference") or ""
    case_id = int(case_ref.split(":")[-1]) if case_ref.startswith("case-id:") else None
    details = {
        key: item.get(key)
        for key in ("outcome", "reason_code", "model_version", "model_weight_hash", "prediction_id")
        if item.get(key) is not None
    }
    record_event(
        action,
        "MFAI Analysis",
        "Requested" if item.get("outcome") == "requested" else "Success" if item.get("outcome") == "success" else "Failed",
        case_id=case_id,
        target_type="Normalized Event",
        target_reference=item.get("event_reference"),
        details=details,
    )


def _signature() -> tuple:
    keys = (
        "MFAI_ENABLED",
        "MFAI_BUNDLE_PATH",
        "MFAI_INFERENCE_CONFIG_PATH",
        "MFAI_INTEGRATION_CONFIG_PATH",
        "MFAI_MAPPING_CONFIG_PATH",
    )
    return tuple(current_app.config.get(key) for key in keys)


def _orchestrator() -> DualEngineOrchestrator:
    signature = _signature()
    cached = current_app.extensions.get(EXTENSION_KEY)
    if cached and cached[0] == signature:
        return cached[1]
    engine = DualEngineOrchestrator(
        enabled=signature[0],
        bundle_path=signature[1],
        inference_config_path=signature[2],
        integration_config_path=signature[3],
        mapping_config_path=signature[4],
        audit_sink=_audit_sink,
    )
    current_app.extensions[EXTENSION_KEY] = (signature, engine)
    return engine


def reset_for_testing() -> None:
    cached = current_app.extensions.pop(EXTENSION_KEY, None)
    if cached:
        cached[1].engine_cache.reset_for_testing()
    current_app.extensions.pop(V3_EXTENSION_KEY, None)


def _timestamp(value) -> str:
    if value.tzinfo is None or value.utcoffset() is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _v3_observable(event: NormalizedEvent) -> dict:
    return {
        "event_timestamp": _timestamp(event.event_timestamp), "source_system": event.source_system,
        "event_category": event.event_category, "event_action": event.event_action,
        "actor": event.actor, "username": event.username, "ip_address": event.ip_address,
        "device_id": event.device_id, "hostname": event.hostname, "severity": event.severity,
        "description": event.description,
    }


def _v3_context(event: NormalizedEvent) -> tuple[dict, str, int]:
    """Build causal same-case context ending at the requested event."""
    from self_ai.src.data_generation.features import extract_features
    from self_ai.v3.feature_contract import build_feature_records
    if event.event_timestamp is None:
        raise ValueError("MFAI-Core v3 requires a resolved event timestamp")
    lower = event.event_timestamp - timedelta(minutes=30)
    events = db.session.scalars(
        db.select(NormalizedEvent).where(
            NormalizedEvent.case_id == event.case_id,
            NormalizedEvent.event_timestamp >= lower,
            NormalizedEvent.event_timestamp <= event.event_timestamp,
        ).order_by(NormalizedEvent.event_timestamp, NormalizedEvent.id)
    ).all()
    if event not in events:
        events.append(event); events.sort(key=lambda item: (item.event_timestamp, item.id))
    history = []; rows = []
    for item in events:
        observable = _v3_observable(item)
        source = {"timestamp": observable["event_timestamp"], "source_system": item.source_system, "observable": observable}
        rows.append({"sample_id": item.event_number, "observable": observable, "features": extract_features(source, history)})
        history.append(source)
    records = build_feature_records(rows, [f"case:{event.case_id}"] * len(rows))
    target = next(record for record in records if record["sample_id"] == event.event_number)
    canonical = json.dumps([{"sample_id": row["sample_id"], "observable": row["observable"]} for row in rows], sort_keys=True, separators=(",", ":"))
    return target, hashlib.sha256(canonical.encode()).hexdigest(), len(rows)


def _next_v3_reference() -> str:
    year = utc_now().year
    number = db.session.execute(db.text(
        "INSERT INTO mfai_analysis_run_sequences(year,last_number) VALUES(:year,1) "
        "ON CONFLICT(year) DO UPDATE SET last_number=last_number+1 RETURNING last_number"
    ), {"year": year}).scalar_one()
    return f"MFAI-{year}-{number:06d}"


def _v3_view(run: MFAIAnalysisRun, *, duplicate: bool = False) -> dict:
    scores = json.loads(run.class_scores_json); explanation = json.loads(run.explanation_json)
    return {
        "id": run.id,
        "run": run.run_reference,
        "mfai": {
            "enabled": True, "available": run.status == "Completed", "reason_code": None,
            "class_name": run.predicted_class, "softmax_score": run.calibrated_confidence,
            "score_label": run.confidence_flag, "class_scores": scores,
            "supporting_reasons": [f"{item['feature']} (sensitivity {item['score_delta']:+.4f})" for item in explanation.get("supporting", [])],
            "opposing_reasons": [f"{item['feature']} (sensitivity {item['score_delta']:+.4f})" for item in explanation.get("opposing", [])],
            "explanation_available": True, "model_version": run.model_version,
            "model_weight_hash": run.model_hash, "prediction_id": run.run_reference,
            "prediction_timestamp": run.completed_at.isoformat() if run.completed_at else 'Not completed', "integrity_status": "VERIFIED" if run.status == 'Completed' else 'UNVERIFIED',
            "run_id": run.id, "review_state": run.review_state, "review_note": run.review_note,
            "context_event_count": run.context_event_count, "duplicate_reused": duplicate,
            "context_cutoff": run.context_cutoff, "context_snapshot_hash": run.context_snapshot_hash,
            "reanalysis_number": run.reanalysis_number,
        },
        "comparison": {"state": "SEPARATE_RESULTS", "review_recommended": True, "interpretation": "MFAI-Core is independent investigator-support output and does not replace deterministic findings or external-tool results."},
        "disclaimer": DISCLAIMER,
    }


def v3_input_features(run: MFAIAnalysisRun) -> dict:
    """Rebuild and disclose the 41 runtime inputs only when lineage still matches.

    This is a read-only explanation helper.  It does not invoke inference and it
    refuses to present current features as historical inputs if the saved case
    context fingerprint or count no longer matches the persisted run.
    """
    if run.status != "Completed" or run.model_version != "3.0.0":
        return {"verified": False, "count": 0, "expected": 41, "features": []}
    try:
        record, snapshot_hash, context_count = _v3_context(run.normalized_event)
    except (KeyError, StopIteration, TypeError, ValueError):
        return {"verified": False, "count": 0, "expected": 41, "features": []}
    features = record.get("features", {})
    verified = (
        snapshot_hash == run.context_snapshot_hash
        and context_count == run.context_event_count
        and len(features) == 41
    )
    if not verified:
        return {"verified": False, "count": 0, "expected": 41, "features": []}
    return {
        "verified": True,
        "count": len(features),
        "expected": 41,
        "features": [{"name": name, "value": value} for name, value in features.items()],
    }


def _analyze_v3(event: NormalizedEvent, *, force_reanalysis: bool = False) -> dict:
    engine = _v3_engine(); feature_record, snapshot_hash, context_count = _v3_context(event)
    manifest = json.loads((engine.root / "MODEL_BUNDLE_MANIFEST.json").read_text(encoding="utf-8"))
    existing = db.session.scalar(db.select(MFAIAnalysisRun).where(
        MFAIAnalysisRun.normalized_event_id == event.id,
        MFAIAnalysisRun.model_hash == engine.model_hash,
        MFAIAnalysisRun.context_snapshot_hash == snapshot_hash,
        MFAIAnalysisRun.status == "Completed",
    ).order_by(MFAIAnalysisRun.reanalysis_number.desc()))
    if existing is not None and not force_reanalysis:
        return _v3_view(existing, duplicate=True)
    output = engine.predict_feature_records([feature_record])[0]
    actor = current_user._get_current_object() if has_request_context() and current_user.is_authenticated else None
    revision = (existing.reanalysis_number + 1) if existing is not None else 0
    run = MFAIAnalysisRun(
        run_reference=_next_v3_reference(), case_id=event.case_id, normalized_event_id=event.id,
        evidence_id=event.evidence_id, supersedes_run_id=existing.id if existing else None,
        reanalysis_number=revision, model_version="3.0.0", model_hash=engine.model_hash,
        feature_contract_hash=manifest["files"]["feature_contract_v3.json"],
        preprocessing_hash=manifest["files"]["preprocessing_v3.json"],
        calibration_hash=manifest["files"]["calibration_v3.json"],
        context_cutoff=event.event_timestamp, context_snapshot_hash=snapshot_hash,
        context_event_count=context_count, predicted_class=output["predicted_class"],
        class_scores_json=json.dumps(output["class_scores"], sort_keys=True),
        calibrated_confidence=output["calibrated_confidence"], confidence_flag=output["confidence_flag"],
        explanation_json=json.dumps(output["explanation"], sort_keys=True), status="Completed",
        operator_user_id=getattr(actor, "id", None), operator_snapshot=getattr(actor, "username", None) or "System",
        completed_at=utc_now(),
    )
    db.session.add(run); db.session.commit()
    record_event("MFAI v3 analysis completed", "MFAI Analysis", "Success", case_id=event.case_id,
                 target_type="MFAI Analysis Run", target_id=run.id, target_reference=run.run_reference,
                 details={"event": event.event_number, "model_version": "3.0.0", "model_hash": engine.model_hash,
                          "prediction": run.predicted_class, "confidence_flag": run.confidence_flag,
                          "reanalysis_number": run.reanalysis_number})
    return _v3_view(run)


def _related(event: NormalizedEvent):
    findings = db.session.scalars(
        db.select(FindingEventLink)
        .where(FindingEventLink.normalized_event_id == event.id)
    ).all()
    # Only findings from the current deterministic run are authoritative for comparison.
    current_findings = [link.finding for link in findings if link.finding.detection_run.is_current]
    timeline = [entry for entry in event.timeline_entries if entry.timeline_run.is_current]
    claims = db.session.scalars(db.select(Claim).where(Claim.case_id == event.case_id)).all()
    return current_findings, timeline, claims


def analyze_event(event: NormalizedEvent, *, prediction_time: str | None = None, include_scores: bool = False, force_reanalysis: bool = False) -> dict | None:
    if not is_enabled():
        return None
    if _model_version() == "v3":
        return _analyze_v3(event, force_reanalysis=force_reanalysis)
    findings, timeline, claims = _related(event)
    result = _orchestrator().analyze_event(
        event,
        deterministic_findings=findings,
        deterministic_available=True,
        claims=claims,
        timeline_entries=timeline,
        session=db.session,
        prediction_time=prediction_time,
    )
    return present(result, include_scores=include_scores)


def availability() -> dict:
    """Read-only bundle/contract status, without running inference or reading datasets."""
    if not is_enabled():
        return {'enabled': False, 'available': False, 'status': 'Disabled',
                'detail': 'MFAI is disabled. Set MFAI_ENABLED=true for a controlled local demonstration.'}
    if _model_version() == "v3":
        try:
            engine = _v3_engine()
            return {"enabled": True, "available": True, "status": "Verified",
                    "detail": "Frozen MFAI-Core v3 bundle, preprocessing, calibration, labels, and feature contract verified; this check performs no inference.",
                    "model_name": "MFAI-Core", "model_version": "3.0.0", "model_hash": engine.model_hash}
        except Exception:
            return {"enabled": True, "available": False, "status": "Unavailable",
                    "detail": "MFAI-Core v3 refused to load because its release bundle or configuration did not verify."}
    try:
        from self_ai.integration.validators import read_integration_config, read_mapping_config
        orchestrator = _orchestrator()
        config = read_integration_config(orchestrator.integration_config_path)
        read_mapping_config(orchestrator.mapping_config_path, expected_version=config['comparison_mapping_version'])
        engine = orchestrator.engine_cache.get()
        manifest = engine.bundle.bundle_manifest
        return {'enabled': True, 'available': True, 'status': 'Verified',
                'detail': 'Frozen bundle and inference configuration verified; no prediction has been run by this check.',
                'model_name': manifest['model_name'], 'model_version': manifest['model_version']}
    except Exception:
        return {'enabled': True, 'available': False, 'status': 'Unavailable',
                'detail': 'MFAI bundle or configuration verification failed. Contact an administrator; deterministic analysis remains available.'}


def analyze_case_for_report(case) -> list[dict]:
    # Reporting is a read of persisted forensic-support records, not a new
    # inference request.  Existing verified v3 results remain reportable when
    # live inference is administratively disabled.
    limit = max(1, min(int(current_app.config.get("MFAI_REPORT_MAX_EVENTS", 10)), 50))
    persisted_v3 = db.session.scalars(db.select(MFAIAnalysisRun).where(
        MFAIAnalysisRun.case_id == case.id,
        MFAIAnalysisRun.status == "Completed",
        MFAIAnalysisRun.model_version == "3.0.0",
    ).order_by(MFAIAnalysisRun.created_at.desc(), MFAIAnalysisRun.id.desc()).limit(limit)).all()
    if persisted_v3:
        return [_v3_view(run) for run in reversed(persisted_v3)]
    if not is_enabled():
        return [{"status": "Unavailable", "reason": "MFAI-Core is disabled.", "disclaimer": DISCLAIMER}]
    if _model_version() == "v3":
        runs = db.session.scalars(db.select(MFAIAnalysisRun).where(
            MFAIAnalysisRun.case_id == case.id, MFAIAnalysisRun.status == "Completed"
        ).order_by(MFAIAnalysisRun.created_at.desc(), MFAIAnalysisRun.id.desc()).limit(limit)).all()
        return [_v3_view(run) for run in reversed(runs)] or [{"status": "Unavailable", "reason": "No persisted MFAI-Core v3 analyses are available. Run and review event analyses first.", "disclaimer": DISCLAIMER}]
    events = db.session.scalars(
        db.select(NormalizedEvent)
        .where(NormalizedEvent.case_id == case.id)
        .order_by(NormalizedEvent.event_timestamp.desc(), NormalizedEvent.id.desc())
        .limit(limit)
    ).all()
    rows = []
    for event in reversed(events):
        started = time.perf_counter()
        view = analyze_event(event)
        if view is not None:
            view["inference_ms"] = round((time.perf_counter() - started) * 1000, 3)
            rows.append(view)
    return rows or [{"status": "Unavailable", "reason": "No supported events were available.", "disclaimer": DISCLAIMER}]
