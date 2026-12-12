"""Phase 2 machine-readable specification and leakage-boundary tests."""

import ast
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config"
DOCS = ROOT / "docs"
SCHEMA_FILES = ("feature_schema_v1.json", "label_map_v1.json", "scenario_schema_v1.json", "dataset_schema_v1.json")
PHASE2_DOCS = ("DATASET_SPECIFICATION.md", "FEATURE_ENGINEERING_SPEC.md", "LABEL_DEFINITIONS.md", "DATA_LEAKAGE_POLICY.md")
EXPECTED_LABELS = ["NORMAL", "AUTHENTICATION_ANOMALY", "NETWORK_ANOMALY", "SUSPICIOUS_EHR_ACCESS", "FILE_RANSOMWARE_ACTIVITY", "MEDICAL_DEVICE_CONFIGURATION_ACTIVITY", "SYSTEM_AVAILABILITY_INCIDENT"]
PROHIBITED_FEATURE_TERMS = {"target_label", "label_id", "label_name", "ground_truth", "expected_class", "expected_findings", "rule_id", "rule_based_final_classification", "scenario_id", "scenario_code", "scenario_name", "incident_type", "attack_name", "filename", "pretrained_embedding"}
ARTIFACT_SUFFIXES = {".npz", ".npy", ".pt", ".pth", ".ckpt", ".h5", ".keras"}
DATASET_SUFFIXES = {".csv", ".tsv", ".jsonl", ".ndjson", ".parquet"}
FORBIDDEN_IMPORT_ROOTS = {"openai", "transformers", "sentence_transformers", "tensorflow_hub", "torch", "sklearn"}


def load(name):
    return json.loads((CONFIG / name).read_text(encoding="utf-8"))


def test_all_phase2_schema_and_document_files_exist():
    assert all((CONFIG / name).is_file() for name in SCHEMA_FILES)
    assert all((DOCS / name).is_file() and (DOCS / name).stat().st_size for name in PHASE2_DOCS)


def test_all_schema_json_files_parse_as_objects():
    assert all(isinstance(load(name), dict) for name in SCHEMA_FILES)


def test_feature_names_orders_and_required_metadata_are_valid():
    schema = load("feature_schema_v1.json")
    features = schema["features"]
    names = [item["name"] for item in features]
    orders = [item["order"] for item in features]
    required = {"name", "order", "type", "source", "original_data_type", "transformed_data_type", "transform", "expected_range", "missing_policy", "binary", "leakage_risk", "rationale"}
    assert schema["feature_count"] == len(features)
    assert 20 <= len(features) <= 40
    assert len(names) == len(set(names))
    assert len(orders) == len(set(orders))
    assert orders == list(range(1, len(features) + 1))
    assert all(required <= item.keys() for item in features)


def test_exact_label_set_and_ids_are_canonical():
    labels = load("label_map_v1.json")["labels"]
    assert [item["id"] for item in labels] == list(range(7))
    assert [item["name"] for item in labels] == EXPECTED_LABELS
    assert len({item["id"] for item in labels}) == 7


def test_scenario_definitions_are_groupable_and_cover_labels():
    schema = load("scenario_schema_v1.json")
    families = schema["families"]
    assert schema["split_unit"] == "scenario_instance_id"
    assert len(families) >= 7
    assert len({item["id"] for item in families}) == len(families)
    assert {label for item in families for label in item["possible_labels"]} == set(EXPECTED_LABELS)
    assert all(item["allowed_splits"] == ["train", "validation", "test"] for item in families)


def test_dataset_schema_separates_features_target_and_provenance():
    schema = load("dataset_schema_v1.json")
    properties = schema["properties"]
    expected = {"sample_id", "features", "target", "provenance", "split", "versions"}
    assert expected <= properties.keys()
    assert set(schema["required"]) == expected
    assert "label_name" in properties["target"]["properties"]
    assert "scenario_instance_id" in properties["provenance"]["properties"]
    assert "Only features" in schema["separation_invariant"]


def test_prohibited_metadata_and_targets_are_not_features():
    features = load("feature_schema_v1.json")["features"]
    names = {item["name"].lower() for item in features}
    sources = " ".join(item["source"].lower() for item in features)
    assert not names.intersection(PROHIBITED_FEATURE_TERMS)
    for forbidden in ("ground_truth", "expected_findings", "rule_id", "scenario_code", "incident_type", "pretrained_embedding"):
        assert forbidden not in sources


def test_leakage_policy_contains_required_controls():
    policy = (DOCS / "DATA_LEAKAGE_POLICY.md").read_text(encoding="utf-8").lower()
    for phrase in ("scenario-grouped", "training data only", "final test", "target labels", "ground-truth", "rule-engine", "normalization", "duplicate", "metadata versus input"):
        assert phrase in policy


def test_dataset_is_absent_before_phase3_or_is_a_valid_manifested_release():
    files = [path for path in (ROOT / "data").rglob("*") if path.is_file()]
    generated = [path for path in files if path.suffix.lower() in DATASET_SUFFIXES or path.name == "dataset_manifest.json"]
    if not generated:
        return
    manifest_path = ROOT / "data" / "dataset_manifest.json"
    assert manifest_path.is_file(), f"Unmanifested generated dataset artifacts: {generated}"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["synthetic_only"] is True
    assert manifest["external_dataset_used"] is False
    assert manifest["contains_real_patient_data"] is False
    assert manifest["total_samples"] == sum(manifest["class_counts_total"].values())


def test_only_authorized_baseline_phase9_phase11_and_phase12_weight_artifacts_exist():
    artifacts = [path for path in ROOT.rglob("*") if path.is_file() and path.suffix.lower() in ARTIFACT_SUFFIXES and path.parent != ROOT / "data" / "processed"]
    allowed = {
        ROOT / "baselines/linear_softmax_v1/weights.npz",
        ROOT / "checkpoints/phase9/best_checkpoint.npz",
        ROOT / "experiments/phase9/initial_parameters.npz",
        ROOT / "experiments/phase9/reproducibility_weights.npz",
        ROOT / "models/model_v1_candidate/weights.npz",
        ROOT / "models/model_v1_optimized_candidate/weights.npz",
            ROOT / "models/model_v1_explainable_candidate/weights.npz",
            ROOT / "release/mfai_core_v1/weights.npz",
            ROOT / "release/mfai_core_v1/verified_inference_bundle/weights.npz",
            ROOT / "metrics/final_test_v1/final_test_predictions_v1.npz",
    }
    allowed.update(
        ROOT / "experiments" / "phase11" / candidate_id / "weights.npz"
        for candidate_id in ("A1", "A2", "A3", "A4", "A5", "A6", "selected_reproduction")
    )
    allowed.update({
        ROOT / "v4/dataset/train_v4.npz",
        ROOT / "v4/dataset/validation_v4.npz",
        ROOT / "v4/dataset/robustness_v4.npz",
        ROOT / "v4/dataset/locked_test_v4.npz",
        ROOT / "v4/dataset/protected/locked_test_v4_truth.npz",
        ROOT / "v4/candidates/lstm/weights.npz",
        ROOT / "v4/candidates/gru/weights.npz",
        ROOT / "v4/candidates/tcn/weights.npz",
        ROOT / "v4/candidates/transformer_encoder/weights.npz",
        ROOT / "v4/release_candidate/weights.npz",
        ROOT / "v4_1/dataset/train_v4_1.npz",
        ROOT / "v4_1/dataset/validation_v4_1.npz",
        ROOT / "v4_1/dataset/internal_locked_v4_1.npz",
        ROOT / "v4_1/dataset/protected/internal_locked_v4_1_truth.npz",
        ROOT / "v4_1/candidates/domain_balanced_gru/weights.npz",
        ROOT / "v4_1/release_candidate/weights.npz",
            ROOT / "v4_2/dataset/train_v4_2.npz",
            ROOT / "v4_2/dataset/validation_v4_2.npz",
            ROOT / "v4_2/dataset/hard_normal_pool_v4_2.npz",
            ROOT / "v4_2/dataset/protected/meridian_v42_final.npz",
            ROOT / "v4_2/candidates/cross_domain_hierarchical_gru/weights.npz",
            ROOT / "v4_2/candidates/cross_domain_hierarchical_gru/preprocessing.npz",
            ROOT / "v4_2/release_candidate/weights.npz",
            ROOT / "v4_2/release_candidate/preprocessing.npz",
            ROOT / "final_mfai/dataset/hard_normal_expansion.npz",
            ROOT / "final_mfai/dataset/train_final_mfai.npz",
            ROOT / "final_mfai/dataset/validation_final_mfai.npz",
            ROOT / "final_mfai/dataset/meridian_corr_dev_validation.npz",
            ROOT / "final_mfai/dataset/lanl_corr_dev_validation.npz",
            ROOT / "final_mfai/dataset/juice_corr_dev_validation.npz",
            ROOT / "final_mfai/dataset/protected/meridian_final.npz",
            ROOT / "final_mfai/release_candidate/weights.npz",
            ROOT / "final_mfai/release_candidate/preprocessing.npz",
    })
    checkpoint_files = [path for path in (ROOT / "checkpoints").rglob("*") if path.is_file() and path.name != ".gitkeep"]
    assert not [path for path in artifacts if path not in allowed]
    if artifacts:
        assert (ROOT / "baselines/linear_softmax_v1/training_manifest.json").is_file()
    assert {path.relative_to(ROOT).as_posix() for path in checkpoint_files} == {
        "checkpoints/phase9/best_checkpoint.npz",
        "checkpoints/phase9/best_checkpoint_metadata.json",
    }


def test_no_external_ai_dependency_or_import_was_introduced():
    dependencies = [path for path in ROOT.rglob("*") if path.is_file() and (path.name.startswith("requirements") or path.name in {"pyproject.toml", "Pipfile", "poetry.lock"})]
    assert not [path for path in dependencies if path != ROOT / "requirements.txt"]
    if dependencies:
        requirements = (ROOT / "requirements.txt").read_text(encoding="utf-8").lower()
        assert "numpy==" in requirements and "matplotlib==" in requirements
        assert not any(name in requirements for name in FORBIDDEN_IMPORT_ROOTS)
    found = []
    for path in ROOT.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                roots = [alias.name.split(".", 1)[0] for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                roots = [node.module.split(".", 1)[0]]
            else:
                continue
            found.extend(root for root in roots if root in FORBIDDEN_IMPORT_ROOTS)
    assert not found


def test_schemas_contain_no_fabricated_generation_statistics_or_hashes():
    feature_text = (CONFIG / "feature_schema_v1.json").read_text(encoding="utf-8").lower()
    for field in ("training_mean", "training_std", "training_min", "training_max"):
        assert field not in feature_text
    manifest_path = ROOT / "data" / "dataset_manifest.json"
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        assert manifest["total_samples"] > 0
        for key in ("raw_file_hash", "train_file_hash", "validation_file_hash", "test_file_hash"):
            assert len(manifest[key]) == 64 and all(character in "0123456789abcdef" for character in manifest[key])
