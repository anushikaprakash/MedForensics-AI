"""Phase 11 controlled experiment configuration, orchestration, and artifact tests."""

from __future__ import annotations

import ast
import inspect
import json
from pathlib import Path

import numpy as np
import pytest

from self_ai.src.data_generation.hashing import sha256_file
from self_ai.src.experiments.config import (
    build_architecture,
    load_experiment_config,
    validate_architecture,
    validate_experiment_config,
)
from self_ai.src.experiments.phase11_runner import _train_one
from self_ai.src.experiments.selection import select_candidate
from self_ai.src.neural_network.architecture import count_parameters
from self_ai.src.training.artifact_io import verify_candidate_hash_manifest


ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "config/phase11_experiments_v1.json"
SOURCE = ROOT / "src/experiments"
EXPERIMENT_ROOT = ROOT / "experiments/phase11"
REFERENCE_ROOT = ROOT / "models/model_v1_candidate"
PROMOTED_ROOT = ROOT / "models/model_v1_optimized_candidate"


@pytest.fixture(scope="module")
def experiment_config():
    return load_experiment_config(CONFIG_PATH)


@pytest.fixture()
def selection_policy(experiment_config):
    return experiment_config["selection_policy"]


def _selection_row(candidate_id, f1, loss, parameters):
    return {
        "candidate_id": candidate_id,
        "validation_macro_f1": f1,
        "validation_loss": loss,
        "total_parameters": parameters,
    }


# Phase gate
def test_phase10_status_is_pass():
    assert "PHASE 10 STATUS: PASS" in (ROOT / "docs/AI_RESEARCH_LOG.md").read_text(encoding="utf-8")


def test_reference_candidate_exists():
    assert (REFERENCE_ROOT / "weights.npz").is_file()


def test_reference_candidate_hashes_validate():
    assert all(verify_candidate_hash_manifest(REFERENCE_ROOT).values())


# Experiment configuration
def test_experiment_config_exists_before_execution():
    assert CONFIG_PATH.is_file()


def test_experiment_config_is_frozen(experiment_config):
    assert experiment_config["frozen_before_training"] is True


def test_candidate_ids_are_unique(experiment_config):
    ids = [item["candidate_id"] for item in experiment_config["candidates"]]
    assert len(ids) == len(set(ids))


def test_candidate_count_is_within_limit(experiment_config):
    assert len(experiment_config["candidates"]) == 6
    assert len(experiment_config["candidates"]) <= experiment_config["new_candidate_limit"] <= 6


@pytest.mark.parametrize("candidate_id", ["A1", "A2", "A3", "A4", "A5", "A6"])
def test_every_candidate_defines_architecture_and_training(experiment_config, candidate_id):
    candidate = next(item for item in experiment_config["candidates"] if item["candidate_id"] == candidate_id)
    assert len(candidate["architecture"]) == 4
    assert candidate["learning_rate"] > 0
    assert candidate["batch_size"] > 0
    assert candidate["maximum_epochs"] == 300
    assert candidate["patience"] == 30


def test_selection_rule_exists(experiment_config):
    assert experiment_config["selection_policy"]["primary_metric"] == "validation_macro_f1"


def test_practical_tolerance_exists(experiment_config):
    assert experiment_config["selection_policy"]["practical_f1_tolerance"] == 0.002


def test_final_metrics_absent_from_selection_rule(experiment_config):
    policy_text = json.dumps(experiment_config["selection_policy"]).lower()
    assert "test_" not in policy_text.replace("test_metric_in_selection", "")
    assert experiment_config["selection_policy"]["test_metric_in_selection"] is False


# Isolation
def test_new_candidate_training_does_not_load_reference_weights():
    source = inspect.getsource(_train_one)
    assert "load_parameter_file" not in source
    assert "model_v1_candidate" not in source


def test_new_candidate_training_does_not_load_another_candidate():
    source = inspect.getsource(_train_one)
    assert "weights.npz" not in source.split("train_network", 1)[0]


def test_each_candidate_starts_from_fresh_random_initialization():
    source = inspect.getsource(_train_one)
    assert "MFAINetwork.from_architecture" in source


def test_baseline_weights_are_never_used():
    source = "\n".join(path.read_text(encoding="utf-8").lower() for path in SOURCE.glob("*.py"))
    assert "linear_softmax_v1/weights" not in source
    assert "majority_v1" not in source


@pytest.mark.parametrize("flag", ["warm_start_allowed", "transfer_learning_allowed", "baseline_weights_allowed"])
def test_transfer_and_weight_reuse_are_disabled(experiment_config, flag):
    assert experiment_config[flag] is False


# Dataset fairness
@pytest.mark.parametrize("field", ["train_matrix_hash", "validation_matrix_hash", "preprocessing_state_hash", "feature_order_hash"])
def test_every_candidate_uses_same_frozen_data_control(experiment_config, field):
    assert isinstance(experiment_config["common_controls"][field], str)
    assert len(experiment_config["common_controls"][field]) == 64


def test_same_preprocessing_state_used(experiment_config):
    assert sha256_file(ROOT / "data/processed/preprocessing_state_v1.json") == experiment_config["common_controls"]["preprocessing_state_hash"]


def test_same_feature_order_used(experiment_config):
    assert sha256_file(ROOT / "data/processed/feature_order_v1.json") == experiment_config["common_controls"]["feature_order_hash"]


def test_same_labels_used(experiment_config):
    assert experiment_config["common_controls"]["label_map_version"] == "1.0.0"


@pytest.mark.parametrize("seed_field", ["initialization_seed", "shuffle_seed"])
def test_seed_policy_is_common(experiment_config, seed_field):
    values = {item[seed_field] for item in experiment_config["candidates"]}
    assert values == {260816}


# Candidate architecture
@pytest.mark.parametrize("candidate_id", ["A1", "A2", "A3", "A4", "A5", "A6"])
def test_candidate_architecture_has_canonical_edges(experiment_config, candidate_id):
    candidate = next(item for item in experiment_config["candidates"] if item["candidate_id"] == candidate_id)
    architecture = build_architecture(candidate)
    assert architecture.input_features == 40
    assert architecture.output_classes == 7


@pytest.mark.parametrize("candidate_id, expected", [("A1", 1959), ("A2", 1959), ("A3", 3319), ("A4", 1375), ("A5", 1959), ("A6", 1959)])
def test_parameter_counts_are_computed_correctly(experiment_config, candidate_id, expected):
    candidate = next(item for item in experiment_config["candidates"] if item["candidate_id"] == candidate_id)
    assert count_parameters(build_architecture(candidate)).total == expected


@pytest.mark.parametrize("widths", [[39, 24, 12, 7], [40, 24, 12, 8], [40, 24, 7], [40, 0, 12, 7]])
def test_invalid_architecture_is_rejected(widths):
    with pytest.raises(ValueError):
        validate_architecture(widths)


# Training orchestration
def test_candidates_use_verified_phase9_trainer():
    source = (SOURCE / "phase11_runner.py").read_text(encoding="utf-8")
    assert "from self_ai.src.training.trainer import train_network" in source


def test_candidate_training_records_finiteness_checks():
    source = inspect.getsource(_train_one)
    assert "all_gradients_finite" in source
    assert "all_parameters_finite" in source


def test_candidate_training_uses_early_stopping_result():
    source = inspect.getsource(_train_one)
    assert "best_epoch" in source and "stopping_epoch" in source


# Selection fixtures
def test_primary_metric_selection_correct(selection_policy):
    rows = [_selection_row("A0", 0.98, 0.1, 100), _selection_row("A1", 1.0, 0.2, 200)]
    assert select_candidate(rows, selection_policy)[0]["candidate_id"] == "A1"


def test_practical_tolerance_prefers_simpler_model(selection_policy):
    rows = [_selection_row("A0", 1.0, 0.01, 1959), _selection_row("A4", 0.999, 0.02, 1375)]
    assert select_candidate(rows, selection_policy)[0]["candidate_id"] == "A4"


def test_outside_practical_tolerance_preserves_higher_f1(selection_policy):
    rows = [_selection_row("A0", 1.0, 0.01, 1959), _selection_row("A4", 0.997, 0.005, 1375)]
    assert select_candidate(rows, selection_policy)[0]["candidate_id"] == "A0"


def test_validation_loss_breaks_same_complexity_tie(selection_policy):
    rows = [_selection_row("A1", 1.0, 0.02, 1959), _selection_row("A2", 1.0, 0.01, 1959)]
    assert select_candidate(rows, selection_policy)[0]["candidate_id"] == "A2"


def test_stable_id_is_final_tie_breaker(selection_policy):
    rows = [_selection_row("A2", 1.0, 0.01, 1959), _selection_row("A1", 1.0, 0.01, 1959)]
    assert select_candidate(rows, selection_policy)[0]["candidate_id"] == "A1"


def test_selection_decision_is_validation_only(selection_policy):
    rows = [_selection_row("A0", 1.0, 0.01, 1959)]
    assert select_candidate(rows, selection_policy)[1]["selected_using_validation_only"] is True


# Error-analysis and class-metric contract
def test_runner_invokes_candidate_diagnostics():
    assert "candidate_diagnostics(" in inspect.getsource(_train_one)


def test_metrics_contract_requires_all_seven_classes():
    source = (SOURCE / "analysis.py").read_text(encoding="utf-8")
    assert "per_class" in source and "confusion_matrix" in source


# Locked partition
def test_experiment_runner_has_no_locked_matrix_path():
    source = (SOURCE / "phase11_runner.py").read_text(encoding="utf-8").lower()
    assert "test_matrix_v1" not in source and "data/test" not in source


def test_experiment_runner_has_no_locked_array_names():
    source = (SOURCE / "phase11_runner.py").read_text(encoding="utf-8").lower()
    assert "x_test" not in source and "y_test" not in source


def test_no_final_prediction_artifact_name_is_declared():
    source = "\n".join(path.read_text(encoding="utf-8").lower() for path in SOURCE.glob("*.py"))
    assert "test_predictions" not in source


def test_experiment_config_keeps_final_partition_locked(experiment_config):
    assert experiment_config["test_evaluated"] is False


# Compliance source checks
@pytest.mark.parametrize("package", ["sklearn", "tensorflow", "keras", "torch", "jax", "optuna", "ray", "transformers", "openai"])
def test_no_prohibited_framework_or_search_import(package):
    found = []
    for path in SOURCE.glob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                roots = [alias.name.split(".", 1)[0] for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                roots = [node.module.split(".", 1)[0]]
            else:
                roots = []
            found.extend(root for root in roots if root == package)
    assert not found


@pytest.mark.parametrize("flag", ["pretrained_model_used", "pretrained_weights_used", "external_AI_used", "external_dataset_used", "real_patient_data_used", "automated_hyperparameter_search_used"])
def test_prohibited_capability_is_disabled(experiment_config, flag):
    assert experiment_config[flag] is False


def test_no_automated_search_dependency_added():
    requirements = (ROOT / "requirements.txt").read_text(encoding="utf-8").lower()
    assert not any(name in requirements for name in ("optuna", "ray", "tensorflow", "keras", "torch", "jax", "sklearn"))


# Previous phases
@pytest.mark.parametrize("phase, path", [
    (1, "docs/SELF_AI_SPECIFICATION.md"),
    (2, "config/feature_schema_v1.json"),
    (3, "data/dataset_manifest.json"),
    (4, "data/processed/processed_manifest_v1.json"),
    (5, "baselines/linear_softmax_v1/weights.npz"),
    (6, "docs/NEURAL_NETWORK_MATHEMATICAL_FOUNDATION.md"),
    (7, "docs/NEURAL_NETWORK_FORWARD_PROPAGATION.md"),
    (8, "docs/BACKPROPAGATION_MATHEMATICS.md"),
    (9, "docs/MFAI_FIRST_TRAINING_REPORT_V1.md"),
    (10, "docs/MFAI_VALIDATION_EVALUATION_REPORT_V1.md"),
])
def test_previous_phase_contract_remains_present(phase, path):
    assert phase in range(1, 11)
    assert (ROOT / path).is_file()


# Recorded real experiment acceptance (excluded before actual Phase 11 execution)
def test_recorded_experiment_manifest_exists():
    assert (EXPERIMENT_ROOT / "experiment_manifest.json").is_file()


def test_recorded_experiment_config_hash_matches():
    manifest = json.loads((EXPERIMENT_ROOT / "experiment_manifest.json").read_text(encoding="utf-8"))
    assert manifest["predeclared_candidate_config_hash"] == sha256_file(CONFIG_PATH)


@pytest.mark.parametrize("candidate_id", ["A1", "A2", "A3", "A4", "A5", "A6"])
def test_recorded_candidate_artifacts_are_complete(candidate_id):
    required = {"weights.npz", "config.json", "training_history.json", "metrics.json", "reproducibility_core.json", "artifact_hashes.json"}
    assert required == {path.name for path in (EXPERIMENT_ROOT / candidate_id).iterdir() if path.is_file()}


@pytest.mark.parametrize("candidate_id", ["A1", "A2", "A3", "A4", "A5", "A6"])
def test_recorded_candidate_hashes_verify(candidate_id):
    root = EXPERIMENT_ROOT / candidate_id
    manifest = json.loads((root / "artifact_hashes.json").read_text(encoding="utf-8"))
    assert all(sha256_file(root / name) == digest for name, digest in manifest["sha256"].items())


@pytest.mark.parametrize("candidate_id", ["A1", "A2", "A3", "A4", "A5", "A6"])
def test_recorded_candidate_history_weights_and_metrics_are_finite(candidate_id):
    root = EXPERIMENT_ROOT / candidate_id
    history = json.loads((root / "training_history.json").read_text(encoding="utf-8"))["records"]
    metrics = json.loads((root / "metrics.json").read_text(encoding="utf-8"))
    with np.load(root / "weights.npz", allow_pickle=False) as artifact:
        assert all(np.isfinite(artifact[name]).all() for name in artifact.files)
    assert history and all(np.isfinite(item["training_loss"]) and np.isfinite(item["validation_loss"]) for item in history)
    assert np.isfinite(metrics["validation_loss"])
    assert len(metrics["per_class"]) == 7


def test_recorded_manifest_keeps_final_partition_locked():
    manifest = json.loads((EXPERIMENT_ROOT / "experiment_manifest.json").read_text(encoding="utf-8"))
    assert manifest["test_evaluated"] is False


def test_no_final_metric_or_prediction_artifact_exists():
    files = [path.name.lower() for path in EXPERIMENT_ROOT.rglob("*") if path.is_file()]
    assert not any("test_metric" in name or "test_prediction" in name for name in files)


def test_promoted_model_matches_selected_candidate():
    experiment = json.loads((EXPERIMENT_ROOT / "experiment_manifest.json").read_text(encoding="utf-8"))
    model = json.loads((PROMOTED_ROOT / "model_config.json").read_text(encoding="utf-8"))
    assert model["source_candidate_id"] == experiment["selected_candidate_id"]
    assert sha256_file(PROMOTED_ROOT / "weights.npz") == experiment["promotion"]["weight_hash"]


def test_promoted_artifact_hashes_verify():
    manifest = json.loads((PROMOTED_ROOT / "artifact_hashes.json").read_text(encoding="utf-8"))
    assert all(sha256_file(PROMOTED_ROOT / name) == digest for name, digest in manifest["sha256"].items())


def test_selection_manifest_identifies_exact_source_candidate():
    selection = json.loads((PROMOTED_ROOT / "selection_manifest.json").read_text(encoding="utf-8"))
    model = json.loads((PROMOTED_ROOT / "model_config.json").read_text(encoding="utf-8"))
    assert selection["selected_candidate_id"] == model["source_candidate_id"]
    assert selection["selected_using_validation_only"] is True


def test_original_candidate_remains_unchanged():
    manifest = json.loads((EXPERIMENT_ROOT / "experiment_manifest.json").read_text(encoding="utf-8"))
    assert manifest["reference_modified"] is False
    assert manifest["reference_weight_hash_before"] == manifest["reference_weight_hash_after"] == sha256_file(REFERENCE_ROOT / "weights.npz")


@pytest.mark.parametrize("field", ["training_history_identical", "best_epoch_identical", "stopping_epoch_identical", "weights_identical", "validation_predictions_identical", "validation_metrics_identical", "artifact_hashes_identical"])
def test_selected_candidate_reproducibility(field):
    value = json.loads((EXPERIMENT_ROOT / "selected_reproducibility.json").read_text(encoding="utf-8"))
    assert value[field] is True


@pytest.mark.parametrize("name", ["validation_macro_f1_by_candidate.png", "validation_accuracy_by_candidate.png", "validation_loss_by_candidate.png", "parameter_count_vs_macro_f1.png", "per_class_f1_comparison.png"])
def test_recorded_plot_exists(name):
    path = EXPERIMENT_ROOT / name
    assert path.is_file() and path.stat().st_size > 0


def test_phase11_report_exists_with_required_sections():
    report = (ROOT / "docs/MFAI_PHASE11_EXPERIMENT_REPORT_V1.md").read_text(encoding="utf-8")
    assert all(f"## {number}." in report for number in range(1, 16))
    assert "How I can explain Phase 11 to my professor" in report


def test_phase11_research_log_records_pass():
    assert "PHASE 11 STATUS: PASS" in (ROOT / "docs/AI_RESEARCH_LOG.md").read_text(encoding="utf-8")
