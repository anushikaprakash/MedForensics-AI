"""Frozen Phase 11 configuration validation and architecture construction."""

from __future__ import annotations

from dataclasses import replace
import json
from pathlib import Path

from self_ai.src.neural_network.architecture import DenseLayerSpec, NeuralArchitecture
from self_ai.src.training.training_config import TrainingConfig, load_training_config


REQUIRED_CANDIDATE_FIELDS = {
    "candidate_id", "architecture", "learning_rate", "batch_size", "maximum_epochs",
    "patience", "minimum_delta", "initialization_seed", "shuffle_seed", "controlled_change",
}


def load_experiment_config(path: str | Path) -> dict:
    value = json.loads(Path(path).read_text(encoding="utf-8"))
    validate_experiment_config(value)
    return value


def validate_architecture(widths) -> tuple[int, int, int, int]:
    if not isinstance(widths, list) or len(widths) != 4:
        raise ValueError("Phase 11 architecture must contain four widths")
    if any(isinstance(value, bool) or not isinstance(value, int) or value <= 0 for value in widths):
        raise ValueError("architecture widths must be positive integers")
    if widths[0] != 40 or widths[-1] != 7:
        raise ValueError("architecture must preserve canonical 40 inputs and 7 outputs")
    return tuple(widths)


def validate_experiment_config(config: dict) -> None:
    if not isinstance(config, dict) or config.get("frozen_before_training") is not True:
        raise ValueError("Phase 11 configuration must be frozen before training")
    candidates = config.get("candidates")
    limit = config.get("new_candidate_limit")
    if not isinstance(candidates, list) or not candidates or len(candidates) > limit or limit > 6:
        raise ValueError("Phase 11 must contain one through six new candidates")
    ids = [item.get("candidate_id") for item in candidates]
    if len(ids) != len(set(ids)) or any(not isinstance(value, str) or not value for value in ids):
        raise ValueError("candidate IDs must be unique non-empty strings")
    if "A0" in ids:
        raise ValueError("A0 is the preserved reference, not a new candidate")
    for candidate in candidates:
        if set(candidate) != REQUIRED_CANDIDATE_FIELDS:
            raise ValueError(f"candidate fields do not match the frozen contract: {candidate}")
        validate_architecture(candidate["architecture"])
        for field in ("batch_size", "maximum_epochs", "patience"):
            if isinstance(candidate[field], bool) or not isinstance(candidate[field], int) or candidate[field] <= 0:
                raise ValueError(f"{field} must be a positive integer")
        for field in ("learning_rate", "minimum_delta"):
            if isinstance(candidate[field], bool) or not isinstance(candidate[field], (int, float)) or candidate[field] <= 0:
                raise ValueError(f"{field} must be positive")
        for field in ("initialization_seed", "shuffle_seed"):
            if isinstance(candidate[field], bool) or not isinstance(candidate[field], int) or candidate[field] < 0:
                raise ValueError(f"{field} must be a non-negative integer")
    validate_architecture(config["reference_candidate"]["architecture"])
    policy = config.get("selection_policy", {})
    if policy.get("primary_metric") != "validation_macro_f1":
        raise ValueError("selection must use validation macro F1 as the primary metric")
    if policy.get("tie_breaker_metric") != "validation_loss":
        raise ValueError("selection must use validation loss as the numerical tie-breaker")
    tolerance = policy.get("practical_f1_tolerance")
    if not isinstance(tolerance, (int, float)) or tolerance < 0:
        raise ValueError("practical F1 tolerance must be non-negative")
    if policy.get("test_metric_in_selection") is not False:
        raise ValueError("locked final metrics cannot participate in selection")
    prohibited_true = (
        "warm_start_allowed", "transfer_learning_allowed", "baseline_weights_allowed",
        "post_hoc_candidates_allowed", "test_evaluated", "pretrained_model_used",
        "pretrained_weights_used", "external_AI_used", "external_dataset_used",
        "real_patient_data_used", "automated_hyperparameter_search_used",
    )
    if any(config.get(name) is not False for name in prohibited_true):
        raise ValueError("a prohibited Phase 11 capability is enabled")
    if config.get("all_candidates_start_from_random_initialization") is not True:
        raise ValueError("every candidate must begin with fresh random parameters")


def build_architecture(candidate: dict) -> NeuralArchitecture:
    input_width, hidden_1, hidden_2, output_width = validate_architecture(candidate["architecture"])
    candidate_id = candidate["candidate_id"].lower()
    return NeuralArchitecture(
        name=f"MFAI-Core Phase 11 {candidate['candidate_id']}",
        version=f"phase11-{candidate_id}-v1",
        input_features=input_width,
        output_classes=output_width,
        layers=(
            DenseLayerSpec("dense_1", input_width, hidden_1, "relu"),
            DenseLayerSpec("dense_2", hidden_1, hidden_2, "relu"),
            DenseLayerSpec("dense_output", hidden_2, output_width, None),
        ),
        numerical_dtype="float64",
        feature_schema_version="1.0.0",
        label_map_version="1.0.0",
    )


def phase11_training_config(root: str | Path, candidate: dict) -> TrainingConfig:
    base = load_training_config(Path(root) / "config/training_config_v1.json")
    return replace(
        base,
        training_config_name=f"MFAI-Core Phase 11 {candidate['candidate_id']} Training Configuration",
        training_config_version="phase11-v1",
        experiment_id=f"mfai-phase11-{candidate['candidate_id'].lower()}",
        candidate_version=f"phase11-{candidate['candidate_id'].lower()}-candidate",
        architecture_config=f"inline:{'-'.join(str(value) for value in candidate['architecture'])}",
        initialization_seed=int(candidate["initialization_seed"]),
        shuffle_seed=int(candidate["shuffle_seed"]),
        batch_size=int(candidate["batch_size"]),
        learning_rate=float(candidate["learning_rate"]),
        maximum_epochs=int(candidate["maximum_epochs"]),
        patience=int(candidate["patience"]),
        minimum_delta=float(candidate["minimum_delta"]),
        frozen_before_first_real_training=True,
    )
