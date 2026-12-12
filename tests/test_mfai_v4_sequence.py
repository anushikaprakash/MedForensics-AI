"""MFAI-Core v4 temporal-model, correlation, governance, and persistence tests."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import shutil

import numpy as np
import pytest

from app.extensions import db
from app.mfai.sequence_services import analyze_case_sequences, review_sequence_run
from app.models import (
    Case,
    Evidence,
    MFAISequenceEventLink,
    MFAISequenceRun,
    NormalizedEvent,
    User,
)
from self_ai.v3.inference import MFAICoreV3
from self_ai.v4.adapters import SequenceEvent, juice_shop_event, lanl_host_event, meridian_event
from self_ai.v4.contracts import FEATURE_COUNT, INPUT_FEATURES, SEQUENCE_LENGTH
from self_ai.v4.correlation import build_sequences, events_to_tensor, false_merge_prevention_example
from self_ai.v4.dataset import audit_no_leakage, load_development
from self_ai.v4.inference import SequenceInferenceEngine
from self_ai.v4.models import CANDIDATES, SequenceCandidate


ROOT = Path(__file__).resolve().parents[1]
V4_RELEASE = ROOT / "self_ai" / "v4" / "release_candidate"
V4_DATASET = ROOT / "self_ai" / "v4" / "dataset"
V3_RELEASE = ROOT / "self_ai" / "release" / "mfai_core_v3"


def _event(
    event_id: str,
    minute: int,
    *,
    actor: str = "synthetic-user",
    host: str = "synthetic-host",
    source: str = "10.0.0.8",
    event_type: str = "AUTHENTICATION",
    feature_index: int | None = None,
) -> SequenceEvent:
    features = [0.0] * 41
    if feature_index is not None:
        features[feature_index] = 1.0
    return SequenceEvent(
        event_id,
        datetime(2026, 1, 1, 9, 0, tzinfo=timezone.utc) + timedelta(minutes=minute),
        tuple(features),
        event_type,
        actor=actor,
        host=host,
        source=source,
        evidence_id="EV-SYNTHETIC",
        case_id="CASE-SYNTHETIC",
    )


def test_sequence_ordering_window_identity_grouping_and_cross_incident_separation():
    events = [
        _event("e3", 2),
        _event("e1", 0),
        _event("e2", 1),
        _event("unrelated", 1, actor="other", host="other-host", source="10.0.0.99"),
        _event("late", 40),
    ]
    sequences = build_sequences(events, window_seconds=15 * 60)
    assert [[event.event_id for event in sequence.events] for sequence in sequences] == [
        ["e1", "e2", "e3"], ["unrelated"], ["late"]
    ]


def test_normal_attack_and_mixed_login_sequences_retain_temporal_signals():
    normal = [_event("normal-fail", 0, feature_index=17), _event("normal-success", 1, feature_index=18)]
    attack = [_event(f"failed-{index}", index, feature_index=17) for index in range(4)]
    attack += [_event("attack-success", 5, feature_index=18)]
    mixed = normal + [_event("network", 2, event_type="NETWORK", feature_index=19)]
    for rows in (normal, attack, mixed):
        sequence = build_sequences(rows)
        assert len(sequence) == 1
        assert sequence[0].mask.sum() == len(rows)
        assert sequence[0].important_transitions
    assert build_sequences(attack)[0].features[:4, 17].sum() == 4


def test_sequence_padding_and_truncation_are_deterministic():
    padded, padded_mask = events_to_tensor([_event(f"p{index}", index) for index in range(3)])
    truncated, truncated_mask = events_to_tensor([_event(f"t{index:02d}", index) for index in range(40)])
    assert padded.shape == truncated.shape == (SEQUENCE_LENGTH, FEATURE_COUNT)
    assert padded_mask.tolist() == [1.0, 1.0, 1.0] + [0.0] * 29
    assert truncated_mask.sum() == 32
    assert truncated[0, 41] == pytest.approx(0.0)


@pytest.mark.parametrize("spec", CANDIDATES, ids=lambda spec: spec.family)
def test_all_four_temporal_families_perform_from_scratch_inference(spec):
    model = SequenceCandidate(spec)
    features = np.zeros((2, SEQUENCE_LENGTH, FEATURE_COUNT), dtype=np.float32)
    mask = np.zeros((2, SEQUENCE_LENGTH), dtype=np.float32)
    mask[:, :5] = 1.0
    output = model.predict_proba(features, mask)
    assert output["class_probabilities"].shape == (2, 7)
    assert output["correlation_probabilities"].shape == (2, 3)
    assert output["membership_probability"].shape == (2, SEQUENCE_LENGTH)
    assert np.allclose(output["class_probabilities"].sum(axis=1), 1.0)


def test_model_serialization_and_frozen_hash_verification(tmp_path):
    spec = CANDIDATES[1]
    original = SequenceCandidate(spec)
    metadata = {
        "seed": spec.seed,
        "epochs_requested": 1,
        "temperature": 1.0,
        "normal_threshold": 0.5,
        "correlation_threshold": 0.5,
        "membership_threshold": 0.5,
    }
    target = tmp_path / "round-trip"
    original.save(target, metadata)
    loaded, loaded_metadata = SequenceCandidate.load(target)
    assert loaded.parameter_count == original.parameter_count
    assert loaded_metadata["seed"] == spec.seed

    engine = SequenceInferenceEngine(V4_RELEASE)
    assert engine.model_hash == "bca234607fefcd643f87e6e40500d59bf3892405a3608df2c91f0306afc844ce"
    corrupted = tmp_path / "corrupted"
    shutil.copytree(V4_RELEASE, corrupted)
    (corrupted / "metadata.json").write_text("{}\n", encoding="utf-8")
    with pytest.raises(ValueError, match="bundle verification failed"):
        SequenceInferenceEngine(corrupted)


def test_false_merge_and_false_split_reference_behaviour():
    benign = false_merge_prevention_example()
    assert len(benign) == 3
    connected = [_event(f"chain-{index}", index) for index in range(12)]
    assert len(build_sequences(connected)) == 1


def test_external_adapters_normalize_without_source_identity_feature():
    lanl = lanl_host_event(
        {"Time": 1, "EventID": 4624, "Status": "0x0", "UserName": "U1", "Computer": "H1"}, 0
    )
    juice = juice_shop_event(
        {"timestamp": "2026-01-01T00:00:00Z", "path": "/rest/user/login", "method": "POST", "status": 401,
         "session_id": "S1", "source": "127.0.0.1", "ordinal_in_session": 1}, 0
    )
    meridian = meridian_event(
        {"event_id": "M1", "event_timestamp": "2026-01-01T00:00:00Z", "event_category": "Network",
         "features": [0.0] * 41, "case_id": "C1", "evidence_id": "E1"}, 0
    )
    assert (lanl.event_type, juice.event_type, meridian.event_type) == ("AUTHENTICATION", "AUTHENTICATION", "NETWORK")
    assert all(len(event.base_features) == 41 for event in (lanl, juice, meridian))
    assert not any("dataset" in name or "origin" in name for name in INPUT_FEATURES)


def test_no_partition_leakage_and_no_locked_access_during_development():
    audit = audit_no_leakage(V4_DATASET)
    assert audit["passed"] is True
    assert audit["source_identity_feature_present"] is False
    for alias in ("locked_test_v4", "locked", "test", "all"):
        with pytest.raises(PermissionError):
            load_development(V4_DATASET, alias)
    governance = json.loads((V4_DATASET / "locked_test_governance.json").read_text(encoding="utf-8"))
    assert governance["access_count"] == governance["evaluation_count"] == 1
    assert governance["post_test_tuning"] == "NONE"


def _persistence_case() -> tuple[Case, User]:
    operator = db.session.scalar(db.select(User).where(User.username == "test-admin"))
    case = Case(
        case_number="MF-2026-V401", title="Synthetic v4 sequence persistence",
        hospital_name="Synthetic Hospital", incident_type="Unauthorized Access",
        status="Open", priority="High", is_research_case=True,
    )
    db.session.add(case)
    db.session.flush()
    evidence = Evidence(
        evidence_number="EV-2026-V401", case_id=case.id, original_filename="synthetic-v4.jsonl",
        stored_filename="synthetic-v4-safe.jsonl", file_extension=".jsonl", mime_type="application/json",
        file_size=256, sha256_hash="4" * 64, evidence_type="Authentication Log",
        source_system="Synthetic Auth", integrity_status="Verified",
    )
    db.session.add(evidence)
    db.session.flush()
    start = datetime(2026, 3, 12, 9, 14, tzinfo=timezone.utc)
    rows = [
        ("login_failed", "Authentication", "failed login", "High"),
        ("login_failed", "Authentication", "failed login", "High"),
        ("login_failed", "Authentication", "failed login", "High"),
        ("login_success", "Authentication", "successful login", "Medium"),
        ("record_viewed", "EHR Access", "sensitive record viewed", "Medium"),
        ("connection_allowed", "Network", "unusual network connection", "High"),
    ]
    for index, (action, category, description, severity) in enumerate(rows):
        db.session.add(
            NormalizedEvent(
                event_number=f"EN-2026-V4{index:04d}", case_id=case.id, evidence_id=evidence.id,
                event_timestamp=start + timedelta(minutes=index), source_type="Synthetic",
                source_system="Synthetic Auth", event_category=category, event_action=action,
                actor="USER-DOC-001", username="USER-DOC-001", ip_address="10.1.2.3",
                hostname="ehr-client-01", device_id="device-01", severity=severity,
                description=description, raw_reference=f"line {index + 1}", parser_name="V4 Test",
                parser_version="1", confidence=1.0,
            )
        )
    db.session.commit()
    return case, operator


def test_sequence_correlation_persistence_membership_review_and_deduplication(app):
    case, operator = _persistence_case()
    app.config["MFAI_V4_BUNDLE_PATH"] = str(V4_RELEASE)
    first = analyze_case_sequences(case, operator=operator)
    assert first["sequence_count"] == 1 and len(first["created"]) == 1
    run = first["created"][0]
    assert run.event_count == 6 and run.model_hash
    assert len(json.loads(run.class_scores_json)) == 7
    assert len(json.loads(run.event_ids_json)) == 6
    links = db.session.scalars(
        db.select(MFAISequenceEventLink).where(MFAISequenceEventLink.run_id == run.id)
        .order_by(MFAISequenceEventLink.sequence_position)
    ).all()
    assert len(links) == 6
    assert all(0.0 <= link.membership_probability <= 1.0 for link in links)
    assert all(link.membership_state in {"NO", "UNCERTAIN", "YES"} for link in links)
    second = analyze_case_sequences(case, operator=operator)
    assert not second["created"] and second["reused"][0].id == run.id
    review_sequence_run(run, "INCONCLUSIVE", note="Synthetic human review", reviewer=operator)
    assert run.review_state == "INCONCLUSIVE" and run.reviewer_snapshot == "test-admin"
    assert db.session.scalar(db.select(db.func.count(MFAISequenceRun.id))) == 1


def test_v3_frozen_bundle_is_unchanged_and_backward_compatible():
    engine = MFAICoreV3(V3_RELEASE)
    manifest = json.loads((V3_RELEASE / "MODEL_BUNDLE_MANIFEST.json").read_text(encoding="utf-8"))
    assert engine.model_hash == "e331531e9a9660491ef5fa28acfd1e90f5f2d64e00d5b13e571796d601d237d7"
    assert len(engine.feature_contract["ordered_features"]) == 41
    assert len(manifest["files"]) == 14
    assert all(
        hashlib.sha256((V3_RELEASE / name).read_bytes()).hexdigest() == expected
        for name, expected in manifest["files"].items()
    )
    assert hashlib.sha256((V4_RELEASE / "LOCKED_TEST_V4_FINAL_REPORT.json").read_bytes()).hexdigest()
