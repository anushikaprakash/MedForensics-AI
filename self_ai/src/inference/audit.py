"""Reproducible TRAIN/VALIDATION-only Phase 13 diagnostic artifact builder."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from self_ai.src.explainability.explanation import explain_validation_sample
from self_ai.src.explainability.validators import sha256_file
from self_ai.src.preprocessing.artifact_io import write_json

from .engine import MFAIInferenceEngine
from .integrity import parameter_state_hash
from .result import verify_prediction_record_hash


FIXED_AUDIT_TIMESTAMP = "2026-08-19T00:00:00.000Z"


def _root() -> Path:
    return Path(__file__).resolve().parents[2]


def _validation_parity_event(root: Path) -> tuple[dict, dict]:
    first_line = (root / "data/validation/validation_v1.jsonl").read_text(
        encoding="utf-8"
    ).splitlines()[0]
    row = json.loads(first_line)
    event = dict(row["observable"])
    event["source_event_id"] = row["provenance"]["source_event_id"]
    event["context_scope_id"] = row["provenance"]["scenario_instance_id"]
    return event, row


def build_diagnostic(output_path: str | Path | None = None) -> dict:
    root = _root()
    bundle_path = root / "models/model_v1_explainable_candidate"
    config_path = root / "config/inference_config_v1.json"
    engine = MFAIInferenceEngine.from_bundle(bundle_path, config_path=config_path)
    model_file_before = sha256_file(bundle_path / "weights.npz")
    parameters_before = parameter_state_hash(engine.bundle.network)
    preprocessing_file_before = sha256_file(bundle_path / "preprocessing_state.json")
    preprocessing_runtime_before = engine.preprocessing.state_hash

    successes, failures, row_sum_errors, example_results = 0, 0, [], []
    for path in sorted((root / "examples/inference").glob("example_*.json")):
        payload = json.loads(path.read_text(encoding="utf-8"))
        try:
            result = engine.predict_event(
                payload["event"], payload["prior_events"], prediction_time=FIXED_AUDIT_TIMESTAMP
            )
        except Exception as exc:
            failures += 1
            example_results.append({"fixture": path.name, "error": type(exc).__name__})
            continue
        successes += 1
        row_sum_errors.append(result["integrity"]["probability_row_sum_error"])
        example_results.append(
            {
                "fixture": path.name,
                "demo_theme": payload["demo_theme"],
                "predicted_class": result["prediction"]["class_name"],
                "top_softmax_score": result["prediction"]["top_softmax_score"],
                "prediction_record_hash_valid": verify_prediction_record_hash(result),
            }
        )

    event, source_row = _validation_parity_event(root)
    adapted, prepared, computed = engine.compute_event(event, [])
    with np.load(root / "data/processed/validation_matrix_v1.npz", allow_pickle=False) as matrix:
        stored = np.array(matrix["X"][0], dtype=np.float64, copy=True)
        sample_id = str(matrix["sample_ids"][0])
    direct = engine.bundle.network.forward(stored.reshape(1, -1))
    runtime_result = engine.predict_event(
        event, [], prediction_time=FIXED_AUDIT_TIMESTAMP
    )
    direct_explanation = explain_validation_sample(
        engine.bundle,
        stored,
        sample_identifier=sample_id,
        prediction_timestamp=FIXED_AUDIT_TIMESTAMP,
        validation_index=0,
    )
    runtime_explanation = runtime_result["explanation"]
    explanation_parity = (
        direct_explanation["prediction"]["class_id"]
        == runtime_result["prediction"]["class_id"]
        and direct_explanation["explanation"]["top_positive_features"]
        == runtime_explanation["top_supporting_features"]
        and direct_explanation["explanation"]["top_negative_features"]
        == runtime_explanation["top_opposing_features"]
        and direct_explanation["explanation"]["top_occlusion_effects"]
        == runtime_explanation["top_occlusion_effects"]
        and direct_explanation["explanation"]["occlusion_unavailable"]
        == runtime_explanation["occlusion_unavailable"]
    )
    repeated = engine.predict_event(event, [], prediction_time=FIXED_AUDIT_TIMESTAMP)
    deterministic_fields = {
        "processed_vector": bool(
            np.array_equal(prepared.processed_vector, engine.prepare_event(event, [])[1].processed_vector)
        ),
        "logits": bool(np.array_equal(computed.logits, engine.compute_event(event, [])[2].logits)),
        "probabilities": bool(
            np.array_equal(computed.probabilities, engine.compute_event(event, [])[2].probabilities)
        ),
        "prediction": runtime_result["prediction"] == repeated["prediction"],
        "explanation": runtime_result["explanation"] == repeated["explanation"],
        "input_hash": runtime_result["integrity"]["input_event_hash"]
        == repeated["integrity"]["input_event_hash"],
    }
    parameters_after = parameter_state_hash(engine.bundle.network)
    preprocessing_file_after = sha256_file(bundle_path / "preprocessing_state.json")
    preprocessing_runtime_after = engine.preprocessing.state_hash
    model_file_after = sha256_file(bundle_path / "weights.npz")
    diagnostic = {
        "diagnostic_version": "1.0.0",
        "phase": 13,
        "bundle_verified": True,
        "bundle_name": engine.bundle.bundle_manifest["bundle_name"],
        "bundle_version": engine.bundle.bundle_manifest["bundle_version"],
        "bundle_manifest_hash": sha256_file(bundle_path / "bundle_manifest.json"),
        "inference_config_hash": sha256_file(config_path),
        "model_weight_hash": model_file_after,
        "feature_count": engine.bundle.network.architecture.input_features,
        "label_count": engine.bundle.network.architecture.output_classes,
        "synthetic_examples_processed": successes + failures,
        "successful_predictions": successes,
        "failed_predictions": failures,
        "finite_feature_vectors": failures == 0,
        "finite_logits": failures == 0,
        "finite_probabilities": failures == 0,
        "probability_row_sum_max_error": max(row_sum_errors, default=0.0),
        "training_inference_parity": {
            "dataset_split": "validation",
            "validation_index": 0,
            "sample_id": sample_id,
            "raw_features_match": prepared.raw_features == source_row["features"],
            "stored_phase4_vector_shape": list(stored.shape),
            "inference_vector_shape": list(prepared.processed_vector.shape),
            "maximum_absolute_difference": float(
                np.max(np.abs(prepared.processed_vector - stored))
            ),
            "passed": bool(np.array_equal(prepared.processed_vector, stored)),
        },
        "prediction_parity": {
            "logits_identical": bool(np.array_equal(direct.logits, computed.logits)),
            "probabilities_identical": bool(
                np.array_equal(direct.probabilities, computed.probabilities)
            ),
            "predicted_id_identical": int(np.argmax(direct.probabilities[0]))
            == computed.class_id,
        },
        "explanation_parity": explanation_parity,
        "deterministic_fields": deterministic_fields,
        "deterministic_computation_verified": all(deterministic_fields.values()),
        "model_weight_hash_before": model_file_before,
        "model_weight_hash_after": model_file_after,
        "model_parameter_state_hash_before": parameters_before,
        "model_parameter_state_hash_after": parameters_after,
        "model_parameters_unchanged": parameters_before == parameters_after
        and model_file_before == model_file_after,
        "preprocessing_state_hash_before": preprocessing_file_before,
        "preprocessing_state_hash_after": preprocessing_file_after,
        "preprocessing_runtime_state_hash_before": preprocessing_runtime_before,
        "preprocessing_runtime_state_hash_after": preprocessing_runtime_after,
        "preprocessing_state_unchanged": preprocessing_file_before == preprocessing_file_after
        and preprocessing_runtime_before == preprocessing_runtime_after,
        "example_results": example_results,
        "training_performed": False,
        "parameter_updates_performed": False,
        "preprocessing_refitted": False,
        "test_evaluated": False,
        "test_predictions_generated": False,
        "test_explanations_generated": False,
        "external_AI_used": False,
        "real_patient_data_used": False,
        "main_application_integrated": False,
        "audit_input_hash": adapted.input_event_hash,
    }
    destination = Path(output_path) if output_path is not None else root / "metrics/inference_v1_diagnostic.json"
    write_json(destination, diagnostic)
    return diagnostic


def build_manifest(output_path: str | Path | None = None) -> dict:
    root = _root()
    relative_paths = [
        "config/inference_config_v1.json",
        "docs/LOCAL_INFERENCE_ENGINE.md",
        "metrics/inference_v1_diagnostic.json",
        "tests/test_phase13_inference.py",
        *[f"src/inference/{path.name}" for path in sorted((root / "src/inference").glob("*.py"))],
        "examples/inference/README.md",
        *[
            f"examples/inference/{path.name}"
            for path in sorted((root / "examples/inference").glob("example_*.json"))
        ],
    ]
    manifest = {
        "manifest_version": "1.0.0",
        "phase": 13,
        "algorithm": "SHA-256",
        "scope": "Phase 13 config, source, tests, documentation, synthetic fixtures, and diagnostic; this manifest excludes itself to avoid circular hashing.",
        "artifact_hashes": {
            relative: sha256_file(root / relative) for relative in relative_paths
        },
        "bundle_manifest_hash": sha256_file(
            root / "models/model_v1_explainable_candidate/bundle_manifest.json"
        ),
        "model_weight_hash": sha256_file(
            root / "models/model_v1_explainable_candidate/weights.npz"
        ),
        "training_performed": False,
        "test_evaluated": False,
        "main_application_integrated": False,
        "self_hash": "not stored; avoids circular self-hash",
    }
    destination = (
        Path(output_path)
        if output_path is not None
        else root / "metrics/inference_v1_manifest.json"
    )
    write_json(destination, manifest)
    return manifest


def main() -> None:
    diagnostic = build_diagnostic()
    manifest = build_manifest()
    print(
        json.dumps(
            {
                "diagnostic": diagnostic,
                "manifest_artifact_count": len(manifest["artifact_hashes"]),
            },
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
