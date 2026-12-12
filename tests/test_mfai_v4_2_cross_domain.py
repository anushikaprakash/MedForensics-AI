from __future__ import annotations

from pathlib import Path
import json
import shutil

import numpy as np
import pytest

from self_ai.v4_1.dataset import load_saved
from self_ai.v4_2.inference import CrossDomainInferenceEngine
from self_ai.v4_2.model import CrossDomainHierarchicalGRU


ROOT = Path(__file__).resolve().parents[1]
V42 = ROOT / "self_ai/v4_2"
RELEASE = V42 / "release_candidate"


def test_v42_bundle_is_frozen_and_predecessors_are_preserved() -> None:
    freeze = json.loads((RELEASE / "FREEZE_MANIFEST.json").read_text(encoding="utf-8"))
    assert freeze["model_version"] == "4.2.0-research"
    assert freeze["architecture"] == "hierarchical GRU"
    assert freeze["predecessors_preserved"] == {"V3": True, "V4": True, "V4.1": True}
    assert freeze["consumed_historical_holdouts_used"] is False
    assert freeze["final_holdout_access_before_freeze"] == 0
    assert freeze["promoted"] is False


def test_v42_inference_keeps_seven_governed_outputs() -> None:
    data = load_saved(V42 / "dataset/validation_v4_2.npz").take([0, 1, 2])
    engine = CrossDomainInferenceEngine(RELEASE)
    rows = engine.predict(data.features, data.mask)
    assert len(rows) == 3
    assert all(len(row["class_scores"]) == 7 for row in rows)
    assert all(sum(row["class_scores"].values()) == pytest.approx(1.0) for row in rows)
    assert all(row["review_required"] is True for row in rows)


def test_v42_model_is_hierarchical_and_finite() -> None:
    data = load_saved(V42 / "dataset/validation_v4_2.npz").take([0, 10, 100])
    model = CrossDomainHierarchicalGRU.load(RELEASE)
    output = model.predict_proba(data.features, data.mask)
    assert output["class_probabilities"].shape == (3, 7)
    assert output["correlation_probabilities"].shape == (3, 3)
    assert np.isfinite(output["class_probabilities"]).all()
    assert np.allclose(output["class_probabilities"].sum(axis=1), 1.0)


def test_v42_bundle_rejects_tampering(tmp_path: Path) -> None:
    copy = tmp_path / "bundle"
    shutil.copytree(RELEASE, copy)
    with (copy / "gate_forest.json").open("ab") as handle:
        handle.write(b"\n")
    with pytest.raises(ValueError, match="bundle verification failed"):
        CrossDomainInferenceEngine(copy)


def test_v42_final_evaluation_is_one_time_and_not_promoted() -> None:
    governance = json.loads(
        (V42 / "dataset/final_holdout_governance.json").read_text(encoding="utf-8")
    )
    report = json.loads((RELEASE / "FINAL_HOLDOUT_REPORT.json").read_text(encoding="utf-8"))
    assert governance["access_count"] == 1
    assert governance["evaluation_count"] == 1
    assert governance["used_for_selection"] is False
    assert governance["post_holdout_tuning"] == "NONE"
    assert report["used_for_model_selection"] is False
    assert report["runtime_promoted"] is False
    assert report["promotion_candidate"] is False


def test_v42_fresh_holdouts_are_new_and_disjoint_by_contract() -> None:
    manifest = json.loads(
        (V42 / "dataset/dataset_manifest_v4_2.json").read_text(encoding="utf-8")
    )
    report = json.loads((RELEASE / "FINAL_HOLDOUT_REPORT.json").read_text(encoding="utf-8"))
    assert len(manifest["historical_holdouts_excluded"]) == 4
    assert report["holdout_access_before_freeze"] == 0
    assert set(report["partitions"]) == {
        "MERIDIAN_V42_FINAL",
        "LANL_V42_FINAL",
        "JUICE_V42_FINAL",
    }
    assert all(
        part["metrics"]["normal_recall"] >= 0.75
        for part in report["partitions"].values()
    )
