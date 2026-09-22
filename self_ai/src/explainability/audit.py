"""Run the single fixed Phase 12 validation-only explanation and integrity audit."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from self_ai.src.evaluation.validators import load_matrix
from self_ai.src.neural_network.architecture import DenseLayerSpec, NeuralArchitecture
from self_ai.src.neural_network.network import MFAINetwork
from self_ai.src.neural_network.parameters import DenseParameters
from self_ai.src.neural_network.prediction import CanonicalLabelMap
from self_ai.src.preprocessing.artifact_io import write_json

from .attribution import (
    comparable_gradient_entities,
    ranking_agreement,
    top_absolute_entities,
)
from .explanation import explain_validation_sample
from .gradient_x_input import gradient_x_input
from .input_gradient import input_gradient
from .integrity import run_corruption_checks
from .model_bundle import create_explainable_bundle, load_verified_bundle
from .occlusion import build_feature_groups, individual_reference_values, occlusion_effects
from .reporting import write_explainability_report, write_integrity_report
from .validators import assert_parameters_unchanged, parameter_snapshots, sha256_file


def _manual_fixture() -> dict:
    architecture = NeuralArchitecture(
        name="Phase 12 linear fixture",
        version="phase12-linear-fixture-v1",
        input_features=2,
        output_classes=2,
        layers=(DenseLayerSpec("dense_output", 2, 2, None),),
        numerical_dtype="float64",
        feature_schema_version="fixture-v1",
        label_map_version="fixture-v1",
    )
    parameters = (
        DenseParameters(
            np.asarray([[0.5, 1.0], [-2.0, 0.25]], dtype=np.float64),
            np.asarray([0.1, -0.2], dtype=np.float64),
            2,
            2,
            "dense_output",
        ),
    )
    network = MFAINetwork(
        architecture,
        parameters,
        initialization_seed=0,
        label_map=CanonicalLabelMap("fixture-v1", ("C0", "C1")),
    )
    sample = np.asarray([2.0, -3.0], dtype=np.float64)
    actual_gradient = input_gradient(network, sample, 0)
    actual_gxi = gradient_x_input(sample, actual_gradient)
    occlusion = occlusion_effects(network, sample, 0, {0: 0.0})
    return {
        "input": sample.tolist(),
        "expected_gradient": [0.5, -2.0],
        "actual_gradient": actual_gradient.tolist(),
        "expected_gradient_x_input": [1.0, 6.0],
        "actual_gradient_x_input": actual_gxi.tolist(),
        "occlusion_original_score": occlusion["original_score"],
        "occlusion_ablated_score": occlusion["effects"][0]["ablated_score"],
        "expected_occlusion_effect": 1.0,
        "actual_occlusion_effect": occlusion["effects"][0]["effect"],
        "passed": bool(
            np.array_equal(actual_gradient, np.asarray([0.5, -2.0]))
            and np.array_equal(actual_gxi, np.asarray([1.0, 6.0]))
            and occlusion["effects"][0]["effect"] == 1.0
        ),
    }


def _select_examples(y, predictions, scores, policy: dict) -> list[dict]:
    correct = np.flatnonzero(predictions == y).tolist()
    incorrect = np.flatnonzero(predictions != y).tolist()
    buckets = (
        ("highest_score_correct", correct, True),
        ("lowest_score_correct", correct, False),
        ("highest_score_incorrect", incorrect, True),
        ("lowest_score_incorrect", incorrect, False),
    )
    selected, seen = [], set()
    for name, candidates, descending in buckets:
        ordered = sorted(
            candidates,
            key=lambda index: ((-scores[index]) if descending else scores[index], index),
        )
        count = int(policy[name])
        added = 0
        for index in ordered:
            if policy["deduplicate_examples"] and index in seen:
                continue
            selected.append({"validation_index": index, "selection_bucket": name})
            seen.add(index)
            added += 1
            if added == count:
                break
    return selected


def _stability(bundle, sample, class_id: int, original_gxi: list[float]) -> dict:
    feature_names = [item["name"] for item in bundle.feature_order["features"]]
    groups = build_feature_groups(feature_names, bundle.explanation_config["feature_groups"])
    references = individual_reference_values(feature_names, bundle.preprocessing_state, groups)
    original_entities = comparable_gradient_entities(
        feature_names, np.asarray(original_gxi), groups, set(references)
    )
    top_k = int(bundle.explanation_config["stability_diagnostic"]["top_k"])
    original_top = top_absolute_entities(original_entities, top_k)
    epsilon = float(bundle.explanation_config["stability_diagnostic"]["epsilon"])
    lookup = {name: index for index, name in enumerate(feature_names)}
    perturbed = np.array(sample, dtype=np.float64, copy=True)
    for name in bundle.explanation_config["stability_diagnostic"]["continuous_features"]:
        index = lookup[name]
        perturbed[index] += epsilon if perturbed[index] <= 0.5 else -epsilon
    perturbed_gradient = input_gradient(bundle.network, perturbed, class_id)
    perturbed_gxi = gradient_x_input(perturbed, perturbed_gradient)
    perturbed_entities = comparable_gradient_entities(
        feature_names, perturbed_gxi, groups, set(references)
    )
    perturbed_top = top_absolute_entities(perturbed_entities, top_k)
    return {
        "epsilon": epsilon,
        "continuous_features_only": True,
        "binary_or_one_hot_perturbed": False,
        "original_top_entities": original_top,
        "perturbed_top_entities": perturbed_top,
        **ranking_agreement(original_top, perturbed_top),
    }


def run(self_ai_root: str | Path | None = None) -> dict:
    base = Path(self_ai_root) if self_ai_root is not None else Path(__file__).resolve().parents[2]
    source_weight = base / "models/model_v1_optimized_candidate/weights.npz"
    source_hash_before = sha256_file(source_weight)
    bundle_root = create_explainable_bundle(base)
    bundle = load_verified_bundle(bundle_root)
    config = bundle.explanation_config
    processed = bundle.processed_manifest
    validation_path = base / "data/processed/validation_matrix_v1.npz"
    if sha256_file(validation_path) != processed["validation_matrix_hash"]:
        raise RuntimeError("validation matrix hash does not match the frozen processed manifest")
    validation = load_matrix(
        validation_path,
        int(processed["validation_sample_count"]),
        int(processed["feature_count"]),
    )
    original_inputs = np.array(validation["X"], copy=True)
    snapshots = parameter_snapshots(bundle.network)
    forward = bundle.network.forward(validation["X"])
    predictions = np.argmax(forward.probabilities, axis=1).astype(np.int64)
    scores = np.max(forward.probabilities, axis=1)
    selected = _select_examples(
        validation["y"], predictions, scores, config["validation_audit_policy"]
    )
    explanation_root = base / "metrics/explanations_v1"
    explanation_root.mkdir(parents=True, exist_ok=True)
    examples, example_hashes, stability = [], {}, []
    for ordinal, selection in enumerate(selected, start=1):
        index = selection["validation_index"]
        sample_identifier = str(validation["sample_ids"][index])
        record = explain_validation_sample(
            bundle,
            validation["X"][index],
            sample_identifier=sample_identifier,
            prediction_timestamp=config["frozen_at_utc"],
            validation_index=index,
        )
        record["audit_selection_bucket"] = selection["selection_bucket"]
        # Re-hash after adding audit-only selection provenance.
        record.pop("prediction_record_hash")
        from .provenance import attach_prediction_record_hash

        record = attach_prediction_record_hash(record)
        path = explanation_root / f"explanation_{ordinal:02d}.json"
        write_json(path, record)
        examples.append(record)
        example_hashes[path.name] = sha256_file(path)
        stability.append(
            _stability(
                bundle,
                validation["X"][index],
                record["prediction"]["class_id"],
                record["explanation"]["gradient_x_input"],
            )
        )
    assert_parameters_unchanged(bundle.network, snapshots)
    if not np.array_equal(validation["X"], original_inputs):
        raise RuntimeError("Phase 12 audit modified the validation matrix")
    corruption = run_corruption_checks(bundle_root)
    manual = _manual_fixture()
    if not manual["passed"] or not corruption["passed"]:
        raise RuntimeError("Phase 12 mathematical or corruption audit failed")
    agreement_jaccard = [item["explanation"]["agreement"]["jaccard_similarity"] for item in examples]
    agreement_overlap = [item["explanation"]["agreement"]["overlap_count"] for item in examples]
    stability_jaccard = [item["jaccard_similarity"] for item in stability]
    correct_count = sum(
        predictions[item["validation_index"]] == validation["y"][item["validation_index"]]
        for item in selected
    )
    diagnostic = {
        "model_weight_hash": bundle.bundle_manifest["weight_hash"],
        "explanation_version": config["explanation_version"],
        "explanation_config_hash": sha256_file(base / "config/explanation_config_v1.json"),
        "validation_examples_analyzed": len(examples),
        "selection_rule": config["validation_audit_policy"],
        "correct_examples": int(correct_count),
        "incorrect_examples": int(len(examples) - correct_count),
        "gradient_x_input_finite": all(
            np.isfinite(item["explanation"]["gradient_x_input"]).all() for item in examples
        ),
        "occlusion_finite": all(
            all(np.isfinite(value["effect"]) for value in item["explanation"]["top_occlusion_effects"])
            for item in examples
        ),
        "mean_top_k_overlap": float(np.mean(agreement_overlap)),
        "median_top_k_overlap": float(np.median(agreement_overlap)),
        "mean_top_k_jaccard": float(np.mean(agreement_jaccard)),
        "median_top_k_jaccard": float(np.median(agreement_jaccard)),
        "stability_epsilon": float(config["stability_diagnostic"]["epsilon"]),
        "mean_stability_jaccard": float(np.mean(stability_jaccard)),
        "median_stability_jaccard": float(np.median(stability_jaccard)),
        "stability_results": stability,
        "parameters_unchanged": True,
        "inputs_unchanged": True,
        "bundle_integrity_valid": True,
        "corruption_tests_passed": corruption["passed"],
        "corruption_test_results": corruption,
        "manual_attribution_verification": manual,
        "example_artifact_hashes": example_hashes,
        "training_performed": False,
        "parameter_updates_performed": False,
        "test_evaluated": False,
        "test_predictions_generated": False,
        "test_explanations_generated": False,
    }
    diagnostic_path = base / "metrics/explainability_v1_diagnostic.json"
    write_json(diagnostic_path, diagnostic)
    integrity_report = base / "docs/MODEL_INTEGRITY_AND_PROVENANCE_REPORT_V1.md"
    explanation_report = base / "docs/MFAI_EXPLAINABILITY_REPORT_V1.md"
    write_integrity_report(integrity_report, bundle, diagnostic)
    write_explainability_report(explanation_report, bundle, diagnostic, examples)
    source_hash_after = sha256_file(source_weight)
    if source_hash_before != source_hash_after:
        raise RuntimeError("Phase 11 optimized candidate changed during Phase 12")
    manifest = {
        "phase": 12,
        "audit_version": "1.0.0",
        "bundle_version": bundle.bundle_manifest["bundle_version"],
        "source_candidate_id": bundle.bundle_manifest["source_candidate_id"],
        "source_weight_hash_before": source_hash_before,
        "source_weight_hash_after": source_hash_after,
        "source_model_modified": False,
        "explanation_config_hash": diagnostic["explanation_config_hash"],
        "bundle_artifact_hash_manifest_hash": sha256_file(bundle_root / "artifact_hashes.json"),
        "diagnostic_hash": sha256_file(diagnostic_path),
        "example_artifact_hashes": example_hashes,
        "integrity_report_hash": sha256_file(integrity_report),
        "explainability_report_hash": sha256_file(explanation_report),
        "validation_matrix_hash": processed["validation_matrix_hash"],
        "validation_examples_analyzed": len(examples),
        "parameters_unchanged": True,
        "inputs_unchanged": True,
        "bundle_integrity_valid": True,
        "corruption_tests_passed": corruption["passed"],
        "training_performed": False,
        "parameter_updates_performed": False,
        "test_evaluated": False,
        "test_predictions_generated": False,
        "test_explanations_generated": False,
        "pretrained_model_used": False,
        "pretrained_weights_used": False,
        "external_AI_used": False,
        "external_explanation_library_used": False,
    }
    manifest_path = base / "metrics/explainability_v1_manifest.json"
    write_json(manifest_path, manifest)
    return {
        "bundle": bundle,
        "diagnostic": diagnostic,
        "manifest": manifest,
        "examples": examples,
    }


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description="Run frozen MFAI-Core Phase 12 audit")
    parser.add_argument("--root", type=Path, default=None)
    args = parser.parse_args(argv)
    result = run(args.root)
    print(
        json.dumps(
            {
                "bundle_integrity_valid": result["manifest"]["bundle_integrity_valid"],
                "corruption_tests_passed": result["manifest"]["corruption_tests_passed"],
                "parameters_unchanged": result["manifest"]["parameters_unchanged"],
                "test_evaluated": result["manifest"]["test_evaluated"],
                "training_performed": result["manifest"]["training_performed"],
                "validation_examples_analyzed": result["manifest"]["validation_examples_analyzed"],
            },
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
