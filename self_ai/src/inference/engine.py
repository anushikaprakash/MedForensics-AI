"""Production-style, local-only MFAI-Core single-event inference engine and CLI."""

from __future__ import annotations

import argparse
from copy import deepcopy
import json
from pathlib import Path
import sys

from self_ai.src.explainability.model_bundle import load_verified_bundle

from .explanation_adapter import assemble_local_explanation, unavailable_explanation
from .input_adapter import AdaptedInput, adapt_input
from .integrity import RuntimeIntegrityState, freeze_model_parameters
from .predictor import LocalPredictor, PredictionComputation
from .preprocessing_adapter import FrozenPreprocessingAdapter, PreparedFeatures
from .provenance import (
    build_inference_provenance,
    build_static_inference_provenance,
    computation_contract_hash,
    deterministic_prediction_id,
    prediction_timestamp,
)
from .result import attach_prediction_record_hash
from .safety import safety_metadata
from .validators import InferenceError, InferenceNumericalError, read_inference_config


class MFAIInferenceEngine:
    """Verify/load once, then run deterministic frozen local inference many times."""

    def __init__(self, bundle, config: dict, config_path: Path):
        self.bundle = bundle
        self.config = deepcopy(config)
        self.config_path = Path(config_path)
        freeze_model_parameters(self.bundle.network)
        self.preprocessing = FrozenPreprocessingAdapter(bundle)
        self.predictor = LocalPredictor(
            bundle.network,
            probability_tolerance=float(config["softmax_validation_tolerance"]),
        )
        self.integrity_state = RuntimeIntegrityState.capture(bundle, self.preprocessing)
        self.static_provenance = build_static_inference_provenance(
            bundle, self.config, config_path=self.config_path
        )
        self.bundle_verification_count = 1

    @classmethod
    def from_bundle(
        cls, bundle_path: str | Path, *, config_path: str | Path | None = None
    ) -> "MFAIInferenceEngine":
        config_file = (
            Path(config_path)
            if config_path is not None
            else Path(__file__).resolve().parents[2] / "config/inference_config_v1.json"
        )
        config = read_inference_config(config_file)
        bundle = load_verified_bundle(bundle_path)
        return cls(bundle, config, config_file)

    def prepare_event(self, event, prior_events=None) -> tuple[AdaptedInput, PreparedFeatures]:
        adapted = adapt_input(event, prior_events)
        prepared = self.preprocessing.transform(adapted)
        self.integrity_state.assert_runtime_unchanged(self.bundle, self.preprocessing)
        return adapted, prepared

    def compute_event(self, event, prior_events=None) -> tuple[AdaptedInput, PreparedFeatures, PredictionComputation]:
        adapted, prepared = self.prepare_event(event, prior_events)
        prediction = self.predictor.predict(prepared.processed_vector)
        self.integrity_state.assert_runtime_unchanged(self.bundle, self.preprocessing)
        return adapted, prepared, prediction

    def predict_event(
        self,
        event,
        prior_events=None,
        *,
        explain: bool | None = None,
        prediction_time: str | None = None,
    ) -> dict:
        original_event = deepcopy(event)
        original_context = deepcopy(prior_events)
        adapted, prepared, computation = self.compute_event(event, prior_events)
        should_explain = self.config["generate_explanation"] if explain is None else explain
        if not isinstance(should_explain, bool):
            raise InferenceError("explain must be true, false, or omitted")
        if should_explain:
            try:
                explanation = assemble_local_explanation(
                    self.bundle,
                    prepared.processed_vector,
                    class_id=computation.class_id,
                    top_k=int(self.config["top_k"]),
                    include_full_technical_attribution=self.config[
                        "include_full_technical_attribution"
                    ],
                )
            except Exception as exc:
                raise InferenceNumericalError("local explanation assembly failed") from exc
        else:
            explanation = unavailable_explanation()
        timestamp = prediction_timestamp(prediction_time)
        prediction_id = deterministic_prediction_id(
            model_weight_hash=self.bundle.bundle_manifest["weight_hash"],
            input_event_hash=adapted.input_event_hash,
            context_hash=adapted.context_hash,
            result_schema_version=self.config["result_schema_version"],
        )
        prediction = {
            "class_id": computation.class_id,
            "class_name": computation.class_name,
            "top_softmax_score": computation.top_softmax_score,
            "scores": computation.scores,
            "score_interpretation": (
                "Model softmax score (confidence-like); not guaranteed to be a calibrated probability."
            ),
        }
        provenance = build_inference_provenance(
            self.static_provenance,
            prediction_id=prediction_id,
            timestamp=timestamp,
            source_event_id=adapted.event.source_event_id,
            context_event_ids=[
                item.source_event_id for item in adapted.prior_events if item.source_event_id
            ],
        )
        result = {
            "schema_version": self.config["result_schema_version"],
            "prediction": prediction,
            "explanation": explanation,
            "provenance": provenance,
            "integrity": {
                "input_event_hash": adapted.input_event_hash,
                "context_hash": adapted.context_hash,
                "computation_contract_hash": computation_contract_hash(
                    prediction=prediction, explanation=explanation
                ),
                "model_bundle_verified": True,
                "bundle_verification_count": self.bundle_verification_count,
                "bundle_manifest_hash": self.integrity_state.bundle_manifest_hash,
                "artifact_hash_manifest_hash": self.integrity_state.artifact_hash_manifest_hash,
                "model_parameter_state_hash": self.integrity_state.parameter_state_hash,
                "preprocessing_state_hash": self.integrity_state.preprocessing_state_file_hash,
                "preprocessing_runtime_state_hash": self.integrity_state.preprocessing_runtime_state_hash,
                "feature_count": len(prepared.processed_vector),
                "label_count": len(computation.scores),
                "finite_feature_vector": True,
                "finite_logits": True,
                "finite_softmax_scores": True,
                "probability_row_sum_error": computation.probability_row_sum_error,
            },
            "safety": safety_metadata(),
        }
        self.integrity_state.assert_runtime_unchanged(self.bundle, self.preprocessing)
        if event != original_event or prior_events != original_context:
            raise RuntimeError("inference modified caller-owned input")
        return attach_prediction_record_hash(result)

    def predict_events(self, *args, **kwargs):
        raise InferenceError("batch inference is intentionally disabled in Phase 13")


def _load_cli_fixture(path: Path) -> tuple[dict, list]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise InferenceError("input fixture is missing or malformed JSON") from exc
    if not isinstance(payload, dict) or not isinstance(payload.get("event"), dict):
        raise InferenceError("CLI input must contain an event object")
    context = payload.get("prior_events", [])
    if not isinstance(context, list):
        raise InferenceError("CLI prior_events must be a JSON array")
    if payload.get("synthetic") is not True:
        raise InferenceError("Phase 13 CLI demonstrations accept explicitly synthetic fixtures only")
    return payload["event"], context


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run verified local MFAI-Core inference")
    parser.add_argument("--bundle", required=True, type=Path)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--config", type=Path)
    parser.add_argument("--no-explain", action="store_true")
    arguments = parser.parse_args(argv)
    try:
        event, context = _load_cli_fixture(arguments.input)
        engine = MFAIInferenceEngine.from_bundle(
            arguments.bundle, config_path=arguments.config
        )
        result = engine.predict_event(event, context, explain=not arguments.no_explain)
    except (InferenceError, ValueError, OSError) as exc:
        print(json.dumps({"error": type(exc).__name__, "message": str(exc)}), file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
