"""Regression and governance checks for the final MFAI correction pass."""

from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path

import numpy as np
import pytest

from self_ai.final_mfai.correlation import INDEX, LinkPolicy, graph_features, pair_relationship
from self_ai.final_mfai.evaluation import evaluate_final_holdouts_once
from self_ai.final_mfai.inference import FinalMFAIInferenceEngine
from self_ai.v4_1.dataset import load_saved


ROOT = Path(__file__).resolve().parents[1]
FINAL = ROOT / "self_ai/final_mfai"
RELEASE = FINAL / "release_candidate"


def _json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _sha(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()


def test_pair_relationship_uses_identity_session_source_and_causal_order():
    left = np.zeros(39, dtype=np.float64)
    right = np.zeros(39, dtype=np.float64)
    left[INDEX["event_type_authentication"]] = 1.0
    right[INDEX["event_type_ehr_access"]] = 1.0
    right[INDEX["same_actor_context"]] = 1.0
    right[INDEX["same_source_context"]] = 1.0
    right[INDEX["same_session_context"]] = 1.0
    score, signals = pair_relationship(left, right, LinkPolicy())
    assert score >= LinkPolicy().pair_threshold
    assert signals["identity_overlap"] == 1.0
    assert signals["session_overlap"] == 1.0
    assert signals["source_overlap"] == 1.0
    assert signals["causal_order"] == 1.0


def test_successful_login_can_bridge_authentication_to_later_activity():
    features = np.zeros((1, 32, 39), dtype=np.float64)
    mask = np.zeros((1, 32), dtype=np.float64)
    mask[0, :3] = 1.0
    features[0, 0, INDEX["event_type_authentication"]] = 1.0
    features[0, 0, INDEX["authentication_failure_indicator"]] = 1.0
    features[0, 1, INDEX["event_type_authentication"]] = 1.0
    features[0, 1, INDEX["authentication_success_indicator"]] = 1.0
    features[0, 1, INDEX["same_actor_context"]] = 1.0
    features[0, 2, INDEX["event_type_ehr_access"]] = 1.0
    _, diagnostics = graph_features(features, mask, np.asarray([0.8]), LinkPolicy())
    assert diagnostics[0]["bridge_events"] == 1
    assert diagnostics[0]["component_sizes"][0] >= 2


def test_frozen_bundle_hashes_and_predecessors_verify():
    manifest = _json(RELEASE / "FREEZE_MANIFEST.json")
    assert all(manifest["predecessors_preserved"].values())
    assert manifest["new_final_holdout_access_before_freeze"] == 0
    assert manifest["new_final_holdout_evaluation_before_freeze"] is False
    for name, expected in manifest["files"].items():
        assert _sha(RELEASE / name) == expected
    for name, expected in manifest["runtime_source_hashes"].items():
        assert _sha(FINAL / name) == expected


def test_final_inference_exposes_seven_scores_and_graph_diagnostics():
    engine = FinalMFAIInferenceEngine(RELEASE)
    validation = load_saved(FINAL / "dataset/validation_final_mfai.npz").take([0, 1])
    rows = engine.predict(validation.features, validation.mask)
    assert len(rows) == 2
    assert all(len(row["class_scores"]) == 7 for row in rows)
    assert all("correlation_graph" in row for row in rows)
    assert all(row["review_required"] is True for row in rows)


def test_final_acceptance_report_and_one_time_governance_are_consistent():
    report = _json(RELEASE / "FINAL_ACCEPTANCE_REPORT.json")
    governance = _json(FINAL / "dataset/final_holdout_governance.json")
    assert report["status"] == "IMMUTABLE ONE-TIME POST-FREEZE RESULT"
    assert report["post_holdout_tuning"] == "NONE"
    assert governance["access_count"] == 1
    assert governance["evaluation_count"] == 1
    assert governance["used_for_selection"] is False
    assert governance["report_sha256"] == _sha(RELEASE / "FINAL_ACCEPTANCE_REPORT.json")


def test_one_time_final_evaluator_refuses_a_second_access():
    with pytest.raises(RuntimeError, match="already been consumed"):
        evaluate_final_holdouts_once(ROOT)
