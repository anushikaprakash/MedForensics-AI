"""MFAI-Core v4.1 feature, uncertainty, governance, and preservation tests."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import shutil

import numpy as np
import pytest

from self_ai.v3.feature_contract import LABELS
from self_ai.v4.contracts import SEQUENCE_LENGTH
from self_ai.v4_1.contracts import ACTIVE_FEATURES, FEATURE_COUNT
from self_ai.v4_1.features import project_v4_tensor
from self_ai.v4_1.inference import DomainGeneralizedInferenceEngine
from self_ai.v4_1.models import DomainGeneralizedGRU, V41Spec


ROOT = Path(__file__).resolve().parents[1]
RELEASE = ROOT / "self_ai" / "v4_1" / "release_candidate"


def test_domain_invariant_contract_excludes_explicit_and_high_risk_source_proxies():
    assert FEATURE_COUNT == 39
    joined = " ".join(ACTIVE_FEATURES)
    assert not any(word in joined for word in ("dataset", "meridian", "lanl", "juice", "username_present", "ip_address_present", "hostname_present", "first_seen_identity_ip"))
    assert "hour_sin" not in ACTIVE_FEATURES and "weekday_cos" not in ACTIVE_FEATURES


def test_projection_uses_fixed_bounded_count_transform():
    raw = np.zeros((1, SEQUENCE_LENGTH, 53), dtype=np.float32)
    source_index = 23
    target_index = ACTIVE_FEATURES.index("same_identity_auth_failures_15m")
    raw[0, 0, source_index] = 32.0
    raw[0, 1, source_index] = 3.0
    projected = project_v4_tensor(raw)
    assert projected.shape == (1, SEQUENCE_LENGTH, FEATURE_COUNT)
    assert projected[0, 0, target_index] == pytest.approx(1.0)
    assert projected[0, 1, target_index] == pytest.approx(np.log1p(3.0) / np.log1p(32.0))
    assert float(projected.min()) >= 0.0 and float(projected.max()) <= 1.0


def test_gru_has_seven_classes_correlation_membership_and_anomaly_gate():
    model = DomainGeneralizedGRU(V41Spec(epochs=1))
    features = np.zeros((2, SEQUENCE_LENGTH, FEATURE_COUNT), dtype=np.float32)
    mask = np.zeros((2, SEQUENCE_LENGTH), dtype=np.float32)
    mask[:, :3] = 1.0
    output = model.predict_proba(features, mask)
    assert output["class_probabilities"].shape == (2, len(LABELS))
    assert output["correlation_probabilities"].shape == (2, 3)
    assert output["membership_probability"].shape == (2, SEQUENCE_LENGTH)
    assert output["anomaly_probability"].shape == (2,)


def test_frozen_runtime_reports_distribution_state_and_rejects_corruption(tmp_path):
    engine = DomainGeneralizedInferenceEngine(RELEASE)
    features = np.zeros((1, SEQUENCE_LENGTH, FEATURE_COUNT), dtype=np.float32)
    mask = np.zeros((1, SEQUENCE_LENGTH), dtype=np.float32)
    mask[:, :2] = 1.0
    result = engine.predict(features, mask)[0]
    assert result["model_assessment"] in {"IN_DISTRIBUTION", "LOW_CONFIDENCE", "OUT_OF_DISTRIBUTION"}
    assert set(result["class_scores"]) == set(LABELS)
    assert result["review_required"] is True
    corrupted = tmp_path / "corrupted"
    shutil.copytree(RELEASE, corrupted)
    (corrupted / "metadata.json").write_text("{}\n", encoding="utf-8")
    with pytest.raises(ValueError, match="bundle verification failed"):
        DomainGeneralizedInferenceEngine(corrupted)


def test_v3_and_v4_immutable_baselines_are_preserved():
    v3 = ROOT / "self_ai" / "release" / "mfai_core_v3"
    v3_manifest = json.loads((v3 / "MODEL_BUNDLE_MANIFEST.json").read_text(encoding="utf-8"))
    assert all(hashlib.sha256((v3 / name).read_bytes()).hexdigest() == expected for name, expected in v3_manifest["files"].items())
    v4 = ROOT / "self_ai" / "v4" / "release_candidate"
    v4_freeze = json.loads((v4 / "FREEZE_MANIFEST.json").read_text(encoding="utf-8"))
    assert v4_freeze["model_hash"] == "bca234607fefcd643f87e6e40500d59bf3892405a3608df2c91f0306afc844ce"
    historical = json.loads((ROOT / "research_evidence" / "mfai_v4_external" / "initial_external_blind_evaluation.json").read_text(encoding="utf-8"))
    assert historical["external_data_used_for_training_or_selection"] is False
    assert historical["lanl"]["metrics"]["normal_recall"] == 0.0
    assert historical["juice_shop"]["normal_sequence_recall"] == 0.0


def test_final_holdout_governance_is_single_use_and_post_freeze():
    governance = json.loads((ROOT / "self_ai" / "v4_1" / "dataset" / "final_holdout_governance.json").read_text(encoding="utf-8"))
    freeze = json.loads((RELEASE / "FREEZE_MANIFEST.json").read_text(encoding="utf-8"))
    assert freeze["final_holdout_access_before_freeze"] == 0
    assert freeze["final_holdout_evaluation_before_freeze"] is False
    assert governance["access_count"] in {0, 1}
    assert governance["evaluation_count"] == governance["access_count"]
    assert governance["used_for_selection"] is False
