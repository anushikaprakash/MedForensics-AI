from __future__ import annotations

import ast
from copy import deepcopy
import json
import math
from pathlib import Path
import shutil
from types import SimpleNamespace
import subprocess
import sys

import numpy as np
import pytest

from self_ai.src.explainability.explanation import explain_validation_sample
from self_ai.src.explainability.model_bundle import BundleIntegrityError
from self_ai.src.explainability.validators import canonical_json_hash, sha256_file
from self_ai.src.inference.engine import MFAIInferenceEngine
from self_ai.src.inference.input_adapter import adapt_input
from self_ai.src.inference.integrity import parameter_state_hash
from self_ai.src.inference.result import verify_prediction_record_hash
from self_ai.src.inference.validators import (
    InferenceContextError,
    InferenceError,
    InferenceInputError,
    InferenceNumericalError,
)
from self_ai.src.preprocessing.artifact_io import write_json
from self_ai.src.preprocessing.feature_extractor import COUNT_FEATURES
from self_ai.src.preprocessing.normalizer import TrainOnlyMinMax


ROOT = Path(__file__).resolve().parents[1]
REPOSITORY_ROOT = ROOT.parent
BUNDLE_ROOT = ROOT / "models/model_v1_explainable_candidate"
CONFIG_PATH = ROOT / "config/inference_config_v1.json"
EXAMPLE_ROOT = ROOT / "examples/inference"
SOURCE_ROOT = ROOT / "src/inference"
FIXED_TIME = "2026-08-19T00:00:00.000Z"


def _fixture(number: int) -> dict:
    return json.loads((EXAMPLE_ROOT / f"example_{number:02d}.json").read_text(encoding="utf-8"))


def _copy_bundle(tmp_path: Path) -> Path:
    destination = tmp_path / "bundle"
    shutil.copytree(BUNDLE_ROOT, destination)
    return destination


def _rehash(bundle: Path, name: str) -> None:
    manifest_path = bundle / "artifact_hashes.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["sha256"][name] = sha256_file(bundle / name)
    write_json(manifest_path, manifest)


def _mutate_json(bundle: Path, name: str, mutator) -> None:
    path = bundle / name
    value = json.loads(path.read_text(encoding="utf-8"))
    mutator(value)
    write_json(path, value)
    _rehash(bundle, name)


def _validation_row() -> tuple[dict, dict]:
    row = json.loads(
        (ROOT / "data/validation/validation_v1.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()[0]
    )
    event = dict(row["observable"])
    event["source_event_id"] = row["provenance"]["source_event_id"]
    event["context_scope_id"] = row["provenance"]["scenario_instance_id"]
    return event, row


@pytest.fixture(scope="module")
def engine() -> MFAIInferenceEngine:
    return MFAIInferenceEngine.from_bundle(BUNDLE_ROOT, config_path=CONFIG_PATH)


@pytest.fixture(scope="module")
def benign_fixture() -> dict:
    return _fixture(1)


@pytest.fixture(scope="module")
def validation_case(engine):
    event, row = _validation_row()
    adapted, prepared, prediction = engine.compute_event(event, [])
    with np.load(ROOT / "data/processed/validation_matrix_v1.npz", allow_pickle=False) as data:
        stored = np.array(data["X"][0], copy=True)
        sample_id = str(data["sample_ids"][0])
    return event, row, adapted, prepared, prediction, stored, sample_id


@pytest.fixture(scope="module")
def result(engine, benign_fixture):
    return engine.predict_event(
        benign_fixture["event"], benign_fixture["prior_events"], prediction_time=FIXED_TIME
    )


def test_phase12_status_is_pass():
    assert "PHASE 12 STATUS: PASS" in (ROOT / "docs/AI_RESEARCH_LOG.md").read_text(
        encoding="utf-8"
    )


def test_phase12_explainable_bundle_exists():
    assert BUNDLE_ROOT.is_dir()


def test_phase12_bundle_integrity_passes(engine):
    assert engine.bundle.bundle_manifest["bundle_version"] == "1.0.0-phase12-explainable-bundle"
    assert engine.bundle.network.trained is True


def test_valid_bundle_loads_once(engine):
    assert engine.bundle_verification_count == 1


def test_predictions_reuse_verified_state(engine, benign_fixture):
    engine.predict_event(benign_fixture["event"], [], explain=False, prediction_time=FIXED_TIME)
    engine.predict_event(benign_fixture["event"], [], explain=False, prediction_time=FIXED_TIME)
    assert engine.bundle_verification_count == 1


def test_prediction_does_not_reread_verified_provenance_files(engine, benign_fixture, monkeypatch):
    import self_ai.src.inference.provenance as provenance_module

    monkeypatch.setattr(
        provenance_module,
        "sha256_file",
        lambda path: pytest.fail(f"unexpected per-prediction file read: {path}"),
    )
    assert engine.predict_event(benign_fixture["event"], [], explain=False)["prediction"]


def test_corrupted_weight_bundle_is_rejected(tmp_path):
    bundle = _copy_bundle(tmp_path)
    with (bundle / "weights.npz").open("ab") as stream:
        stream.write(b"corruption")
    with pytest.raises(BundleIntegrityError):
        MFAIInferenceEngine.from_bundle(bundle, config_path=CONFIG_PATH)


def test_missing_bundle_artifact_is_rejected(tmp_path):
    bundle = _copy_bundle(tmp_path)
    (bundle / "architecture.json").unlink()
    with pytest.raises(BundleIntegrityError):
        MFAIInferenceEngine.from_bundle(bundle, config_path=CONFIG_PATH)


@pytest.mark.parametrize(
    "name,mutator",
    [
        ("feature_schema.json", lambda value: value.__setitem__("feature_count", 39)),
        ("feature_order.json", lambda value: value["features"][0].__setitem__("name", "wrong")),
        ("preprocessing_state.json", lambda value: value.__setitem__("preprocessing_version", "wrong")),
        ("label_map.json", lambda value: value["labels"].pop()),
        ("architecture.json", lambda value: value.__setitem__("input_features", 41)),
        ("bundle_manifest.json", lambda value: value.__setitem__("bundle_version", "wrong")),
    ],
)
def test_rehashed_incompatible_bundle_artifact_is_rejected(tmp_path, name, mutator):
    bundle = _copy_bundle(tmp_path)
    _mutate_json(bundle, name, mutator)
    with pytest.raises(BundleIntegrityError):
        MFAIInferenceEngine.from_bundle(bundle, config_path=CONFIG_PATH)


def test_valid_normalized_event_is_accepted(engine, benign_fixture):
    assert engine.predict_event(benign_fixture["event"], [], explain=False)["prediction"]


@pytest.mark.parametrize("bad", [None, 1, 1.5, "event", [], (), object()])
def test_invalid_event_type_is_rejected(engine, bad):
    with pytest.raises(InferenceInputError):
        engine.predict_event(bad, [], explain=False)


@pytest.mark.parametrize("field", ["event_timestamp", "event_category", "severity", "description"])
def test_missing_required_event_field_is_rejected(engine, benign_fixture, field):
    event = deepcopy(benign_fixture["event"])
    event.pop(field)
    with pytest.raises(InferenceInputError):
        engine.predict_event(event, [], explain=False)


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), float("-inf")])
def test_nonfinite_input_value_is_rejected(engine, benign_fixture, bad):
    event = deepcopy(benign_fixture["event"])
    event["description"] = bad
    with pytest.raises(InferenceInputError):
        engine.predict_event(event, [], explain=False)


@pytest.mark.parametrize("category", ["authentication", "Malformed", "", None, 7])
def test_malformed_category_is_rejected(engine, benign_fixture, category):
    event = deepcopy(benign_fixture["event"])
    event["event_category"] = category
    with pytest.raises(InferenceInputError):
        engine.predict_event(event, [], explain=False)


@pytest.mark.parametrize("severity", ["Severe", "critical", "", None, 7])
def test_malformed_severity_is_rejected(engine, benign_fixture, severity):
    event = deepcopy(benign_fixture["event"])
    event["severity"] = severity
    with pytest.raises(InferenceInputError):
        engine.predict_event(event, [], explain=False)


@pytest.mark.parametrize("timestamp", [None, "", "2026-08-19", "not-a-date", "2026-08-19T10:00:00"])
def test_invalid_or_non_utc_timestamp_is_rejected(engine, benign_fixture, timestamp):
    event = deepcopy(benign_fixture["event"])
    event["event_timestamp"] = timestamp
    with pytest.raises(InferenceInputError):
        engine.predict_event(event, [], explain=False)


@pytest.mark.parametrize("ip", ["999.1.1.1", "not-an-ip", "10.0.0.1/24", 123])
def test_invalid_ip_is_rejected(engine, benign_fixture, ip):
    event = deepcopy(benign_fixture["event"])
    event["ip_address"] = ip
    with pytest.raises(InferenceInputError):
        engine.predict_event(event, [], explain=False)


def test_unknown_event_field_is_rejected(engine, benign_fixture):
    event = deepcopy(benign_fixture["event"])
    event["target"] = "NORMAL"
    with pytest.raises(InferenceInputError):
        engine.predict_event(event, [], explain=False)


def test_valid_prior_context_is_accepted(engine):
    payload = _fixture(2)
    _, prepared = engine.prepare_event(payload["event"], payload["prior_events"])
    assert prepared.raw_features["same_identity_auth_failures_15m"] == 2


def test_future_context_is_rejected(engine):
    payload = _fixture(2)
    context = deepcopy(payload["prior_events"])
    context[0]["event_timestamp"] = "2026-08-19T09:03:00Z"
    with pytest.raises(InferenceContextError):
        engine.predict_event(payload["event"], context, explain=False)


def test_context_free_zero_history_is_supported(engine, benign_fixture):
    _, prepared = engine.prepare_event(benign_fixture["event"], [])
    assert prepared.raw_features["same_identity_auth_failures_15m"] == 0
    assert prepared.raw_features["same_source_system_events_10m"] == 1


def test_inclusive_phase3_trailing_window_convention(engine):
    payload = _fixture(2)
    event = deepcopy(payload["event"])
    event["event_timestamp"] = "2026-08-19T10:00:00Z"
    event["source_event_id"] = "CURRENT"
    inside = deepcopy(payload["prior_events"][0])
    inside["event_timestamp"] = "2026-08-19T09:45:00Z"
    inside["source_event_id"] = "INSIDE"
    outside = deepcopy(payload["prior_events"][1])
    outside["event_timestamp"] = "2026-08-19T09:44:59Z"
    outside["source_event_id"] = "OUTSIDE"
    _, prepared = engine.prepare_event(event, [outside, inside])
    assert prepared.raw_features["same_identity_auth_failures_15m"] == 2


def test_equal_timestamp_context_is_allowed(engine):
    payload = _fixture(2)
    context = deepcopy(payload["prior_events"][:1])
    context[0]["event_timestamp"] = payload["event"]["event_timestamp"]
    _, prepared = engine.prepare_event(payload["event"], context)
    assert prepared.raw_features["same_identity_auth_failures_15m"] == 2


def test_cross_scope_context_is_rejected(engine):
    payload = _fixture(2)
    context = deepcopy(payload["prior_events"])
    context[0]["context_scope_id"] = "WRONG-SCOPE"
    with pytest.raises(InferenceContextError):
        engine.predict_event(payload["event"], context, explain=False)


@pytest.mark.parametrize("bad", [{}, "context", 4, {"event": "bad"}])
def test_unsupported_context_structure_is_rejected(engine, benign_fixture, bad):
    with pytest.raises(InferenceContextError):
        engine.predict_event(benign_fixture["event"], bad, explain=False)


def test_context_requires_explicit_scope(engine, benign_fixture):
    event = deepcopy(benign_fixture["event"])
    event["context_scope_id"] = None
    prior = deepcopy(benign_fixture["event"])
    prior["source_event_id"] = "PRIOR"
    prior["event_timestamp"] = "2026-08-19T07:59:00Z"
    with pytest.raises(InferenceContextError):
        engine.predict_event(event, [prior], explain=False)


def test_duplicate_context_event_is_rejected(engine):
    payload = _fixture(2)
    with pytest.raises(InferenceContextError):
        engine.predict_event(payload["event"], [payload["prior_events"][0]] * 2, explain=False)


def test_inference_feature_count_is_canonical(engine, validation_case):
    assert len(validation_case[3].processed_vector) == engine.bundle.feature_order["feature_count"] == 40


def test_inference_feature_order_is_exact(engine):
    schema = [item["name"] for item in engine.bundle.feature_schema["features"]]
    order = [item["name"] for item in engine.bundle.feature_order["features"]]
    assert schema == order


def test_known_event_raw_features_match_training_extractor(validation_case):
    assert validation_case[3].raw_features == validation_case[1]["features"]


def test_known_event_processed_vector_matches_phase4(validation_case):
    assert np.array_equal(validation_case[3].processed_vector, validation_case[5])
    assert float(np.max(np.abs(validation_case[3].processed_vector - validation_case[5]))) == 0.0


def test_saved_preprocessing_state_is_used(engine):
    assert engine.preprocessing.state == engine.bundle.preprocessing_state
    assert engine.preprocessing.state["fitted_on"] == "training partition only"


def test_preprocessing_fit_is_never_called(engine, benign_fixture, monkeypatch):
    monkeypatch.setattr(TrainOnlyMinMax, "fit", lambda *args, **kwargs: pytest.fail("fit called"))
    engine.prepare_event(benign_fixture["event"], [])


def test_preprocessing_state_remains_unchanged(engine, benign_fixture):
    before = engine.preprocessing.state_hash
    engine.predict_event(benign_fixture["event"], [], explain=True)
    assert engine.preprocessing.state_hash == before


def test_out_of_range_values_are_not_clipped(engine):
    payload = _fixture(3)
    event = deepcopy(payload["event"])
    event["event_timestamp"] = "2026-08-19T10:10:00Z"
    contexts = []
    for index in range(15):
        prior = deepcopy(payload["prior_events"][0])
        prior["source_event_id"] = f"NETWORK-{index:02d}"
        prior["event_timestamp"] = f"2026-08-19T10:0{index // 6}:{index % 6}0Z"
        prior["hostname"] = "synthetic-host-a"
        contexts.append(prior)
    _, prepared = engine.prepare_event(event, contexts)
    feature_names = [item["name"] for item in engine.bundle.feature_order["features"]]
    index = feature_names.index("same_ip_network_events_10m")
    assert prepared.processed_vector[index] > 1.0


def test_logits_shape_is_one_by_seven(validation_case):
    assert validation_case[4].logits.shape == (1, 7)


def test_probabilities_shape_is_one_by_seven(validation_case):
    assert validation_case[4].probabilities.shape == (1, 7)


def test_probabilities_are_finite(validation_case):
    assert np.isfinite(validation_case[4].probabilities).all()


def test_probabilities_sum_to_one(validation_case):
    assert validation_case[4].probabilities.sum() == pytest.approx(1.0, abs=1e-12)


def test_class_id_is_valid(validation_case):
    assert 0 <= validation_case[4].class_id < 7


def test_class_name_matches_label_map(engine, validation_case):
    assert engine.bundle.network.label_map.names[validation_case[4].class_id] == validation_case[4].class_name


def test_all_seven_scores_are_returned(engine, validation_case):
    assert list(validation_case[4].scores) == list(engine.bundle.network.label_map.names)


def test_softmax_is_not_described_as_truth_probability(result):
    assert "not guaranteed" in result["prediction"]["score_interpretation"]


def test_direct_and_engine_logits_match(engine, validation_case):
    direct = engine.bundle.network.forward(validation_case[5].reshape(1, -1))
    assert np.array_equal(direct.logits, validation_case[4].logits)


def test_direct_and_engine_probabilities_match(engine, validation_case):
    direct = engine.bundle.network.forward(validation_case[5].reshape(1, -1))
    assert np.array_equal(direct.probabilities, validation_case[4].probabilities)


def test_direct_and_engine_prediction_id_match(engine, validation_case):
    direct = engine.bundle.network.forward(validation_case[5].reshape(1, -1))
    assert int(np.argmax(direct.probabilities[0])) == validation_case[4].class_id


def test_explanation_is_generated_by_default(result):
    assert result["explanation"]["available"] is True


def test_explanation_class_matches_prediction(result):
    assert result["explanation"]["predicted_class_id"] == result["prediction"]["class_id"]
    assert result["explanation"]["predicted_class_name"] == result["prediction"]["class_name"]


def test_explanation_top_features_are_deterministic(engine, benign_fixture):
    first = engine.predict_event(benign_fixture["event"], [], prediction_time=FIXED_TIME)
    second = engine.predict_event(benign_fixture["event"], [], prediction_time=FIXED_TIME)
    assert first["explanation"] == second["explanation"]


def test_direct_phase12_explanation_matches_runtime(engine, validation_case):
    direct = explain_validation_sample(
        engine.bundle,
        validation_case[5],
        sample_identifier=validation_case[6],
        prediction_timestamp=FIXED_TIME,
        validation_index=0,
    )
    runtime = engine.predict_event(validation_case[0], [], prediction_time=FIXED_TIME)["explanation"]
    assert direct["explanation"]["top_positive_features"] == runtime["top_supporting_features"]
    assert direct["explanation"]["top_negative_features"] == runtime["top_opposing_features"]
    assert direct["explanation"]["top_occlusion_effects"] == runtime["top_occlusion_effects"]
    assert direct["explanation"]["occlusion_unavailable"] == runtime["occlusion_unavailable"]


def test_explanation_marks_investigator_assistance_only(result):
    assert result["explanation"]["investigator_assistance_only"] is True
    assert result["explanation"]["causal_claim"] is False


def test_explanation_can_be_explicitly_disabled(engine, benign_fixture):
    value = engine.predict_event(benign_fixture["event"], [], explain=False)
    assert value["explanation"]["available"] is False


@pytest.mark.parametrize(
    "field",
    [
        "prediction_id",
        "prediction_timestamp",
        "model_name",
        "model_version",
        "model_weight_hash",
        "bundle_name",
        "bundle_version",
        "bundle_manifest_hash",
        "architecture_version",
        "dataset_version",
        "dataset_manifest_hash",
        "feature_schema_version",
        "feature_schema_hash",
        "feature_order_version",
        "feature_order_hash",
        "preprocessing_version",
        "preprocessing_state_hash",
        "label_map_version",
        "label_map_hash",
        "training_manifest_hash",
        "selection_manifest_hash",
        "explanation_version",
        "inference_config_version",
        "inference_config_hash",
    ],
)
def test_complete_provenance_field_is_present(result, field):
    assert result["provenance"][field]


def test_weight_hash_is_correct(result):
    assert result["provenance"]["model_weight_hash"] == sha256_file(BUNDLE_ROOT / "weights.npz")


def test_input_event_hash_is_reproducible(engine, benign_fixture):
    first = engine.predict_event(benign_fixture["event"], [], explain=False, prediction_time=FIXED_TIME)
    second = engine.predict_event(benign_fixture["event"], [], explain=False, prediction_time=FIXED_TIME)
    assert first["integrity"]["input_event_hash"] == second["integrity"]["input_event_hash"]


def test_input_hash_excludes_prediction(engine, benign_fixture):
    adapted = adapt_input(benign_fixture["event"], [])
    assert adapted.input_event_hash == canonical_json_hash(adapted.event.observable_hash_material)


def test_prediction_record_hash_is_reproducible(engine, benign_fixture):
    first = engine.predict_event(benign_fixture["event"], [], prediction_time=FIXED_TIME)
    second = engine.predict_event(benign_fixture["event"], [], prediction_time=FIXED_TIME)
    assert first["integrity"]["prediction_record_hash"] == second["integrity"]["prediction_record_hash"]
    assert verify_prediction_record_hash(first)


def test_prediction_record_hash_detects_mutation(result):
    altered = deepcopy(result)
    altered["prediction"]["class_name"] = "ALTERED"
    assert verify_prediction_record_hash(altered) is False


@pytest.mark.parametrize("parameter_index,array_name", [(0, "weights"), (0, "biases"), (1, "weights"), (1, "biases"), (2, "weights"), (2, "biases")])
def test_model_parameters_are_unchanged(engine, benign_fixture, parameter_index, array_name):
    before = np.array(getattr(engine.bundle.network.parameters[parameter_index], array_name), copy=True)
    engine.predict_event(benign_fixture["event"], [], prediction_time=FIXED_TIME)
    assert np.array_equal(before, getattr(engine.bundle.network.parameters[parameter_index], array_name))


def test_model_parameter_state_hash_is_unchanged(engine, benign_fixture):
    before = parameter_state_hash(engine.bundle.network)
    engine.predict_event(benign_fixture["event"], [], prediction_time=FIXED_TIME)
    assert parameter_state_hash(engine.bundle.network) == before


def test_model_arrays_are_read_only(engine):
    assert all(
        not array.flags.writeable
        for parameter in engine.bundle.network.parameters
        for array in (parameter.weights, parameter.biases)
    )


def test_input_is_unchanged(engine):
    payload = _fixture(2)
    event, context = deepcopy(payload["event"]), deepcopy(payload["prior_events"])
    before_event, before_context = deepcopy(event), deepcopy(context)
    engine.predict_event(event, context, prediction_time=FIXED_TIME)
    assert event == before_event
    assert context == before_context


@pytest.mark.parametrize("field", ["prediction", "explanation"])
def test_repeated_inference_reproduces_structured_computation(engine, benign_fixture, field):
    first = engine.predict_event(benign_fixture["event"], [], prediction_time=FIXED_TIME)
    second = engine.predict_event(benign_fixture["event"], [], prediction_time=FIXED_TIME)
    assert first[field] == second[field]


@pytest.mark.parametrize("field", ["input_event_hash", "context_hash", "computation_contract_hash"])
def test_repeated_inference_reproduces_integrity_field(engine, benign_fixture, field):
    first = engine.predict_event(benign_fixture["event"], [], prediction_time=FIXED_TIME)
    second = engine.predict_event(benign_fixture["event"], [], prediction_time=FIXED_TIME)
    assert first["integrity"][field] == second["integrity"][field]


def test_invalid_input_never_silently_becomes_normal(engine, benign_fixture):
    event = deepcopy(benign_fixture["event"])
    event["event_category"] = "invalid"
    with pytest.raises(InferenceInputError):
        engine.predict_event(event, [], explain=False)


def test_integrity_failure_produces_no_prediction(tmp_path):
    bundle = _copy_bundle(tmp_path)
    (bundle / "weights.npz").write_bytes(b"invalid")
    with pytest.raises(BundleIntegrityError):
        MFAIInferenceEngine.from_bundle(bundle, config_path=CONFIG_PATH)


def test_numerical_failure_produces_no_prediction(engine, benign_fixture):
    original = engine.predictor.network
    fake = SimpleNamespace(
        architecture=original.architecture,
        label_map=original.label_map,
        parameters=original.parameters,
        forward=lambda values: SimpleNamespace(
            logits=np.full((1, 7), np.nan), probabilities=np.full((1, 7), 1.0 / 7.0)
        ),
    )
    engine.predictor.network = fake
    try:
        with pytest.raises(InferenceNumericalError):
            engine.predict_event(benign_fixture["event"], [], explain=False)
    finally:
        engine.predictor.network = original


def test_batch_inference_is_explicitly_disabled(engine):
    with pytest.raises(InferenceError):
        engine.predict_events([])


def _run_cli(input_path: Path, bundle_path: Path = BUNDLE_ROOT):
    return subprocess.run(
        [
            sys.executable,
            "-m",
            "self_ai.src.inference.engine",
            "--bundle",
            str(bundle_path),
            "--input",
            str(input_path),
            "--config",
            str(CONFIG_PATH),
        ],
        cwd=REPOSITORY_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )


def test_synthetic_fixture_cli_returns_structured_output():
    completed = _run_cli(EXAMPLE_ROOT / "example_01.json")
    assert completed.returncode == 0, completed.stderr
    value = json.loads(completed.stdout)
    assert value["schema_version"] == "1.0.0"
    assert verify_prediction_record_hash(value)


def test_cli_uses_verified_bundle(tmp_path):
    bundle = _copy_bundle(tmp_path)
    (bundle / "weights.npz").write_bytes(b"invalid")
    completed = _run_cli(EXAMPLE_ROOT / "example_01.json", bundle)
    assert completed.returncode == 2
    assert not completed.stdout.strip()


def test_cli_output_includes_safety_metadata():
    completed = _run_cli(EXAMPLE_ROOT / "example_01.json")
    value = json.loads(completed.stdout)
    assert value["safety"]["investigator_assistance_only"] is True
    assert value["safety"]["forensic_proof"] is False


def test_cli_refuses_fixture_not_marked_synthetic(tmp_path):
    payload = _fixture(1)
    payload["synthetic"] = False
    path = tmp_path / "fixture.json"
    write_json(path, payload)
    completed = _run_cli(path)
    assert completed.returncode == 2


def test_no_test_prediction_or_explanation_artifact_exists():
    forbidden = [
        path
        for path in ROOT.rglob("*")
        if path.is_file()
        and ("test_prediction" in path.name.lower() or "test_explanation" in path.name.lower())
    ]
    final_prediction = ROOT / "metrics/final_test_v1/final_test_predictions_v1.npz"
    access = ROOT / "release/test_access_log.json"
    completed = access.is_file() and json.loads(access.read_text(encoding="utf-8"))["evaluation_completed"]
    assert not forbidden or (completed and forbidden == [final_prediction])


@pytest.mark.parametrize("field", ["test_evaluated", "test_predictions_generated", "test_explanations_generated"])
def test_inference_diagnostic_keeps_locked_test_closed(field):
    diagnostic = json.loads((ROOT / "metrics/inference_v1_diagnostic.json").read_text(encoding="utf-8"))
    assert diagnostic[field] is False


def test_inference_source_never_opens_locked_test_artifacts():
    contents = "\n".join(path.read_text(encoding="utf-8") for path in SOURCE_ROOT.glob("*.py"))
    assert "test_matrix_v1.npz" not in contents
    assert "data/test" not in contents.replace("\\", "/")


@pytest.mark.parametrize("name", ["trainer", "optimizer", "backward"])
def test_inference_source_does_not_import_learning_modules(name):
    imports = set()
    for path in SOURCE_ROOT.glob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imports.update(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imports.add(node.module)
    assert not any(module.endswith(f".{name}") for module in imports)


def test_no_new_trained_weight_file_created():
    allowed = {
        ROOT / "models/model_v1_candidate/weights.npz",
        ROOT / "models/model_v1_optimized_candidate/weights.npz",
        ROOT / "models/model_v1_explainable_candidate/weights.npz",
    }
    phase13_locations = list(SOURCE_ROOT.rglob("*.npz")) + list(EXAMPLE_ROOT.rglob("*.npz"))
    assert not phase13_locations
    release_weights = {
        ROOT / "release/mfai_core_v1/weights.npz",
        ROOT / "release/mfai_core_v1/verified_inference_bundle/weights.npz",
    }
    v4_weights = {
        ROOT / "v4/candidates/lstm/weights.npz",
        ROOT / "v4/candidates/gru/weights.npz",
        ROOT / "v4/candidates/tcn/weights.npz",
        ROOT / "v4/candidates/transformer_encoder/weights.npz",
        ROOT / "v4/release_candidate/weights.npz",
        ROOT / "v4_1/candidates/domain_balanced_gru/weights.npz",
        ROOT / "v4_1/release_candidate/weights.npz",
            ROOT / "v4_2/candidates/cross_domain_hierarchical_gru/weights.npz",
            ROOT / "v4_2/release_candidate/weights.npz",
            ROOT / "final_mfai/release_candidate/weights.npz",
    }
    assert all(path in allowed or path in release_weights or path in v4_weights or "experiments" in path.parts or "baselines" in path.parts or "checkpoints" in path.parts or "data" in path.parts for path in ROOT.rglob("weights.npz"))


@pytest.mark.parametrize("prohibited", ["openai", "tensorflow", "keras", "torch", "sklearn", "transformers", "huggingface_hub"])
def test_no_prohibited_runtime_dependency_import(prohibited):
    imports = set()
    for path in SOURCE_ROOT.glob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imports.update(alias.name.split(".", 1)[0].lower() for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imports.add(node.module.split(".", 1)[0].lower())
    assert prohibited not in imports


def test_inference_source_has_no_network_client_import():
    contents = "\n".join(path.read_text(encoding="utf-8") for path in SOURCE_ROOT.glob("*.py"))
    for name in ("requests", "urllib.request", "httpx", "socket"):
        assert f"import {name}" not in contents


def test_inference_runs_with_local_numpy_and_our_network(engine):
    assert engine.bundle.network.__class__.__name__ == "MFAINetwork"
    assert engine.bundle.bundle_manifest["external_AI_required"] is False


@pytest.mark.parametrize("phase", range(1, 13))
def test_previous_phase_contract_remains_present(phase):
    assert list((ROOT / "tests").glob(f"test_phase{phase}_*.py"))


@pytest.mark.parametrize(
    "field,expected",
    [
        ("bundle_verified", True),
        ("feature_count", 40),
        ("label_count", 7),
        ("synthetic_examples_processed", 7),
        ("successful_predictions", 7),
        ("failed_predictions", 0),
        ("deterministic_computation_verified", True),
        ("model_parameters_unchanged", True),
        ("preprocessing_state_unchanged", True),
        ("training_performed", False),
        ("test_evaluated", False),
    ],
)
def test_diagnostic_records_actual_runtime_contract(field, expected):
    diagnostic = json.loads((ROOT / "metrics/inference_v1_diagnostic.json").read_text(encoding="utf-8"))
    assert diagnostic[field] == expected


def test_inference_manifest_exists():
    assert (ROOT / "metrics/inference_v1_manifest.json").is_file()


def test_inference_manifest_hashes_every_declared_artifact():
    manifest = json.loads(
        (ROOT / "metrics/inference_v1_manifest.json").read_text(encoding="utf-8")
    )
    assert len(manifest["artifact_hashes"]) >= 20
    for relative, expected in manifest["artifact_hashes"].items():
        assert sha256_file(ROOT / relative) == expected


@pytest.mark.parametrize("field", ["training_performed", "test_evaluated", "main_application_integrated"])
def test_inference_manifest_keeps_phase_boundaries(field):
    manifest = json.loads(
        (ROOT / "metrics/inference_v1_manifest.json").read_text(encoding="utf-8")
    )
    assert manifest[field] is False


def test_phase13_research_log_completion():
    log = (ROOT / "docs/AI_RESEARCH_LOG.md").read_text(encoding="utf-8")
    assert "PHASE 13 STATUS: PASS" in log
