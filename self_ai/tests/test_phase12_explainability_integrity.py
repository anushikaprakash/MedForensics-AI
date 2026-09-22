from __future__ import annotations

import ast
import json
from pathlib import Path
import shutil
import uuid

import numpy as np
import pytest

from self_ai.src.explainability.attribution import (
    display_strengths,
    ranking_agreement,
    top_absolute_entities,
    top_signed_features,
)
from self_ai.src.explainability.explanation import explain_validation_sample
from self_ai.src.explainability.gradient_x_input import gradient_x_input
from self_ai.src.explainability.input_gradient import input_gradient
from self_ai.src.explainability.integrity import run_corruption_checks
from self_ai.src.explainability.model_bundle import (
    BUNDLE_VERSION,
    REQUIRED_FILES,
    BundleIntegrityError,
    load_verified_bundle,
)
from self_ai.src.explainability.occlusion import (
    build_feature_groups,
    grouped_occlusion_effects,
    individual_reference_values,
    occlusion_effects,
)
from self_ai.src.explainability.provenance import (
    attach_prediction_record_hash,
    deterministic_prediction_id,
    verify_prediction_record_hash,
)
from self_ai.src.explainability.validators import (
    canonical_json_hash,
    parameter_snapshots,
    sha256_file,
)
from self_ai.src.evaluation.validators import load_matrix
from self_ai.src.neural_network.architecture import DenseLayerSpec, NeuralArchitecture
from self_ai.src.neural_network.network import MFAINetwork
from self_ai.src.neural_network.parameters import DenseParameters
from self_ai.src.neural_network.prediction import CanonicalLabelMap
from self_ai.src.preprocessing.artifact_io import write_deterministic_npz, write_json


ROOT = Path(__file__).resolve().parents[1]
REPOSITORY_ROOT = ROOT.parent
BUNDLE_ROOT = ROOT / "models/model_v1_explainable_candidate"
SOURCE_ROOT = ROOT / "src/explainability"
CONFIG_PATH = ROOT / "config/explanation_config_v1.json"
PHASE11_SOURCE = ROOT / "models/model_v1_optimized_candidate"


@pytest.fixture(scope="module")
def bundle():
    return load_verified_bundle(BUNDLE_ROOT)


@pytest.fixture(scope="module")
def validation_sample(bundle):
    manifest = bundle.processed_manifest
    matrix = load_matrix(
        ROOT / "data/processed/validation_matrix_v1.npz",
        int(manifest["validation_sample_count"]),
        int(manifest["feature_count"]),
    )
    return matrix["X"][0], str(matrix["sample_ids"][0])


@pytest.fixture(scope="module")
def explanation(bundle, validation_sample):
    sample, sample_id = validation_sample
    return explain_validation_sample(
        bundle,
        sample,
        sample_identifier=sample_id,
        prediction_timestamp=bundle.explanation_config["frozen_at_utc"],
        validation_index=0,
    )


@pytest.fixture(scope="module")
def linear_network():
    architecture = NeuralArchitecture(
        "fixture",
        "fixture-v1",
        2,
        2,
        (DenseLayerSpec("dense_output", 2, 2, None),),
        "float64",
        "fixture-v1",
        "fixture-v1",
    )
    parameters = (
        DenseParameters(
            np.asarray([[0.5, 1.0], [-2.0, 0.25]]),
            np.asarray([0.1, -0.2]),
            2,
            2,
            "dense_output",
        ),
    )
    return MFAINetwork(
        architecture,
        parameters,
        initialization_seed=0,
        label_map=CanonicalLabelMap("fixture-v1", ("C0", "C1")),
    )


def _copy_bundle(tmp_path: Path) -> Path:
    destination = tmp_path / "bundle"
    shutil.copytree(BUNDLE_ROOT, destination)
    return destination


def _rehash(bundle_root: Path, name: str) -> None:
    path = bundle_root / "artifact_hashes.json"
    value = json.loads(path.read_text(encoding="utf-8"))
    value["sha256"][name] = sha256_file(bundle_root / name)
    write_json(path, value)


def _rewrite_weights(bundle_root: Path, mutation) -> None:
    path = bundle_root / "weights.npz"
    with np.load(path, allow_pickle=False) as artifact:
        arrays = {name: np.array(artifact[name], copy=True) for name in artifact.files}
    mutation(arrays)
    write_deterministic_npz(path, arrays)
    _rehash(bundle_root, "weights.npz")


def test_phase11_status_is_pass():
    log = (ROOT / "docs/AI_RESEARCH_LOG.md").read_text(encoding="utf-8")
    assert "PHASE 11 STATUS: PASS" in log


def test_selected_candidate_exists_and_is_a4():
    selection = json.loads((PHASE11_SOURCE / "selection_manifest.json").read_text(encoding="utf-8"))
    assert selection["selected_candidate_id"] == "A4"
    assert (PHASE11_SOURCE / "weights.npz").is_file()


@pytest.mark.parametrize("name", [
    "README.md", "model_config.json", "selection_manifest.json", "training_history.json",
    "training_manifest.json", "validation_metrics.json", "weights.npz",
])
def test_phase11_selected_candidate_hashes_verify(name):
    hashes = json.loads((PHASE11_SOURCE / "artifact_hashes.json").read_text(encoding="utf-8"))["sha256"]
    assert sha256_file(PHASE11_SOURCE / name) == hashes[name]


def test_explanation_config_was_frozen_before_audit():
    config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    assert config["frozen_before_validation_audit"] is True
    assert config["training_allowed"] is False
    assert config["parameter_updates_allowed"] is False
    assert config["test_evaluation_allowed"] is False


def test_linear_input_gradient_exact(linear_network):
    actual = input_gradient(linear_network, np.asarray([2.0, -3.0]), 0)
    assert np.array_equal(actual, np.asarray([0.5, -2.0]))


def test_input_gradient_shape_matches_single_input(linear_network):
    assert input_gradient(linear_network, [2.0, -3.0], 0).shape == (2,)


def test_input_gradient_batch_contract(linear_network):
    values = input_gradient(linear_network, [[2.0, -3.0], [1.0, 4.0]], [0, 1])
    assert values.shape == (2, 2)
    assert np.array_equal(values[0], [0.5, -2.0])
    assert np.array_equal(values[1], [1.0, 0.25])


def test_input_gradient_is_finite(linear_network):
    assert np.isfinite(input_gradient(linear_network, [2.0, -3.0], 0)).all()


@pytest.mark.parametrize("bad", [[[1.0]], [1.0, 2.0, 3.0], [np.nan, 1.0]])
def test_input_gradient_rejects_invalid_input_contract(linear_network, bad):
    with pytest.raises(ValueError):
        input_gradient(linear_network, bad, 0)


@pytest.mark.parametrize("bad", [-1, 2, [0, 1]])
def test_input_gradient_rejects_invalid_class_contract(linear_network, bad):
    with pytest.raises(ValueError):
        input_gradient(linear_network, [2.0, -3.0], bad)


def test_gradient_x_input_fixture_exact():
    assert np.array_equal(
        gradient_x_input([2.0, -3.0], [0.5, -2.0]), np.asarray([1.0, 6.0])
    )


def test_gradient_x_input_sign_is_preserved():
    assert np.array_equal(gradient_x_input([2.0, 3.0], [0.5, -2.0]), [1.0, -6.0])


def test_gradient_x_input_shape_is_preserved():
    values = np.ones((2, 3))
    assert gradient_x_input(values, -values).shape == values.shape


def test_gradient_x_input_is_finite():
    assert np.isfinite(gradient_x_input([1.0, 2.0], [3.0, 4.0])).all()


@pytest.mark.parametrize("left,right", [([1.0], [1.0, 2.0]), ([np.inf], [1.0]), ([1.0], [np.nan])])
def test_gradient_x_input_rejects_invalid_operands(left, right):
    with pytest.raises(ValueError):
        gradient_x_input(left, right)


def test_occlusion_fixture_exact(linear_network):
    result = occlusion_effects(linear_network, [2.0, -3.0], 0, {0: 0.0})
    assert result["original_score"] == pytest.approx(7.1)
    assert result["effects"][0]["ablated_score"] == pytest.approx(6.1)
    assert result["effects"][0]["effect"] == pytest.approx(1.0)


def test_occlusion_does_not_modify_input(linear_network):
    sample = np.asarray([2.0, -3.0])
    before = sample.copy()
    occlusion_effects(linear_network, sample, 0, {0: 0.0})
    assert np.array_equal(sample, before)


def test_occlusion_does_not_modify_parameters(linear_network):
    before = parameter_snapshots(linear_network)
    occlusion_effects(linear_network, [2.0, -3.0], 0, {0: 0.0})
    after = parameter_snapshots(linear_network)
    assert all(np.array_equal(a, b) for a, b in zip(before, after, strict=True))


@pytest.mark.parametrize("references", [{0: np.nan}, {3: 0.0}, {0: True}])
def test_occlusion_rejects_invalid_reference(linear_network, references):
    with pytest.raises(ValueError):
        occlusion_effects(linear_network, [2.0, -3.0], 0, references)


def test_grouped_occlusion_is_deterministic(linear_network):
    groups = build_feature_groups(
        ["x0", "x1"],
        [{"name": "pair", "features": ["x0", "x1"], "occlusion_suitable": True,
          "reference_values": [0.0, 0.0], "reference_interpretation": "fixture"}],
    )
    first = grouped_occlusion_effects(linear_network, [2.0, -3.0], 0, groups)
    second = grouped_occlusion_effects(linear_network, [2.0, -3.0], 0, groups)
    assert first == second


@pytest.mark.parametrize("group_name,members", [
    ("hour", ["hour_sin", "hour_cos"]),
    ("weekday", ["weekday_sin", "weekday_cos"]),
    ("category", ["category_authentication", "category_other"]),
    ("severity", ["severity_informational", "severity_unknown"]),
])
def test_required_feature_groups_are_recognized(bundle, group_name, members):
    feature_names = [item["name"] for item in bundle.feature_order["features"]]
    groups = build_feature_groups(feature_names, bundle.explanation_config["feature_groups"])
    group = next(item for item in groups if item.name == group_name)
    assert set(members).issubset(group.feature_names)


def test_category_group_is_not_fabricated_for_occlusion(bundle):
    groups = build_feature_groups(
        [item["name"] for item in bundle.feature_order["features"]],
        bundle.explanation_config["feature_groups"],
    )
    category = next(group for group in groups if group.name == "category")
    assert category.occlusion_suitable is False
    assert category.reference_values is None


@pytest.mark.parametrize("definitions", [
    [{"name": "x", "features": ["a", "missing"], "occlusion_suitable": True,
      "reference_values": [0, 0], "reference_interpretation": "bad"}],
    [{"name": "x", "features": ["a", "a"], "occlusion_suitable": True,
      "reference_values": [0, 0], "reference_interpretation": "bad"}],
    [{"name": "x", "features": ["a"], "occlusion_suitable": True,
      "reference_values": [0, 1], "reference_interpretation": "bad"}],
    [{"name": "x", "features": ["a"], "occlusion_suitable": False,
      "reference_values": [0], "reference_interpretation": "bad"}],
])
def test_invalid_group_definitions_are_rejected(definitions):
    with pytest.raises(ValueError):
        build_feature_groups(["a", "b"], definitions)


def test_individual_occlusion_excludes_all_group_members(bundle):
    names = [item["name"] for item in bundle.feature_order["features"]]
    groups = build_feature_groups(names, bundle.explanation_config["feature_groups"])
    references = individual_reference_values(names, bundle.preprocessing_state, groups)
    grouped_indices = {index for group in groups for index in group.indices}
    assert not grouped_indices.intersection(references)


def test_display_strengths_sum_to_one():
    assert display_strengths([1.0, -2.0, 3.0]).sum() == pytest.approx(1.0)


def test_display_strengths_are_not_signed():
    assert np.array_equal(display_strengths([1.0, -1.0]), [0.5, 0.5])


def test_top_signed_selection_is_stable():
    descriptions = {"a": "A", "b": "B", "c": "C"}
    first = top_signed_features(["a", "b", "c"], [1.0, 1.0, -1.0], descriptions, positive_k=2, negative_k=1)
    second = top_signed_features(["a", "b", "c"], [1.0, 1.0, -1.0], descriptions, positive_k=2, negative_k=1)
    assert first == second
    assert [item["feature"] for item in first["top_positive_features"]] == ["a", "b"]


def test_ranking_agreement_fixture():
    result = ranking_agreement(["a", "b", "c"], ["b", "c", "d"])
    assert result["overlap_count"] == 2
    assert result["jaccard_similarity"] == pytest.approx(0.5)


def test_absolute_entity_ranking_is_deterministic():
    assert top_absolute_entities({"b": -2.0, "a": 2.0, "c": 1.0}, 2) == ["a", "b"]


def test_prediction_uses_canonical_label_map(bundle, explanation):
    labels = [item["name"] for item in bundle.label_map["labels"]]
    assert explanation["prediction"]["class_name"] in labels


@pytest.mark.parametrize("field", [
    "prediction_id", "prediction_timestamp", "model_name", "model_version",
    "model_weight_hash", "architecture_version", "training_manifest_hash",
    "dataset_version", "dataset_manifest_hash", "feature_schema_version",
    "feature_schema_hash", "feature_order_version", "feature_order_hash",
    "preprocessing_version", "preprocessing_state_hash", "label_map_version",
    "label_map_hash", "explanation_method_version",
])
def test_explanation_contains_complete_provenance(explanation, field):
    assert explanation["provenance"][field]


def test_explanation_safety_contract(explanation):
    assert explanation["safety"]["investigator_assistance_only"] is True
    assert explanation["safety"]["forensic_proof"] is False
    assert explanation["safety"]["causal_explanation"] is False


def test_top_k_limits_are_frozen(bundle, explanation):
    assert len(explanation["explanation"]["top_positive_features"]) <= bundle.explanation_config["top_k_positive"]
    assert len(explanation["explanation"]["top_negative_features"]) <= bundle.explanation_config["top_k_negative"]


def test_feature_descriptions_are_static_local_mapping(bundle, explanation):
    mapping = bundle.explanation_config["feature_descriptions"]
    for item in explanation["explanation"]["top_positive_features"] + explanation["explanation"]["top_negative_features"]:
        assert item["description"] == mapping[item["feature"]]


def test_explanation_is_deterministic(bundle, validation_sample, explanation):
    sample, sample_id = validation_sample
    repeated = explain_validation_sample(
        bundle, sample, sample_identifier=sample_id,
        prediction_timestamp=bundle.explanation_config["frozen_at_utc"], validation_index=0,
    )
    assert repeated == explanation


def test_prediction_id_is_uuid_and_does_not_require_target(bundle):
    value = deterministic_prediction_id(
        model_weight_hash=bundle.bundle_manifest["weight_hash"],
        dataset_split="validation", sample_identifier="synthetic-1",
        explanation_version=bundle.explanation_config["explanation_version"],
    )
    assert str(uuid.UUID(value)) == value


def test_prediction_record_hash_is_reproducible():
    record = {"b": 2, "a": [1, 3]}
    first = attach_prediction_record_hash(record)
    second = attach_prediction_record_hash({"a": [1, 3], "b": 2})
    assert first["prediction_record_hash"] == second["prediction_record_hash"]
    assert verify_prediction_record_hash(first)
    assert canonical_json_hash(record) == first["prediction_record_hash"]


def test_prediction_record_detects_mutation(explanation):
    altered = json.loads(json.dumps(explanation))
    altered["prediction"]["class_id"] += 1
    assert not verify_prediction_record_hash(altered)


@pytest.mark.parametrize("name", sorted(REQUIRED_FILES))
def test_complete_bundle_contains_every_required_file(name):
    assert (BUNDLE_ROOT / name).is_file()


def test_complete_valid_bundle_loads(bundle):
    assert bundle.bundle_manifest["bundle_version"] == BUNDLE_VERSION
    assert bundle.network.trained is True


@pytest.mark.parametrize("name", sorted(REQUIRED_FILES - {"artifact_hashes.json"}))
def test_every_recorded_bundle_hash_matches(bundle, name):
    assert sha256_file(BUNDLE_ROOT / name) == bundle.artifact_hashes["sha256"][name]


def test_missing_required_bundle_file_is_rejected(tmp_path):
    copy = _copy_bundle(tmp_path)
    (copy / "label_map.json").unlink()
    with pytest.raises(BundleIntegrityError):
        load_verified_bundle(copy)


@pytest.mark.parametrize("check", [
    "valid_bundle_accepted", "corrupted_weights_rejected", "corrupted_architecture_rejected",
    "corrupted_feature_schema_rejected", "corrupted_feature_order_rejected",
    "corrupted_preprocessing_rejected", "corrupted_label_map_rejected", "passed",
])
def test_temporary_corruption_checks_pass(check):
    results = run_corruption_checks(BUNDLE_ROOT)
    assert results[check] is True


@pytest.mark.parametrize("name,mutator", [
    ("architecture.json", lambda value: value.__setitem__("input_features", 41)),
    ("feature_schema.json", lambda value: value.__setitem__("feature_count", 39)),
    ("feature_order.json", lambda value: value["features"][0].__setitem__("name", "wrong")),
    ("preprocessing_state.json", lambda value: value.__setitem__("preprocessing_version", "wrong")),
    ("label_map.json", lambda value: value["labels"].pop()),
])
def test_rehashed_semantic_corruption_is_rejected(tmp_path, name, mutator):
    copy = _copy_bundle(tmp_path)
    value = json.loads((copy / name).read_text(encoding="utf-8"))
    mutator(value)
    write_json(copy / name, value)
    _rehash(copy, name)
    with pytest.raises(BundleIntegrityError):
        load_verified_bundle(copy)


@pytest.mark.parametrize("field,value", [("input_features", 41), ("output_classes", 8)])
def test_incompatible_architecture_width_is_rejected(tmp_path, field, value):
    copy = _copy_bundle(tmp_path)
    config = json.loads((copy / "architecture.json").read_text(encoding="utf-8"))
    config[field] = value
    write_json(copy / "architecture.json", config)
    _rehash(copy, "architecture.json")
    with pytest.raises(BundleIntegrityError):
        load_verified_bundle(copy)


@pytest.mark.parametrize("bad", [np.nan, np.inf])
def test_nonfinite_weights_are_rejected_even_with_updated_hash(tmp_path, bad):
    copy = _copy_bundle(tmp_path)
    def mutate(arrays):
        arrays[sorted(arrays)[0]].flat[0] = bad
    _rewrite_weights(copy, mutate)
    with pytest.raises(BundleIntegrityError):
        load_verified_bundle(copy)


@pytest.mark.parametrize("parameter_index,array_name", [
    (0, "weights"), (0, "biases"), (1, "weights"), (1, "biases"),
    (2, "weights"), (2, "biases"),
])
def test_explanation_does_not_modify_any_parameter(bundle, validation_sample, parameter_index, array_name):
    sample, sample_id = validation_sample
    before = np.array(getattr(bundle.network.parameters[parameter_index], array_name), copy=True)
    explain_validation_sample(
        bundle, sample, sample_identifier=sample_id,
        prediction_timestamp=bundle.explanation_config["frozen_at_utc"], validation_index=0,
    )
    assert np.array_equal(before, getattr(bundle.network.parameters[parameter_index], array_name))


def test_explanation_does_not_modify_input(bundle, validation_sample):
    sample, sample_id = validation_sample
    before = sample.copy()
    explain_validation_sample(
        bundle, sample, sample_identifier=sample_id,
        prediction_timestamp=bundle.explanation_config["frozen_at_utc"], validation_index=0,
    )
    assert np.array_equal(sample, before)


def test_explanation_audit_artifacts_are_validation_only_if_present():
    root = ROOT / "metrics/explanations_v1"
    if not root.exists():
        pytest.skip("validation audit artifacts are generated after the unit gate")
    for path in root.glob("*.json"):
        value = json.loads(path.read_text(encoding="utf-8"))
        assert value["dataset_split"] == "validation"
        assert value["synthetic"] is True


def test_no_test_explanation_or_prediction_artifact_exists():
    forbidden = [
        path for path in ROOT.rglob("*")
        if path.is_file() and ("test_explanation" in path.name.lower() or "test_prediction" in path.name.lower())
    ]
    final_prediction = ROOT / "metrics/final_test_v1/final_test_predictions_v1.npz"
    access = ROOT / "release/test_access_log.json"
    completed = access.is_file() and json.loads(access.read_text(encoding="utf-8"))["evaluation_completed"]
    assert not forbidden or (completed and forbidden == [final_prediction])


def test_phase12_manifest_locks_test_if_present():
    path = ROOT / "metrics/explainability_v1_manifest.json"
    if not path.exists():
        pytest.skip("audit manifest is generated after the unit gate")
    value = json.loads(path.read_text(encoding="utf-8"))
    assert value["test_evaluated"] is False
    assert value["test_predictions_generated"] is False
    assert value["test_explanations_generated"] is False


def test_phase12_source_does_not_import_training_or_optimizers():
    prohibited = {"self_ai.src.training.trainer", "self_ai.src.training.optimizer"}
    found = []
    for path in SOURCE_ROOT.glob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module in prohibited:
                found.append((path.name, node.module))
            elif isinstance(node, ast.Import):
                found.extend((path.name, alias.name) for alias in node.names if alias.name in prohibited)
    assert not found


def test_selected_weight_hash_unchanged():
    expected = "00707600dc979450ce63a2faead606bb5f10f18a0a5e33b0c74d40975f3603e4"
    assert sha256_file(PHASE11_SOURCE / "weights.npz") == expected
    assert sha256_file(BUNDLE_ROOT / "weights.npz") == expected


@pytest.mark.parametrize("prohibited", ["shap", "lime", "captum", "tensorflow", "torch", "sklearn", "openai"])
def test_no_prohibited_explanation_dependency_import(prohibited):
    imports = set()
    for path in SOURCE_ROOT.glob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imports.update(alias.name.split(".", 1)[0].lower() for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imports.add(node.module.split(".", 1)[0].lower())
    assert prohibited not in imports


@pytest.mark.parametrize("phase", range(1, 12))
def test_previous_phase_test_contract_remains_present(phase):
    assert list((ROOT / "tests").glob(f"test_phase{phase}_*.py"))


def test_phase12_research_log_completion():
    log = (ROOT / "docs/AI_RESEARCH_LOG.md").read_text(encoding="utf-8")
    assert "PHASE 12 STATUS: PASS" in log
