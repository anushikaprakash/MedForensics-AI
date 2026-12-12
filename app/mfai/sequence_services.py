"""Backend-only frozen MFAI sequence analysis and persistence.

The module deliberately exposes no route or template integration.  Callers must
first resolve an authorized case through the existing case-scope permissions.
V4 remains a research workflow and never replaces deterministic findings.
"""

from __future__ import annotations

from datetime import timezone
from hashlib import sha256
import json
from pathlib import Path
from typing import Any

from flask import current_app, has_request_context
from flask_login import current_user
import numpy as np

from app.extensions import db
from app.models import (
    MFAISequenceEventLink,
    MFAISequenceRun,
    NormalizedEvent,
    utc_now,
)
from self_ai.src.data_generation.features import extract_features
from self_ai.v3.feature_contract import build_feature_records
from self_ai.v4.adapters import meridian_event
from self_ai.v4.correlation import build_sequences
from self_ai.v4.inference import SequenceInferenceEngine
from self_ai.final_mfai.inference import FinalMFAIInferenceEngine


def _iso_timestamp(value) -> str:
    if value.tzinfo is None or value.utcoffset() is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _observable(event: NormalizedEvent) -> dict[str, Any]:
    return {
        "event_timestamp": _iso_timestamp(event.event_timestamp),
        "source_system": event.source_system,
        "event_category": event.event_category,
        "event_action": event.event_action,
        "actor": event.actor,
        "username": event.username,
        "ip_address": event.ip_address,
        "device_id": event.device_id,
        "hostname": event.hostname,
        "severity": event.severity,
        "description": event.description,
    }


def _sequence_events(case_id: int) -> tuple[list, dict[str, NormalizedEvent]]:
    source_events = db.session.scalars(
        db.select(NormalizedEvent).where(
            NormalizedEvent.case_id == case_id,
            NormalizedEvent.event_timestamp.is_not(None),
        ).order_by(NormalizedEvent.event_timestamp, NormalizedEvent.id)
    ).all()
    if not source_events:
        return [], {}

    history: list[dict[str, Any]] = []
    feature_rows = []
    for event in source_events:
        observable = _observable(event)
        source = {
            "timestamp": observable["event_timestamp"],
            "source_system": event.source_system,
            "observable": observable,
        }
        feature_rows.append(
            {
                "sample_id": event.event_number,
                "observable": observable,
                "features": extract_features(source, history),
            }
        )
        history.append(source)
    feature_records = build_feature_records(
        feature_rows, [f"case:{case_id}"] * len(feature_rows)
    )
    records = {record["sample_id"]: record for record in feature_records}
    normalized_by_number = {event.event_number: event for event in source_events}
    adapted = []
    for index, event in enumerate(source_events):
        adapted.append(
            meridian_event(
                {
                    "event_id": event.event_number,
                    "event_timestamp": event.event_timestamp,
                    "features": records[event.event_number]["features"],
                    "event_category": event.event_category,
                    "username": event.username,
                    "actor": event.actor,
                    "hostname": event.hostname,
                    "ip_address": event.ip_address,
                    "device_id": event.device_id,
                    "source": event.source_system,
                    "evidence_id": event.evidence_id,
                    "case_id": event.case_id,
                },
                index,
            )
        )
    return adapted, normalized_by_number


def _next_reference() -> str:
    year = utc_now().year
    number = db.session.execute(
        db.text(
            "INSERT INTO mfai_sequence_run_sequences(year,last_number) VALUES(:year,1) "
            "ON CONFLICT(year) DO UPDATE SET last_number=last_number+1 RETURNING last_number"
        ),
        {"year": year},
    ).scalar_one()
    return f"MFAIS-{year}-{number:06d}"


def _entities(events) -> dict[str, list[str]]:
    return {
        field: sorted({str(getattr(event, field)) for event in events if getattr(event, field)})
        for field in ("actor", "host", "source", "destination", "device", "session", "resource")
    }


def _bundle_path() -> Path:
    configured = current_app.config.get("MFAI_V4_BUNDLE_PATH")
    if configured:
        return Path(configured)
    return Path(__file__).resolve().parents[2] / "self_ai" / "final_mfai" / "release_candidate"


def _engine(bundle: Path):
    """Load the configured legacy research bundle or the frozen final bundle.

    Explicit V4 test/research configurations stay backward-compatible.  The
    application default is the final hash-verified model.
    """
    if (bundle / "normal_gate_forest.json").is_file():
        return FinalMFAIInferenceEngine(bundle), True
    return SequenceInferenceEngine(bundle), False


def _membership_states(probabilities: list[float], threshold: float) -> list[str]:
    uncertain_floor = max(0.0, threshold * 0.60)
    return [
        "YES" if value >= threshold else "UNCERTAIN" if value >= uncertain_floor else "NO"
        for value in probabilities
    ]


def _bridge_event_numbers(sequence, normalized_by_number: dict[str, NormalizedEvent]) -> list[str]:
    """Identify the stored successful-authentication bridge events.

    This is a persistence adapter for the frozen graph policy, not a new model
    decision.  It records which source events explain the bridge count already
    returned by the frozen final engine.
    """
    bridges: list[str] = []
    for index in range(max(0, len(sequence.events) - 2)):
        first, bridge, later = sequence.events[index:index + 3]
        first_row = normalized_by_number[first.event_id]
        bridge_row = normalized_by_number[bridge.event_id]
        later_row = normalized_by_number[later.event_id]
        first_failure = "FAIL" in str(first_row.event_action or "").upper()
        bridge_success = "SUCCESS" in str(bridge_row.event_action or "").upper()
        later_category = str(later_row.event_category or "").lower()
        later_activity = any(term in later_category for term in ("network", "ehr", "file"))
        shared_identity = bool(
            (first.actor and first.actor == bridge.actor == later.actor)
            or (first.session and first.session == bridge.session == later.session)
            or (first.source and first.source == bridge.source == later.source)
        )
        if first_failure and bridge_success and later_activity and shared_identity:
            bridges.append(bridge.event_id)
    return bridges


def analyze_case_sequences(case, *, operator=None) -> dict[str, Any]:
    """Analyze and persist all timestamped events for an already-authorized case.

    Exact model/context duplicates are returned, not recomputed.  Persistence is
    atomic and every linked event keeps its model membership probability/state.
    """
    adapted, normalized_by_number = _sequence_events(case.id)
    engine, final_engine = _engine(_bundle_path())
    window_seconds = int(engine.model.policy.window_minutes * 60) if final_engine else 15 * 60
    maximum_events = int(engine.model.policy.maximum_events) if final_engine else 32
    sequences = build_sequences(
        adapted, window_seconds=window_seconds, maximum_events=maximum_events
    )
    if not sequences:
        return {"created": [], "reused": [], "sequence_count": 0}

    features = np.stack([sequence.features for sequence in sequences])
    masks = np.stack([sequence.mask for sequence in sequences])
    if final_engine:
        # Validate the frozen runtime contract before inference.  Projection is
        # supplied by the hash-verified engine and retains the locked ordering.
        features = engine._project(features)
        if features.shape[2] != 39 or not np.isfinite(features).all():
            raise ValueError("final MFAI 39-feature contract validation failed")
    predictions = engine.predict(features, masks)
    actor = operator
    if actor is None and has_request_context() and current_user.is_authenticated:
        actor = current_user._get_current_object()
    created: list[MFAISequenceRun] = []
    reused: list[MFAISequenceRun] = []
    started_at = utc_now()

    for sequence, prediction in zip(sequences, predictions, strict=True):
        existing = db.session.scalar(
            db.select(MFAISequenceRun).where(
                MFAISequenceRun.case_id == case.id,
                MFAISequenceRun.model_hash == engine.model_hash,
                MFAISequenceRun.context_fingerprint == sequence.fingerprint,
            )
        )
        if existing is not None:
            reused.append(existing)
            continue

        linked = [normalized_by_number[event.event_id] for event in sequence.events]
        evidence_ids = sorted({event.evidence_id for event in linked})
        membership_probabilities = prediction["event_membership_probability"][:len(linked)]
        if "event_membership" in prediction:
            membership_states = prediction["event_membership"][:len(linked)]
        else:
            membership_states = _membership_states(
                membership_probabilities,
                float(engine.metadata["membership_threshold"]),
            )
        entity_context = _entities(sequence.events)
        if final_engine:
            graph = prediction.get("correlation_graph") or {}
            correlation_path = engine.bundle / "correlation_logic.json"
            correlation_hash = sha256(correlation_path.read_bytes()).hexdigest()
            if correlation_hash != engine.freeze.get("correlation_logic_hash"):
                raise ValueError("final MFAI correlation logic verification failed")
            entity_context.update({
                "correlation_window_minutes": engine.model.policy.window_minutes,
                "maximum_events": engine.model.policy.maximum_events,
                "feature_count": int(engine.model.metadata["feature_count"]),
                "correlation_logic_hash": correlation_hash,
                "correlation_graph": graph,
                "bridge_event_numbers": _bridge_event_numbers(sequence, normalized_by_number),
                "member_event_numbers": [event.event_id for event in sequence.events],
            })
        run = MFAISequenceRun(
            run_reference=_next_reference(),
            case_id=case.id,
            model_name=prediction["model_name"],
            model_version=prediction["model_version"],
            model_hash=prediction["model_hash"],
            context_fingerprint=sequence.fingerprint,
            sequence_start=sequence.events[0].timestamp,
            sequence_end=sequence.events[-1].timestamp,
            event_count=len(linked),
            event_ids_json=json.dumps([event.id for event in linked]),
            evidence_ids_json=json.dumps(evidence_ids),
            entities_json=json.dumps(entity_context, sort_keys=True),
            predicted_class=prediction["predicted_incident_class"],
            class_scores_json=json.dumps(prediction["class_scores"], sort_keys=True),
            attack_chain_probability=prediction["attack_chain_probability"],
            correlation_state=prediction["correlation_state"],
            important_transitions_json=json.dumps(sequence.important_transitions),
            confidence=prediction["confidence"],
            review_required=prediction["review_required"],
            status="Completed",
            operator_user_id=getattr(actor, "id", None),
            operator_snapshot=getattr(actor, "username", None) or "System",
            review_state="UNREVIEWED",
            started_at=started_at,
            completed_at=utc_now(),
        )
        db.session.add(run)
        db.session.flush()
        for position, normalized in enumerate(linked):
            db.session.add(
                MFAISequenceEventLink(
                    run_id=run.id,
                    normalized_event_id=normalized.id,
                    evidence_id=normalized.evidence_id,
                    sequence_position=position,
                    membership_probability=membership_probabilities[position],
                    membership_state=membership_states[position],
                )
            )
        created.append(run)
    db.session.commit()
    return {"created": created, "reused": reused, "sequence_count": len(sequences)}


def review_sequence_run(run: MFAISequenceRun, state: str, *, note: str | None = None, reviewer=None) -> MFAISequenceRun:
    """Persist a governed human review; model output remains immutable."""
    allowed = {"SUPPORTED", "NOT_SUPPORTED", "INCONCLUSIVE"}
    if state not in allowed:
        raise ValueError(f"review state must be one of {sorted(allowed)}")
    actor = reviewer
    if actor is None and has_request_context() and current_user.is_authenticated:
        actor = current_user._get_current_object()
    run.review_state = state
    run.review_note = note
    run.reviewed_by_user_id = getattr(actor, "id", None)
    run.reviewer_snapshot = getattr(actor, "username", None) or "System"
    run.reviewed_at = utc_now()
    db.session.commit()
    return run
