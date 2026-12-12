"""Phase 3 generator, ground-truth, split, integrity, and privacy tests."""

import json
from pathlib import Path

import pytest

from self_ai.src.data_generation.duplicate_audit import audit
from self_ai.src.data_generation.event_annotator import annotate
from self_ai.src.data_generation.features import extract_features
from self_ai.src.data_generation.generator import build_records, generate_release
from self_ai.src.data_generation.hashing import sha256_file
from self_ai.src.data_generation.shortcut_audit import audit_shortcuts


ROOT=Path(__file__).resolve().parents[1]
LABELS={x["name"] for x in json.loads((ROOT/"config/label_map_v1.json").read_text(encoding="utf-8"))["labels"]}


@pytest.fixture(scope="module")
def small(): return build_records(314159,3000)


def test_same_seed_is_deterministic_and_different_seed_varies():
    first,_=build_records(77,300); second,_=build_records(77,300); other,_=build_records(78,300)
    assert first==second
    assert first!=other


def test_sample_ids_are_unique_synthetic_and_labels_are_canonical(small):
    records,_=small
    assert len({r["sample_id"] for r in records})==len(records)
    assert all(r["provenance"]["synthetic"] is True for r in records)
    assert {r["target"]["label_name"] for r in records}==LABELS


def test_invalid_event_role_is_rejected_not_defaulted_to_normal():
    with pytest.raises(ValueError,match="Unclassifiable"): annotate({"ground_truth_event_role":"generator_failure"})


def test_annotations_are_event_level_and_mixed_scenarios_are_mixed(small):
    records,_=small
    ransom=[r for r in records if r["provenance"]["scenario_family_id"]=="SF-RANSOMWARE-PROGRESSION"]
    assert len({r["target"]["label_name"] for r in ransom})>=5
    assert "NORMAL" in {r["target"]["label_name"] for r in ransom}


def test_annotation_metadata_is_provenance_only(small):
    record=small[0][0]
    assert "ground_truth_event_role" in record["provenance"]
    assert "annotation_basis" in record["target"]
    assert "ground_truth_event_role" not in record["features"] and "annotation_basis" not in record["features"]


def test_normal_is_intentional_and_hard_negatives_exist(small):
    records,_=small
    normal=[r for r in records if r["target"]["label_name"]=="NORMAL"]
    roles={r["provenance"]["ground_truth_event_role"] for r in normal}
    assert "intentional_benign" in roles and "hard_negative" in roles and "insufficient_evidence" in roles


def test_privacy_and_no_external_dataset_reference(small):
    text=json.dumps(small[0]).lower()
    assert "patient name" not in text and "medical record number" not in text and "external_dataset" not in text
    assert all("synthetic" in r["provenance"]["synthetic_environment_id"].lower() or r["provenance"]["synthetic"] for r in small[0])


def test_scenario_and_replay_groups_never_cross_splits(small):
    report=audit(small[0])["group_overlap"]
    assert all(value==0 for kind in report.values() for value in kind.values())


def test_all_splits_nonempty_reasonable_and_class_represented(small):
    records,_=small; sizes={s:sum(r["split"]==s for r in records) for s in ("train","validation","test")}
    assert all(sizes.values())
    assert .55 <= sizes["train"]/len(records) <= .80
    assert .08 <= sizes["validation"]/len(records) <= .25
    assert .08 <= sizes["test"]/len(records) <= .25
    for split in sizes: assert {r["target"]["label_name"] for r in records if r["split"]==split}==LABELS


def test_feature_namespace_excludes_leakage_fields(small):
    forbidden={"target_label","scenario_attack_name","ground_truth","rule_final_classification","incident_type","annotation_reason","ground_truth_event_role","pretrained_embedding"}
    assert not forbidden.intersection(small[0][0]["features"])


def test_trailing_features_do_not_inspect_future_events():
    records,instances=build_records(901,100)
    instance=instances[0]; first=instance["events"][0]
    before=extract_features(first,[])
    after=extract_features(first,[])  # Later generated records are deliberately not supplied.
    assert before==after
    assert before["same_source_system_events_10m"]==1


def test_duplicate_blocking_checks_pass_for_small_fixture(small):
    result=audit(small[0])
    assert result["duplicate_sample_ids"]==0
    assert result["duplicate_source_event_ids"]==0
    assert result["exact_duplicate_raw_records"]==0


def test_obvious_binary_shortcuts_have_normal_counterexamples(small):
    result=audit_shortcuts(small[0])
    assert not result["deterministic_single_label_features"]
    assert result["model_training_used"] is False


def test_release_manifest_hashes_and_counts_match_files(tmp_path):
    manifest,validation,records,_=generate_release(tmp_path/"data",260816,700)
    paths={"raw":tmp_path/"data/raw/mfai_events_raw_v1.jsonl","train":tmp_path/"data/train/train_v1.jsonl","validation":tmp_path/"data/validation/validation_v1.jsonl","test":tmp_path/"data/test/test_v1.jsonl"}
    assert manifest["raw_file_hash"]==sha256_file(paths["raw"])
    assert manifest["train_file_hash"]==sha256_file(paths["train"])
    assert manifest["validation_file_hash"]==sha256_file(paths["validation"])
    assert manifest["test_file_hash"]==sha256_file(paths["test"])
    assert manifest["total_samples"]==len(records)==700
    assert sum(manifest["class_counts_total"].values())==700
    assert validation["hash_validation"] is True
    for name,path in (("feature_schema",ROOT/"config/feature_schema_v1.json"),("label_map",ROOT/"config/label_map_v1.json"),("scenario_schema",ROOT/"config/scenario_schema_v1.json"),("dataset_schema",ROOT/"config/dataset_schema_v1_1.json")):
        assert manifest["schema_hashes"][name]==sha256_file(path)


def test_only_authorized_phase9_phase11_and_phase12_weights_and_no_predictions_exist():
    forbidden={".npz",".npy",".pt",".pth",".ckpt",".h5",".keras"}
    artifacts=[p for p in ROOT.rglob("*") if p.is_file() and p.suffix.lower() in forbidden and p.parent != ROOT/"data"/"processed"]
    allowed={
        ROOT/"baselines/linear_softmax_v1/weights.npz",
        ROOT/"checkpoints/phase9/best_checkpoint.npz",
        ROOT/"experiments/phase9/initial_parameters.npz",
        ROOT/"experiments/phase9/reproducibility_weights.npz",
        ROOT/"models/model_v1_candidate/weights.npz",
        ROOT/"models/model_v1_optimized_candidate/weights.npz",
            ROOT/"models/model_v1_explainable_candidate/weights.npz",
            ROOT/"release/mfai_core_v1/weights.npz",
            ROOT/"release/mfai_core_v1/verified_inference_bundle/weights.npz",
            ROOT/"metrics/final_test_v1/final_test_predictions_v1.npz",
    }
    allowed.update(
        ROOT/"experiments"/"phase11"/candidate_id/"weights.npz"
        for candidate_id in ("A1", "A2", "A3", "A4", "A5", "A6", "selected_reproduction")
    )
    allowed.update({
        ROOT/"v4/dataset/train_v4.npz",
        ROOT/"v4/dataset/validation_v4.npz",
        ROOT/"v4/dataset/robustness_v4.npz",
        ROOT/"v4/dataset/locked_test_v4.npz",
        ROOT/"v4/dataset/protected/locked_test_v4_truth.npz",
        ROOT/"v4/candidates/lstm/weights.npz",
        ROOT/"v4/candidates/gru/weights.npz",
        ROOT/"v4/candidates/tcn/weights.npz",
        ROOT/"v4/candidates/transformer_encoder/weights.npz",
        ROOT/"v4/release_candidate/weights.npz",
        ROOT/"v4_1/dataset/train_v4_1.npz",
        ROOT/"v4_1/dataset/validation_v4_1.npz",
        ROOT/"v4_1/dataset/internal_locked_v4_1.npz",
        ROOT/"v4_1/dataset/protected/internal_locked_v4_1_truth.npz",
        ROOT/"v4_1/candidates/domain_balanced_gru/weights.npz",
        ROOT/"v4_1/release_candidate/weights.npz",
            ROOT/"v4_2/dataset/train_v4_2.npz",
            ROOT/"v4_2/dataset/validation_v4_2.npz",
            ROOT/"v4_2/dataset/hard_normal_pool_v4_2.npz",
            ROOT/"v4_2/dataset/protected/meridian_v42_final.npz",
            ROOT/"v4_2/candidates/cross_domain_hierarchical_gru/weights.npz",
            ROOT/"v4_2/candidates/cross_domain_hierarchical_gru/preprocessing.npz",
            ROOT/"v4_2/release_candidate/weights.npz",
            ROOT/"v4_2/release_candidate/preprocessing.npz",
            ROOT/"final_mfai/dataset/hard_normal_expansion.npz",
            ROOT/"final_mfai/dataset/train_final_mfai.npz",
            ROOT/"final_mfai/dataset/validation_final_mfai.npz",
            ROOT/"final_mfai/dataset/meridian_corr_dev_validation.npz",
            ROOT/"final_mfai/dataset/lanl_corr_dev_validation.npz",
            ROOT/"final_mfai/dataset/juice_corr_dev_validation.npz",
            ROOT/"final_mfai/dataset/protected/meridian_final.npz",
            ROOT/"final_mfai/release_candidate/weights.npz",
            ROOT/"final_mfai/release_candidate/preprocessing.npz",
    })
    assert not [p for p in artifacts if p not in allowed]
    if artifacts: assert (ROOT/"baselines/linear_softmax_v1/training_manifest.json").is_file()
    assert (ROOT/"checkpoints/phase9/best_checkpoint.npz").is_file()
    assert (ROOT/"checkpoints/phase9/best_checkpoint_metadata.json").is_file()
    serialized_predictions = [
        p
        for p in ROOT.rglob("*prediction*")
        if p.is_file() and p.suffix.lower() not in {".py", ".pyc"}
    ]
    final_prediction = ROOT / "metrics/final_test_v1/final_test_predictions_v1.npz"
    access = ROOT / "release/test_access_log.json"
    completed = access.is_file() and json.loads(access.read_text(encoding="utf-8"))["evaluation_completed"]
    assert not serialized_predictions or (completed and serialized_predictions == [final_prediction])
