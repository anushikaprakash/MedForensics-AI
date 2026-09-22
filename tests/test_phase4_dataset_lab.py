"""Phase 4 Dataset v3 generation, isolation and governance tests."""

from __future__ import annotations

import json
from pathlib import Path
from zipfile import ZipFile

import pytest

from app.digital_twin.training_lab import (
    ANOMALY_ROWS_PER_RUN,
    FAMILIES,
    LABELS,
    NORMAL_FAMILIES,
    NORMAL_ROWS_PER_ANOMALY_RUN,
    PARTITION_PLAN,
    RUN_SIZE,
    build_run_plan,
    generate_run,
    generation_fingerprint,
)
from self_ai.v3.builder import (
    FORBIDDEN_MODEL_TOKENS,
    build_package,
    duplicate_report,
    entity_isolation_report,
    leakage_report,
    split_report,
)
from self_ai.v3.loaders import LockedPartitionError, load_development_partition


def _plan_item(partition="train", label_id=None):
    for item in build_run_plan():
        if item.partition == partition and (label_id is None or item.primary_label_id == label_id):
            return item
    raise AssertionError("planned run not found")


def test_label_contract_is_exact_and_stable():
    assert LABELS == (
        "NORMAL", "AUTHENTICATION_ANOMALY", "NETWORK_ANOMALY",
        "SUSPICIOUS_EHR_ACCESS", "FILE_RANSOMWARE_ACTIVITY",
        "MEDICAL_DEVICE_CONFIGURATION_ACTIVITY", "SYSTEM_AVAILABILITY_INCIDENT",
    )


def test_scenario_library_has_depth_and_hard_negatives():
    assert len(NORMAL_FAMILIES) >= 10
    assert all(len(FAMILIES[label_id]) >= 8 for label_id in range(1, 7))
    assert "ambiguous-single-observation" in NORMAL_FAMILIES
    assert "conflicting-context-explained" in NORMAL_FAMILIES


def test_full_plan_has_expected_group_and_partition_counts():
    plan = build_run_plan()
    expected = {
        name: config["normal_groups"] + 6 * config["anomaly_groups_per_class"]
        for name, config in PARTITION_PLAN.items()
    }
    assert len(plan) == sum(expected.values()) == 193
    assert {name: sum(item.partition == name for item in plan) for name in expected} == expected
    assert len({item.run_reference for item in plan}) == len(plan)
    assert len({item.seed for item in plan}) == len(plan)


def test_generation_is_deterministic():
    item = _plan_item(label_id=2)
    first, second = generate_run(item), generate_run(item)
    assert first == second
    assert generation_fingerprint(first) == generation_fingerprint(second)


@pytest.mark.parametrize("label_id", range(7))
def test_every_class_generates_exact_run_size(label_id):
    generated = generate_run(_plan_item(label_id=label_id))
    assert len(generated.observable_records) == len(generated.protected_truth) == RUN_SIZE
    names = [row["label_name"] for row in generated.protected_truth]
    if label_id == 0:
        assert names == ["NORMAL"] * RUN_SIZE
    else:
        assert names.count(LABELS[label_id]) == ANOMALY_ROWS_PER_RUN
        assert names.count("NORMAL") == NORMAL_ROWS_PER_ANOMALY_RUN


def test_model_observations_do_not_contain_protected_truth():
    generated = generate_run(_plan_item(label_id=4))
    protected_keys = {"label", "label_id", "label_name", "family", "difficulty", "seed", "scenario"}
    for row in generated.observable_records:
        assert not protected_keys.intersection(row)
        serialized = json.dumps(row, sort_keys=True).lower()
        assert all(token not in serialized for token in FORBIDDEN_MODEL_TOKENS)


def test_truth_free_package_validates_and_excludes_labels(tmp_path):
    generated = generate_run(_plan_item(label_id=3))
    package, manifest, protected = build_package(generated)
    path = tmp_path / "package.zip"
    path.write_bytes(package)
    assert manifest["synthetic"] is True
    assert sum(item["record_count"] for item in manifest["artifacts"]) == RUN_SIZE
    assert sum(len(rows) for rows in protected.values()) == RUN_SIZE
    with ZipFile(path) as archive:
        visible = b"\n".join(archive.read(name) for name in archive.namelist()).lower()
    assert b"label_name" not in visible
    assert b"target_label" not in visible
    assert b"ground_truth" not in visible


def test_robustness_contains_multi_stage_incidents():
    candidates = [item for item in build_run_plan() if item.partition == "robustness" and item.multi_stage]
    assert candidates
    generated = generate_run(candidates[0])
    assert len({row["label_name"] for row in generated.protected_truth}) >= 2


def test_leakage_report_rejects_an_injected_target_token():
    clean = {name: [] for name in ("train", "validation", "locked_test", "robustness")}
    clean["train"] = [{"sample_id": "a", "observable": {"description": "routine activity"}}]
    assert leakage_report(clean)["passed"]
    clean["train"][0]["observable"]["description"] = "target_label exposed"
    assert not leakage_report(clean)["passed"]


def test_duplicate_and_group_split_checks_detect_cross_partition_reuse():
    model = {name: [] for name in ("train", "validation", "locked_test", "robustness")}
    protected = {name: [] for name in model}
    row = {"sample_id": "same", "observable": {"username": "u", "hostname": "h"}, "features": {}}
    truth = {
        "sample_id": "same", "run_reference": "R1", "group_key": "R1",
        "seed": 7, "label_name": "NORMAL",
    }
    model["train"].append(row); protected["train"].append(truth)
    model["validation"].append(dict(row)); protected["validation"].append(dict(truth))
    assert not duplicate_report(model, protected)["passed"]
    assert not split_report(protected)["passed"]
    assert not entity_isolation_report(model)["passed"]


def test_development_loader_refuses_locked_test_before_file_access(tmp_path):
    with pytest.raises(LockedPartitionError):
        load_development_partition("locked_test", tmp_path / "does-not-exist")


def test_dataset_builder_contains_no_model_training_api():
    source = (Path(__file__).resolve().parents[1] / "self_ai" / "v3" / "builder.py").read_text(encoding="utf-8").lower()
    assert "model.fit(" not in source
    assert "trainer.train(" not in source
    assert '"training_performed": false' in source
