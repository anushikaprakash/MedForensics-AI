"""Create and strictly load the verified Phase 12 explainable model bundle."""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
import shutil

from self_ai.src.neural_network.architecture import load_architecture
from self_ai.src.neural_network.network import MFAINetwork
from self_ai.src.neural_network.prediction import load_label_map
from self_ai.src.preprocessing.artifact_io import write_json
from self_ai.src.training.checkpoint import load_parameter_file

from .occlusion import build_feature_groups
from .validators import read_json_object, sha256_file


BUNDLE_DIRECTORY = "models/model_v1_explainable_candidate"
BUNDLE_VERSION = "1.0.0-phase12-explainable-bundle"
REQUIRED_FILES = frozenset(
    {
        "weights.npz",
        "model_config.json",
        "architecture.json",
        "feature_schema.json",
        "feature_order.json",
        "preprocessing_state.json",
        "processed_manifest.json",
        "dataset_manifest.json",
        "phase11_experiment_config.json",
        "label_map.json",
        "training_manifest.json",
        "selection_manifest.json",
        "validation_metrics.json",
        "explanation_config.json",
        "bundle_manifest.json",
        "artifact_hashes.json",
        "README.md",
    }
)


class BundleIntegrityError(ValueError):
    """A critical explainable-bundle integrity or compatibility check failed."""


@dataclass(slots=True)
class LoadedModelBundle:
    root: Path
    network: MFAINetwork
    bundle_manifest: dict
    artifact_hashes: dict
    model_config: dict
    architecture_config: dict
    feature_schema: dict
    feature_order: dict
    preprocessing_state: dict
    processed_manifest: dict
    dataset_manifest: dict
    label_map: dict
    training_manifest: dict
    selection_manifest: dict
    validation_metrics: dict
    explanation_config: dict


def _architecture_config(widths: list[int], version: str) -> dict:
    return {
        "architecture_name": "MFAI-Core Phase 11 A4 Explainable Architecture",
        "architecture_version": version,
        "input_features": widths[0],
        "output_classes": widths[-1],
        "numerical_dtype": "float64",
        "layers": [
            {
                "name": "dense_1",
                "type": "dense",
                "input_size": widths[0],
                "output_size": widths[1],
                "activation": "relu",
            },
            {
                "name": "dense_2",
                "type": "dense",
                "input_size": widths[1],
                "output_size": widths[2],
                "activation": "relu",
            },
            {
                "name": "dense_output",
                "type": "dense",
                "input_size": widths[2],
                "output_size": widths[3],
                "activation": None,
            },
        ],
    }


def validate_explanation_config(config: dict, feature_names: list[str]) -> None:
    if config.get("frozen_before_validation_audit") is not True:
        raise BundleIntegrityError("explanation configuration was not frozen")
    if config.get("score_target") != "predicted_class_logit":
        raise BundleIntegrityError("Phase 12 must explain the predicted-class logit")
    if config.get("training_allowed") is not False or config.get("parameter_updates_allowed") is not False:
        raise BundleIntegrityError("explanation configuration must prohibit training and updates")
    if config.get("test_evaluation_allowed") is not False or config.get("causal_claim_allowed") is not False:
        raise BundleIntegrityError("explanation configuration violates test/causality boundaries")
    for field in ("top_k_positive", "top_k_negative", "agreement_top_k"):
        value = config.get(field)
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise BundleIntegrityError(f"invalid explanation top-k setting: {field}")
    descriptions = config.get("feature_descriptions")
    if not isinstance(descriptions, dict) or set(descriptions) != set(feature_names):
        raise BundleIntegrityError("static feature descriptions do not match the feature order")
    if any(not isinstance(value, str) or not value for value in descriptions.values()):
        raise BundleIntegrityError("feature descriptions must be non-empty local text")
    try:
        build_feature_groups(feature_names, config.get("feature_groups"))
    except (TypeError, ValueError) as exc:
        raise BundleIntegrityError("explanation feature groups are invalid") from exc


def _verify_phase11_source(base: Path) -> tuple[Path, dict]:
    source = base / "models/model_v1_optimized_candidate"
    declared = read_json_object(source / "artifact_hashes.json").get("sha256")
    if not isinstance(declared, dict) or not declared:
        raise BundleIntegrityError("Phase 11 source hash manifest is invalid")
    failures = {
        name: digest
        for name, digest in declared.items()
        if not isinstance(digest, str) or sha256_file(source / name) != digest
    }
    if failures:
        raise BundleIntegrityError(f"Phase 11 source artifact hash failure: {sorted(failures)}")
    model_config = read_json_object(source / "model_config.json")
    selection = read_json_object(source / "selection_manifest.json")
    if (
        model_config.get("source_candidate_id") != "A4"
        or model_config.get("trained") is not True
        or model_config.get("test_evaluated") is not False
        or selection.get("selected_candidate_id") != "A4"
        or selection.get("test_evaluated") is not False
    ):
        raise BundleIntegrityError("Phase 11 selected-candidate contract is invalid")
    return source, model_config


def create_explainable_bundle(self_ai_root: str | Path) -> Path:
    """Copy verified frozen artifacts into a new non-training bundle and hash them."""
    base = Path(self_ai_root)
    source, model_config = _verify_phase11_source(base)
    bundle = base / BUNDLE_DIRECTORY
    bundle.mkdir(parents=True, exist_ok=True)
    copy_map = {
        "weights.npz": source / "weights.npz",
        "model_config.json": source / "model_config.json",
        "training_manifest.json": source / "training_manifest.json",
        "selection_manifest.json": source / "selection_manifest.json",
        "validation_metrics.json": source / "validation_metrics.json",
        "feature_schema.json": base / "config/feature_schema_v1.json",
        "feature_order.json": base / "data/processed/feature_order_v1.json",
        "preprocessing_state.json": base / "data/processed/preprocessing_state_v1.json",
        "processed_manifest.json": base / "data/processed/processed_manifest_v1.json",
        "dataset_manifest.json": base / "data/dataset_manifest.json",
        "phase11_experiment_config.json": base / "config/phase11_experiments_v1.json",
        "label_map.json": base / "config/label_map_v1.json",
        "explanation_config.json": base / "config/explanation_config_v1.json",
    }
    for name, source_path in copy_map.items():
        shutil.copyfile(source_path, bundle / name)

    widths = model_config["architecture"]
    write_json(
        bundle / "architecture.json",
        _architecture_config(widths, model_config["architecture_version"]),
    )
    training_hash = sha256_file(bundle / "training_manifest.json")
    selection_hash = sha256_file(bundle / "selection_manifest.json")
    dataset_hash = sha256_file(bundle / "dataset_manifest.json")
    feature_schema = read_json_object(bundle / "feature_schema.json")
    feature_order = read_json_object(bundle / "feature_order.json")
    preprocessing = read_json_object(bundle / "preprocessing_state.json")
    dataset = read_json_object(bundle / "dataset_manifest.json")
    explanation = read_json_object(bundle / "explanation_config.json")
    bundle_manifest = {
        "bundle_name": "MFAI-Core Explainable Candidate v1",
        "bundle_version": BUNDLE_VERSION,
        "model_name": model_config["model_name"],
        "model_version": model_config["optimized_candidate_version"],
        "source_phase": 11,
        "source_candidate_id": model_config["source_candidate_id"],
        "weight_hash": sha256_file(bundle / "weights.npz"),
        "architecture_version": model_config["architecture_version"],
        "dataset_version": dataset["dataset_version"],
        "dataset_manifest_hash": dataset_hash,
        "feature_schema_version": feature_schema["schema_version"],
        "feature_order_version": feature_order["feature_order_version"],
        "preprocessing_version": preprocessing["preprocessing_version"],
        "label_map_version": read_json_object(bundle / "label_map.json")["schema_version"],
        "training_manifest_hash": training_hash,
        "selection_manifest_hash": selection_hash,
        "phase11_experiment_config_hash": sha256_file(
            bundle / "phase11_experiment_config.json"
        ),
        "explanation_method": "predicted-class logit input-gradient, gradient-times-input, and safe occlusion",
        "explanation_version": explanation["explanation_version"],
        "artifact_hash_file": "artifact_hashes.json",
        "from_scratch": True,
        "pretrained_model_used": False,
        "pretrained_weights_used": False,
        "external_AI_required": False,
        "training_performed": False,
        "parameter_updates_performed": False,
        "test_evaluated": False,
    }
    write_json(bundle / "bundle_manifest.json", bundle_manifest)
    (bundle / "README.md").write_text(
        "# MFAI-Core Explainable Candidate v1\n\n"
        "This is a verified copy of Phase 11 candidate A4 plus versioned architecture, "
        "feature, preprocessing, label, explanation, and provenance contracts. No retraining "
        "or parameter update created this bundle. The loader refuses hash, shape, version, "
        "feature-order, preprocessing, label, dataset, or selection mismatches. It is an "
        "investigator-assistance research candidate, not forensic proof or a production release.\n",
        encoding="utf-8",
        newline="\n",
    )
    names = sorted(REQUIRED_FILES - {"artifact_hashes.json"})
    hashes = {
        "algorithm": "SHA-256",
        "scope": "Every required bundle file except this manifest to avoid circular self-hashing.",
        "sha256": {name: sha256_file(bundle / name) for name in names},
        "self_hash": "not stored; avoids circular self-hash",
    }
    write_json(bundle / "artifact_hashes.json", hashes)
    return bundle


def _read_bundle_json(bundle: Path, name: str) -> dict:
    try:
        return read_json_object(bundle / name)
    except ValueError as exc:
        raise BundleIntegrityError(f"bundle JSON is missing or malformed: {name}") from exc


def load_verified_bundle(bundle_root: str | Path) -> LoadedModelBundle:
    """Verify hashes plus cross-file semantics before returning a read-only network."""
    bundle = Path(bundle_root)
    missing = sorted(name for name in REQUIRED_FILES if not (bundle / name).is_file())
    if missing:
        raise BundleIntegrityError(f"bundle is missing required files: {missing}")
    artifact_hashes = _read_bundle_json(bundle, "artifact_hashes.json")
    declared = artifact_hashes.get("sha256")
    expected_hashed = REQUIRED_FILES - {"artifact_hashes.json"}
    if not isinstance(declared, dict) or set(declared) != expected_hashed:
        raise BundleIntegrityError("bundle hash manifest coverage is incomplete")
    failures = [
        name
        for name, digest in declared.items()
        if not isinstance(digest, str) or sha256_file(bundle / name) != digest
    ]
    if failures:
        raise BundleIntegrityError(f"bundle artifact hash verification failed: {sorted(failures)}")

    manifest = _read_bundle_json(bundle, "bundle_manifest.json")
    model_config = _read_bundle_json(bundle, "model_config.json")
    architecture_config = _read_bundle_json(bundle, "architecture.json")
    feature_schema = _read_bundle_json(bundle, "feature_schema.json")
    feature_order = _read_bundle_json(bundle, "feature_order.json")
    preprocessing = _read_bundle_json(bundle, "preprocessing_state.json")
    processed = _read_bundle_json(bundle, "processed_manifest.json")
    dataset = _read_bundle_json(bundle, "dataset_manifest.json")
    phase11_config = _read_bundle_json(bundle, "phase11_experiment_config.json")
    label_map = _read_bundle_json(bundle, "label_map.json")
    training = _read_bundle_json(bundle, "training_manifest.json")
    selection = _read_bundle_json(bundle, "selection_manifest.json")
    validation = _read_bundle_json(bundle, "validation_metrics.json")
    explanation = _read_bundle_json(bundle, "explanation_config.json")

    schema_names = [item.get("name") for item in feature_schema.get("features", [])]
    order_entries = feature_order.get("features")
    if not isinstance(order_entries, list):
        raise BundleIntegrityError("feature order entries are invalid")
    order_names = [item.get("name") for item in order_entries]
    order_indices = [item.get("index") for item in order_entries]
    if schema_names != order_names or order_indices != list(range(len(order_names))):
        raise BundleIntegrityError("feature order does not match the canonical feature schema")
    if feature_order.get("feature_count") != len(schema_names):
        raise BundleIntegrityError("feature-order count is incompatible")
    if processed.get("feature_order_hash") != sha256_file(bundle / "feature_order.json"):
        raise BundleIntegrityError("processed manifest does not reference this feature order")
    if processed.get("preprocessing_state_hash") != sha256_file(bundle / "preprocessing_state.json"):
        raise BundleIntegrityError("processed manifest does not reference this preprocessing state")
    referenced_preprocessing_features = (
        set(preprocessing.get("binary_features", []))
        | set(preprocessing.get("count_features", {}))
        | set(preprocessing.get("cyclical_features", []))
        | set(preprocessing.get("category_one_hot", []))
        | set(preprocessing.get("severity_one_hot", []))
    )
    if not referenced_preprocessing_features.issubset(schema_names):
        raise BundleIntegrityError("preprocessing references unknown features")

    checks = {
        "bundle_version": manifest.get("bundle_version") == BUNDLE_VERSION,
        "bundle_from_scratch": manifest.get("from_scratch") is True,
        "bundle_no_external_ai": manifest.get("external_AI_required") is False,
        "bundle_no_training": manifest.get("training_performed") is False
        and manifest.get("parameter_updates_performed") is False,
        "bundle_test_locked": manifest.get("test_evaluated") is False,
        "weight_hash": manifest.get("weight_hash") == sha256_file(bundle / "weights.npz"),
        "training_hash": manifest.get("training_manifest_hash")
        == sha256_file(bundle / "training_manifest.json"),
        "selection_hash": manifest.get("selection_manifest_hash")
        == sha256_file(bundle / "selection_manifest.json"),
        "dataset_hash": manifest.get("dataset_manifest_hash")
        == sha256_file(bundle / "dataset_manifest.json"),
        "dataset_version": manifest.get("dataset_version") == dataset.get("dataset_version")
        == preprocessing.get("dataset_version"),
        "feature_schema_version": manifest.get("feature_schema_version")
        == feature_schema.get("schema_version")
        == feature_order.get("feature_schema_version")
        == preprocessing.get("feature_schema_version"),
        "feature_order_version": manifest.get("feature_order_version")
        == feature_order.get("feature_order_version"),
        "preprocessing_version": manifest.get("preprocessing_version")
        == preprocessing.get("preprocessing_version")
        == processed.get("preprocessing_version"),
        "label_version": manifest.get("label_map_version") == label_map.get("schema_version")
        == preprocessing.get("label_schema_version"),
        "architecture_version": manifest.get("architecture_version")
        == architecture_config.get("architecture_version")
        == model_config.get("architecture_version"),
        "model_version": manifest.get("model_version")
        == model_config.get("optimized_candidate_version"),
        "training_dataset": training.get("phase11_experiment_config_hash")
        == manifest.get("phase11_experiment_config_hash")
        == sha256_file(bundle / "phase11_experiment_config.json"),
        "training_data_hashes": phase11_config.get("common_controls", {}).get(
            "train_matrix_hash"
        )
        == processed.get("train_matrix_hash")
        and phase11_config.get("common_controls", {}).get("validation_matrix_hash")
        == processed.get("validation_matrix_hash")
        and phase11_config.get("common_controls", {}).get("feature_order_hash")
        == processed.get("feature_order_hash")
        and phase11_config.get("common_controls", {}).get("preprocessing_state_hash")
        == processed.get("preprocessing_state_hash"),
        "training_weight": training.get("weight_file_hash") == manifest.get("weight_hash"),
        "training_architecture": training.get("architecture") == model_config.get("architecture"),
        "selection_source": selection.get("selected_candidate_id")
        == model_config.get("source_candidate_id")
        == manifest.get("source_candidate_id")
        == "A4",
        "prior_test_locked": training.get("test_evaluated") is False
        and selection.get("test_evaluated") is False
        and model_config.get("test_evaluated") is False,
        "synthetic_dataset": dataset.get("synthetic_only") is True
        and dataset.get("contains_real_patient_data") is False,
    }
    if not all(checks.values()):
        raise BundleIntegrityError(
            f"bundle semantic integrity failure: {[name for name, valid in checks.items() if not valid]}"
        )
    validate_explanation_config(explanation, schema_names)
    try:
        architecture = load_architecture(
            bundle / "architecture.json", bundle / "feature_schema.json", bundle / "label_map.json"
        )
        parameters = load_parameter_file(bundle / "weights.npz", architecture)
        canonical_labels = load_label_map(bundle / "label_map.json")
    except Exception as exc:
        raise BundleIntegrityError("bundle architecture, labels, or parameter arrays are incompatible") from exc
    network = MFAINetwork(
        architecture=architecture,
        parameters=parameters,
        initialization_seed=int(training["initialization_seed"]),
        label_map=canonical_labels,
    )
    network.trained = True
    return LoadedModelBundle(
        root=bundle,
        network=network,
        bundle_manifest=manifest,
        artifact_hashes=artifact_hashes,
        model_config=model_config,
        architecture_config=architecture_config,
        feature_schema=feature_schema,
        feature_order=feature_order,
        preprocessing_state=preprocessing,
        processed_manifest=processed,
        dataset_manifest=dataset,
        label_map=label_map,
        training_manifest=training,
        selection_manifest=selection,
        validation_metrics=validation,
        explanation_config=explanation,
    )
