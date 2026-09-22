"""Feature-flagged dual-engine orchestration with strict MFAI failure isolation."""

from __future__ import annotations

from pathlib import Path

from self_ai.src.explainability.model_bundle import BundleIntegrityError
from self_ai.src.inference.result import verify_prediction_record_hash
from self_ai.src.inference.validators import (
    InferenceConfigurationError,
    InferenceContextError,
    InferenceInputError,
    InferenceNumericalError,
)

from .adapter import MFAIMedForensicsAdapter
from .audit import audit_record, emit_audit
from .comparison import compare_outputs
from .context_builder import MedForensicsContextBuilder
from .engine_cache import MFAIEngineCache
from .feature_flag import resolve_mfai_enabled
from .result_contract import build_result
from .validators import (
    IntegrationConfigurationError,
    IntegrationContextError,
    IntegrationInputError,
    read_integration_config,
    read_mapping_config,
)


SELF_AI_ROOT = Path(__file__).resolve().parents[1]


class DualEngineOrchestrator:
    """Return deterministic and MFAI outputs side-by-side without coupling their fate."""

    def __init__(
        self,
        *,
        enabled=False,
        bundle_path: str | Path | None = None,
        inference_config_path: str | Path | None = None,
        integration_config_path: str | Path | None = None,
        mapping_config_path: str | Path | None = None,
        engine_factory=None,
        audit_sink=None,
    ):
        self.enabled = resolve_mfai_enabled(enabled)
        self.bundle_path = Path(bundle_path or SELF_AI_ROOT / "models/model_v1_explainable_candidate")
        self.inference_config_path = Path(
            inference_config_path or SELF_AI_ROOT / "config/inference_config_v1.json"
        )
        self.integration_config_path = Path(
            integration_config_path or SELF_AI_ROOT / "config/integration_config_v1.json"
        )
        self.mapping_config_path = Path(
            mapping_config_path or SELF_AI_ROOT / "config/deterministic_mfai_mapping_v1.json"
        )
        self.engine_cache = MFAIEngineCache(
            self.bundle_path,
            self.inference_config_path,
            factory=engine_factory,
        )
        self.audit_sink = audit_sink

    def analyze_event(
        self,
        event,
        *,
        deterministic_findings=(),
        deterministic_available: bool = True,
        claims=(),
        timeline_entries=(),
        session=None,
        prediction_time: str | None = None,
    ) -> dict:
        event_reference = str(getattr(event, "event_number", None) or "") or None
        case_id = getattr(event, "case_id", None)
        case_reference = f"case-id:{case_id}" if case_id is not None else None
        findings = tuple(deterministic_findings or ())
        if not self.enabled:
            audit = audit_record(
                "MFAI_INTEGRATION_SKIPPED",
                "disabled",
                case_reference=case_reference,
                event_reference=event_reference,
                reason_code="FEATURE_DISABLED",
            )
            emit_audit(self.audit_sink, audit)
            comparison = compare_outputs(
                findings,
                deterministic_available=deterministic_available,
                mfai_enabled=False,
                mfai_available=False,
                predicted_class=None,
                mapping_config=None,
            )
            return build_result(
                schema_version="1.0.0",
                event=event,
                deterministic_available=deterministic_available,
                deterministic_findings=findings,
                claims=claims,
                timeline_entries=timeline_entries,
                mfai_section={
                    "enabled": False,
                    "available": False,
                    "reason_code": "FEATURE_DISABLED",
                    "prediction": None,
                    "explanation": None,
                    "provenance": None,
                    "integrity": None,
                    "safety": None,
                },
                comparison=comparison,
                audit=audit,
            )

        requested = audit_record(
            "MFAI_INTEGRATION_REQUESTED",
            "requested",
            case_reference=case_reference,
            event_reference=event_reference,
        )
        emit_audit(self.audit_sink, requested)
        try:
            config = read_integration_config(self.integration_config_path)
            mapping = read_mapping_config(
                self.mapping_config_path,
                expected_version=config["comparison_mapping_version"],
            )
            engine = self.engine_cache.get()
            builder = MedForensicsContextBuilder(
                session, max_context_minutes=config["max_context_minutes"]
            )
            adapter = MFAIMedForensicsAdapter(engine, builder)
            explanation_status = {"available": True, "reason_code": None}
            try:
                prediction = adapter.predict(event, prediction_time=prediction_time, explain=True)
            except InferenceNumericalError as explanation_error:
                # Preserve a valid classification if only the optional explanation path failed.
                # If the base prediction is also numerically unsafe, propagate the original
                # safe error into the normal MFAI-unavailable failure-isolation path.
                try:
                    prediction = adapter.predict(
                        event, prediction_time=prediction_time, explain=False
                    )
                except Exception:
                    raise explanation_error
                explanation_status = {
                    "available": False,
                    "reason_code": "EXPLANATION_GENERATION_FAILED",
                }
            if not verify_prediction_record_hash(prediction):
                raise BundleIntegrityError("prediction record integrity failed")
            provenance = prediction["provenance"]
            audit = audit_record(
                "MFAI_INTEGRATION_COMPLETED",
                "success",
                case_reference=case_reference,
                event_reference=event_reference,
                model_version=provenance.get("model_version"),
                model_weight_hash=provenance.get("model_weight_hash"),
                prediction_id=provenance.get("prediction_id"),
            )
            emit_audit(self.audit_sink, audit)
            predicted_class = prediction["prediction"]["class_name"]
            comparison = compare_outputs(
                findings,
                deterministic_available=deterministic_available,
                mfai_enabled=True,
                mfai_available=True,
                predicted_class=predicted_class,
                mapping_config=mapping,
            )
            return build_result(
                schema_version=config["result_schema_version"],
                event=event,
                deterministic_available=deterministic_available,
                deterministic_findings=findings,
                claims=claims,
                timeline_entries=timeline_entries,
                mfai_section={
                    "enabled": True,
                    "available": True,
                    "reason_code": None,
                    "score_label": "MFAI softmax score; confidence-like and not necessarily calibrated",
                    "explanation_status": explanation_status,
                    **prediction,
                },
                comparison=comparison,
                audit=audit,
            )
        except Exception as exc:
            reason = _safe_reason_code(exc)
            audit = audit_record(
                "MFAI_INTEGRATION_FAILED",
                "unavailable",
                case_reference=case_reference,
                event_reference=event_reference,
                reason_code=reason,
            )
            emit_audit(self.audit_sink, audit)
            comparison = compare_outputs(
                findings,
                deterministic_available=deterministic_available,
                mfai_enabled=True,
                mfai_available=False,
                predicted_class=None,
                mapping_config=None,
            )
            return build_result(
                schema_version="1.0.0",
                event=event,
                deterministic_available=deterministic_available,
                deterministic_findings=findings,
                claims=claims,
                timeline_entries=timeline_entries,
                mfai_section={
                    "enabled": True,
                    "available": False,
                    "reason_code": reason,
                    "prediction": None,
                    "explanation": None,
                    "provenance": None,
                    "integrity": None,
                    "safety": None,
                },
                comparison=comparison,
                audit=audit,
            )


def _safe_reason_code(exc: Exception) -> str:
    if isinstance(exc, BundleIntegrityError):
        return "BUNDLE_INTEGRITY_FAILURE"
    if isinstance(exc, (IntegrationConfigurationError, InferenceConfigurationError)):
        return "CONFIGURATION_INVALID"
    if isinstance(exc, (IntegrationContextError, InferenceContextError)):
        return "CONTEXT_UNSAFE"
    if isinstance(exc, (IntegrationInputError, InferenceInputError)):
        return "INPUT_UNSUPPORTED"
    if isinstance(exc, InferenceNumericalError):
        return "NUMERICAL_FAILURE"
    if isinstance(exc, (FileNotFoundError, OSError)):
        return "ARTIFACT_UNAVAILABLE"
    return "INFERENCE_FAILURE"
